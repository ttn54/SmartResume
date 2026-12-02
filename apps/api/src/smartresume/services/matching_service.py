"""Deterministic Hard-Filter Engine + Explainable MatchEvidence + Global Job Catalog."""

from __future__ import annotations

import asyncio
import math
import re
import uuid
from datetime import UTC, datetime, timedelta

import structlog
from pydantic import BaseModel, Field
from sqlalchemy import delete, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.db.models import (
    ExperienceGraph,
    GlobalJob,
    UserJobMatch,
    UserSearchPreferences,
)
from smartresume.domain.enums import ApplicationStatus, ATSProvider, WorkMode
from smartresume.domain.experience import ExperienceGraphData
from smartresume.integrations.ats_collectors import (
    LIVE_BOARD_PRESETS,
    NormalizedJob,
    collect_ashby_board,
    collect_greenhouse_board,
    collect_jobspy_live,
    collect_lever_board,
    compute_url_hash,
)
from smartresume.integrations.enrichers import extract_known_skills

logger = structlog.get_logger(__name__)


def cosine_similarity(a: list[float] | None, b: list[float] | None) -> float | None:
    if not a or not b or len(a) != len(b):
        return None
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return None
    return dot / (na * nb)


class MatchEvidence(BaseModel):
    overall_score: int
    hard_filter_passed: bool
    failed_reasons: list[str] = Field(default_factory=list)
    passed_checks: list[str] = Field(default_factory=list)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)


_SPONSORSHIP_NEEDED_STATUSES = {
    "REQUIRES_SPONSORSHIP",
    "H1B_TRANSFER",
    "OPT",
    "CPT",
    "LMIA_NEEDED",
}


def evaluate_match(
    job: GlobalJob,
    prefs: UserSearchPreferences | None,
    graph: ExperienceGraphData,
    user_embedding: list[float] | None = None,
) -> MatchEvidence:
    """Two-stage deterministic hard-filter gate + verified skill overlap scoring."""
    failed: list[str] = []
    passed: list[str] = []

    if not job.is_active:
        failed.append("Posting is no longer active")

    if prefs is not None:
        # 1. Company blocklist
        blocked = {c.strip().lower() for c in (prefs.company_blocklist or []) if c.strip()}
        if job.company.strip().lower() in blocked:
            failed.append(f"Blocked company: {job.company}")
        else:
            passed.append("Company not on blocklist")

        # 2. Excluded title keywords
        role_low = job.role.lower()
        for kw in prefs.excluded_title_keywords or []:
            if kw.strip() and kw.strip().lower() in role_low:
                failed.append(f"Excluded title keyword: '{kw}'")
                break

        # 3. Work mode check
        allowed_modes = {m.lower() for m in (prefs.work_modes or []) if m}
        if allowed_modes and job.work_mode != WorkMode.UNKNOWN.value:
            if job.work_mode.lower() not in allowed_modes:
                failed.append(f"Work mode '{job.work_mode}' outside allowed {sorted(allowed_modes)}")
            else:
                passed.append(f"Work mode match: {job.work_mode}")

        # 4. Country filter
        allowed_countries = {c.upper() for c in (prefs.allowed_countries or []) if c}
        if allowed_countries and job.country_code and job.country_code != "REMOTE":
            if job.country_code.upper() not in allowed_countries:
                failed.append(f"Location country '{job.country_code}' outside target countries")
            else:
                passed.append(f"Country match: {job.country_code}")

        # 5. Salary floor check
        if prefs.min_salary:
            if job.normalized_annual_usd_min is not None:
                if job.normalized_annual_usd_min < prefs.min_salary:
                    failed.append(
                        f"Salary (${job.normalized_annual_usd_min:,}/yr) below minimum (${prefs.min_salary:,}/yr)"
                    )
                else:
                    passed.append(f"Meets salary floor (${job.normalized_annual_usd_min:,}+/yr)")
            elif not prefs.include_unlisted_salary:
                failed.append("Salary unlisted and 'include unlisted salary' is disabled")

        # 6. Work authorization / sponsorship check
        auth_matrix = prefs.work_auth_matrix or {}
        target_cc = job.country_code.upper() if job.country_code else "US"
        user_auth = str(auth_matrix.get(target_cc, "")).upper()
        if user_auth == "NONE":
            failed.append(f"Not targeting roles in {target_cc} (work auth set to None)")
        elif job.requires_citizenship_or_clearance and user_auth in _SPONSORSHIP_NEEDED_STATUSES:
            failed.append(f"Requires citizenship/clearance incompatible with {target_cc} status ({user_auth})")
        elif job.requires_citizenship_or_clearance:
            passed.append("Clearance/citizenship compatible")
        else:
            passed.append("No citizenship/clearance restriction")

        # 7. Freshness window
        if job.posted_at and prefs.max_job_age_days:
            posted = job.posted_at if job.posted_at.tzinfo else job.posted_at.replace(tzinfo=UTC)
            age_days = (datetime.now(UTC) - posted).days
            if age_days > prefs.max_job_age_days:
                failed.append(f"Posting is {age_days} days old (limit: {prefs.max_job_age_days}d)")
            else:
                passed.append(f"Fresh posting ({max(0, age_days)}d ago)")

    # 8. Seniority / minimum years-of-experience sanity check for early-career candidates
    if len(graph.work_experiences) == 0:
        jd_blob = f"{job.role} {job.description}".lower()
        yrs_m = re.search(r"(?:minimum|at least|requires?)\s+(\d+)\+?\s+years?", jd_blob)
        min_yrs = int(yrs_m.group(1)) if yrs_m else 0
        senior_title = bool(re.search(r"\b(?:senior|staff|principal|lead|manager|director|iii|iv|v)\b", job.role.lower()))
        if min_yrs >= 4 or senior_title:
            failed.append(
                f"Seniority gap: role targets experienced engineers ({min_yrs}+ yrs)"
                if min_yrs >= 4
                else f"Seniority gap: '{job.role}' is a senior/mid-level title"
            )

    # 9. Country / US-only work-authorization check for Canada-based candidates (even before Preferences are customized)
    cand_geo_blob = " ".join(
        [
            graph.contact.location if graph.contact else "",
            graph.contact.email if graph.contact else "",
            *[f"{e.institution} {e.location}" for e in graph.educations],
        ]
    ).lower()
    is_canada_candidate = bool(
        re.search(
            r"\b(canada|vancouver|burnaby|toronto|waterloo|montreal|calgary|ottawa|regina|bc|on|qc|ab|sk|simon fraser|sfu|ubc|langara|mcgill)\b|\.ca\b",
            cand_geo_blob,
        )
    )
    us_auth_explicit = str((prefs.work_auth_matrix if prefs else {}).get("US", "")).upper()
    if is_canada_candidate and us_auth_explicit not in {"US_CITIZEN", "GREEN_CARD", "TN"}:
        job_geo_blob = f"{job.location} {job.description}".lower()
        us_only = bool(
            re.search(
                r"\b(united states only|us only|u\.s\. only|remote\s*[\(\-–]\s*u\.?s\.?a?\)?|authorized to work in the united states|u\.s\. work authorization|must reside in the u\.?s\.?|u\.s\. citizens? or permanent residents?|not offering sponsorship|will not sponsor|unable to sponsor)\b",
                job_geo_blob,
            )
        )
        mentions_canada = bool(re.search(r"\b(canada|canadian|vancouver|toronto|montreal|bc|ontario)\b", job_geo_blob))
        if us_only and not mentions_canada:
            failed.append("Location / Work-auth risk: posting appears US-only or no sponsorship (verify Canada eligibility)")

    # Stage 2 - Hybrid pgvector cosine similarity + verified skill & role overlap scoring
    verified = graph.all_verified_skills_lower()
    req_skills = job.required_skills or [s for s, _ in extract_known_skills(job.description)]
    matched = [s for s in req_skills if s.lower() in verified]
    missing = [s for s in req_skills if s.lower() not in verified]

    if req_skills:
        skill_score = int((len(matched) / len(req_skills)) * 100)
    else:
        skill_score = 55

    sim = cosine_similarity(user_embedding, job.embedding)
    if sim is not None:
        # Gemini cosine similarities typically cluster in [0.45, 0.88] -> rescale to [0, 100]
        semantic_score = max(0, min(100, int((sim - 0.45) / 0.40 * 100)))
        passed.append(f"pgvector semantic match: {semantic_score}%")
        blended_base = int(0.5 * semantic_score + 0.5 * skill_score)
    else:
        blended_base = skill_score

    role_bonus = 0
    if prefs and prefs.target_roles:
        role_low = job.role.lower()
        for target in prefs.target_roles:
            tokens = [t for t in target.lower().split() if len(t) >= 3]
            if tokens and any(t in role_low for t in tokens):
                role_bonus = 20
                passed.append(f"Target role alignment: '{target}'")
                break

    raw_score = min(99, int(blended_base * 0.8) + role_bonus + (10 if not failed else 0))
    if failed:
        raw_score = min(raw_score, 45)

    return MatchEvidence(
        overall_score=max(0, raw_score),
        hard_filter_passed=len(failed) == 0,
        failed_reasons=failed,
        passed_checks=passed,
        matched_skills=matched[:12],
        missing_skills=missing[:10],
    )


class JobCatalogService:
    def __init__(self, session: AsyncSession, router: ModelRouter | None = None) -> None:
        self.session = session
        self.router = router

    def _can_embed(self) -> bool:
        if self.router is None:
            return False
        cfg = self.router.cfg
        return bool(cfg.openai_api_key if cfg.embedding_provider == "openai" else cfg.gemini_api_key)

    async def _embed_batch(self, texts: list[str]) -> list[list[float]] | None:
        if not texts or not self._can_embed():
            return None
        assert self.router is not None
        try:
            return await self.router.embed_texts(texts)
        except Exception as exc:
            logger.warning("job_embedding_skipped", error=str(exc))
            return None

    async def upsert_global_jobs(self, jobs: list[NormalizedJob]) -> list[GlobalJob]:
        saved: list[GlobalJob] = []
        new_rows: list[GlobalJob] = []
        for nj in jobs:
            res = await self.session.execute(
                select(GlobalJob).where(GlobalJob.url_hash == nj.url_hash)
            )
            existing = res.scalar_one_or_none()
            if existing is None:
                row = GlobalJob(
                    url_hash=nj.url_hash,
                    ats_provider=nj.ats_provider,
                    ats_external_id=nj.ats_external_id,
                    company=nj.company,
                    role=nj.role,
                    description=nj.description,
                    apply_url=nj.apply_url,
                    location=nj.location,
                    country_code=nj.country_code,
                    work_mode=nj.work_mode,
                    required_skills=nj.required_skills,
                    custom_questions=nj.custom_questions,
                    salary_min=nj.salary_min,
                    salary_max=nj.salary_max,
                    salary_currency=nj.salary_currency,
                    salary_interval=nj.salary_interval,
                    normalized_annual_usd_min=nj.normalized_annual_usd_min,
                    requires_citizenship_or_clearance=nj.requires_citizenship_or_clearance,
                    posted_at=nj.posted_at or datetime.now(UTC),
                    is_active=True,
                )
                self.session.add(row)
                saved.append(row)
                new_rows.append(row)
            else:
                existing.description = nj.description or existing.description
                existing.required_skills = nj.required_skills or existing.required_skills
                existing.is_active = True
                saved.append(existing)

        # Batch-embed newly synced jobs into pgvector (chunks of 20)
        if new_rows and self._can_embed():
            for i in range(0, min(len(new_rows), 60), 20):
                batch = new_rows[i : i + 20]
                snippets = [
                    f"{r.role} at {r.company} ({r.location}). Skills: {', '.join(r.required_skills[:12])}. {r.description[:600]}"
                    for r in batch
                ]
                vectors = await self._embed_batch(snippets)
                if vectors and len(vectors) == len(batch):
                    for row, vec in zip(batch, vectors, strict=False):
                        row.embedding = vec

        await self.session.commit()
        return saved

    async def sync_ats_board(
        self,
        company: str,
        ats_provider: str,
        board_slug: str,
        *,
        max_jobs: int = 25,
    ) -> int:
        if ats_provider == ATSProvider.GREENHOUSE.value:
            jobs = await collect_greenhouse_board(company, board_slug)
        elif ats_provider == ATSProvider.LEVER.value:
            jobs = await collect_lever_board(company, board_slug)
        elif ats_provider == ATSProvider.ASHBY.value:
            jobs = await collect_ashby_board(company, board_slug)
        else:
            jobs = []
        if not jobs:
            return 0
        # Keep freshest roles per board so interactive sync stays snappy
        jobs.sort(key=lambda j: j.posted_at or datetime.min.replace(tzinfo=UTC), reverse=True)
        saved = await self.upsert_global_jobs(jobs[:max_jobs])
        return len(saved)

    async def sync_live_presets(
        self,
        companies: list[str] | None = None,
        per_board_limit: int = 12,
    ) -> dict:
        """Fetch real live postings concurrently across curated Greenhouse & Ashby boards."""
        targets = LIVE_BOARD_PRESETS
        if companies:
            wanted = {c.strip().lower() for c in companies if c.strip()}
            targets = [t for t in LIVE_BOARD_PRESETS if t[0].lower() in wanted or t[2].lower() in wanted]

        async def _fetch_one(comp: str, ats: str, slug: str) -> tuple[str, list[NormalizedJob]]:
            try:
                if ats == ATSProvider.GREENHOUSE.value:
                    items = await collect_greenhouse_board(comp, slug)
                elif ats == ATSProvider.LEVER.value:
                    items = await collect_lever_board(comp, slug)
                elif ats == ATSProvider.ASHBY.value:
                    items = await collect_ashby_board(comp, slug)
                else:
                    items = []
                items.sort(key=lambda j: j.posted_at or datetime.min.replace(tzinfo=UTC), reverse=True)
                return comp, items[:per_board_limit]
            except Exception as exc:
                logger.warning("live_board_fetch_failed", company=comp, error=str(exc))
                return comp, []

        fetched = await asyncio.gather(*[_fetch_one(c, a, s) for c, a, s in targets])
        all_jobs: list[NormalizedJob] = []
        per_company: dict[str, int] = {}
        for comp, items in fetched:
            per_company[comp] = len(items)
            all_jobs.extend(items)

        saved = await self.upsert_global_jobs(all_jobs) if all_jobs else []
        return {"total_synced": len(saved), "by_company": per_company}

    async def clear_demo_jobs(self) -> int:
        """Remove synthetic demo jobs so the catalog contains only real live-synced jobs."""
        demo_hashes = [
            compute_url_hash("https://boards.greenhouse.io/stripe/jobs/700101"),
            compute_url_hash("https://jobs.lever.co/vercel/882310"),
            compute_url_hash("https://boards.greenhouse.io/anthropic/jobs/441209"),
            compute_url_hash("https://jobs.lever.co/shopify/991044"),
            compute_url_hash("https://myworkdayjobs.com/defensecorp/job/00912"),
        ]
        res = await self.session.execute(
            delete(GlobalJob).where(GlobalJob.url_hash.in_(demo_hashes))
        )
        await self.session.commit()
        return int(res.rowcount or 0)

    async def live_search_jobs(
        self,
        *,
        role: str,
        location: str = "",
        results_wanted: int = 20,
        offset: int = 0,
    ) -> int:
        """Fetch live jobs for a user's exact role + location search via JobSpy and upsert into global_jobs."""
        if not role.strip():
            return 0
        items = await collect_jobspy_live(
            role.strip(),
            location.strip(),
            results_wanted=results_wanted,
            offset=offset,
        )
        if not items:
            return 0
        saved = await self.upsert_global_jobs(items)
        return len(saved)

    async def seed_realistic_demo_jobs(self) -> int:
        """Seed high-quality realistic global jobs so the full app works immediately offline."""
        now = datetime.now(UTC)
        samples = [
            NormalizedJob(
                url_hash=compute_url_hash("https://boards.greenhouse.io/stripe/jobs/700101"),
                ats_provider=ATSProvider.GREENHOUSE.value,
                ats_external_id="700101",
                company="Stripe",
                role="Backend Software Engineer - Billing Infrastructure",
                description=(
                    "Build high-throughput distributed billing APIs in Python, Go, FastAPI, and PostgreSQL. "
                    "Design idempotent double-entry ledgers with Redis queues, Docker, and Kubernetes. "
                    "Compensation: $155,000 - $215,000 USD annually. Remote (US / Canada)."
                ),
                apply_url="https://boards.greenhouse.io/stripe/jobs/700101",
                location="Remote - North America",
                country_code="US",
                work_mode=WorkMode.REMOTE.value,
                required_skills=["Python", "Go", "FastAPI", "PostgreSQL", "Redis", "Docker", "Kubernetes"],
                custom_questions=[
                    "Are you legally authorized to work in the country where this role is located?",
                    "Will you now or in the future require visa sponsorship?",
                    "Why are you excited about Stripe's billing infrastructure?",
                ],
                salary_min=155000,
                salary_max=215000,
                salary_currency="USD",
                normalized_annual_usd_min=155000,
                posted_at=now - timedelta(days=1),
            ),
            NormalizedJob(
                url_hash=compute_url_hash("https://jobs.lever.co/vercel/882310"),
                ats_provider=ATSProvider.LEVER.value,
                ats_external_id="882310",
                company="Vercel",
                role="Full-Stack Software Engineer (Next.js & AI Platform)",
                description=(
                    "Ship developer experiences using React, Next.js, TypeScript, Tailwind CSS, Node.js, and PostgreSQL. "
                    "Experience with OpenAI, Gemini, or AI agents is a big plus. "
                    "Salary: $150,000 - $195,000 USD."
                ),
                apply_url="https://jobs.lever.co/vercel/882310",
                location="Remote - Global",
                country_code="REMOTE",
                work_mode=WorkMode.REMOTE.value,
                required_skills=["React", "Next.js", "TypeScript", "Tailwind CSS", "Node.js", "PostgreSQL", "OpenAI"],
                custom_questions=[
                    "Share a link to your GitHub or a project you are most proud of.",
                    "What is your desired compensation range?",
                ],
                salary_min=150000,
                salary_max=195000,
                salary_currency="USD",
                normalized_annual_usd_min=150000,
                posted_at=now - timedelta(days=2),
            ),
            NormalizedJob(
                url_hash=compute_url_hash("https://boards.greenhouse.io/anthropic/jobs/441209"),
                ats_provider=ATSProvider.GREENHOUSE.value,
                ats_external_id="441209",
                company="Anthropic",
                role="Applied AI Engineer - Developer Tools & MCP",
                description=(
                    "Design agentic workflows, Model Context Protocol servers, Python async services, FastAPI, "
                    "PostgreSQL, pgvector, and TypeScript SDKs. Compensation: $190,000 - $275,000 USD."
                ),
                apply_url="https://boards.greenhouse.io/anthropic/jobs/441209",
                location="San Francisco, CA / Hybrid",
                country_code="US",
                work_mode=WorkMode.HYBRID.value,
                required_skills=["Python", "FastAPI", "TypeScript", "PostgreSQL", "pgvector", "Docker"],
                custom_questions=[
                    "Describe an autonomous AI system or developer tool you built end-to-end.",
                ],
                salary_min=190000,
                salary_max=275000,
                salary_currency="USD",
                normalized_annual_usd_min=190000,
                posted_at=now - timedelta(days=3),
            ),
            NormalizedJob(
                url_hash=compute_url_hash("https://jobs.lever.co/shopify/991044"),
                ats_provider=ATSProvider.LEVER.value,
                ats_external_id="991044",
                company="Shopify",
                role="Software Engineer - Distributed Data & Search",
                description=(
                    "Build scalable search pipelines in Python, Go, PostgreSQL, Redis, GraphQL, and Docker. "
                    "Remote across Canada. CA$135,000 - CA$175,000 annually."
                ),
                apply_url="https://jobs.lever.co/shopify/991044",
                location="Vancouver, BC (Remote Canada)",
                country_code="CA",
                work_mode=WorkMode.REMOTE.value,
                required_skills=["Python", "Go", "PostgreSQL", "Redis", "GraphQL", "Docker"],
                custom_questions=["Are you eligible to work in Canada?"],
                salary_min=135000,
                salary_max=175000,
                salary_currency="CAD",
                normalized_annual_usd_min=98550,
                posted_at=now - timedelta(days=2),
            ),
            NormalizedJob(
                url_hash=compute_url_hash("https://myworkdayjobs.com/defensecorp/job/00912"),
                ats_provider=ATSProvider.WORKDAY.value,
                ats_external_id="00912",
                company="DefenseCorp Systems",
                role="Senior Embedded Systems Engineer (Clearance Required)",
                description=(
                    "US Citizenship required. Active TS/SCI security clearance mandatory. "
                    "Work on C++ embedded avionics on-site in Virginia. $140,000 - $160,000 USD."
                ),
                apply_url="https://myworkdayjobs.com/defensecorp/job/00912",
                location="Arlington, VA",
                country_code="US",
                work_mode=WorkMode.ONSITE.value,
                required_skills=["C++", "Rust"],
                salary_min=140000,
                salary_max=160000,
                salary_currency="USD",
                normalized_annual_usd_min=140000,
                requires_citizenship_or_clearance=True,
                posted_at=now - timedelta(days=4),
            ),
        ]
        saved = await self.upsert_global_jobs(samples)
        return len(saved)

    async def compute_user_matches(
        self,
        user_id: uuid.UUID,
        *,
        include_failed_hard_filters: bool = True,
        query: str = "",
        location: str = "",
        work_mode: str = "",
        skill: str = "",
        company: str = "",
        seniority: str = "",
        sort: str = "relevant",
        limit: int = 50,
    ) -> list[dict]:
        """Evaluate global jobs against user's hard-filters & ExperienceGraph and upsert match rows."""
        pref_res = await self.session.execute(
            select(UserSearchPreferences).where(UserSearchPreferences.user_id == user_id)
        )
        prefs = pref_res.scalar_one_or_none()

        graph_res = await self.session.execute(
            select(ExperienceGraph).where(ExperienceGraph.user_id == user_id)
        )
        graph_row = graph_res.scalar_one_or_none()
        graph = (
            ExperienceGraphData.model_validate(graph_row.graph_json)
            if graph_row and graph_row.graph_json
            else ExperienceGraphData()
        )
        user_embedding = graph_row.summary_embedding if graph_row else None

        jobs_res = await self.session.execute(
            select(GlobalJob)
            .where(GlobalJob.is_active.is_(True))
            .order_by(desc(GlobalJob.posted_at))
            .limit(600)
        )
        all_jobs = list(jobs_res.scalars().all())
        if query.strip():
            _token_synonyms: dict[str, tuple[str, ...]] = {
                "engineer": ("engineer", "developer", "swe"),
                "developer": ("developer", "engineer", "swe"),
                "swe": ("swe", "software", "engineer", "developer"),
                "intern": ("intern", "co-op", "coop", "student"),
                "co-op": ("co-op", "coop", "intern"),
                "coop": ("coop", "co-op", "intern"),
                "frontend": ("frontend", "front-end", "ui"),
                "backend": ("backend", "back-end", "server"),
                "fullstack": ("fullstack", "full-stack", "full stack"),
            }
            tokens = [t for t in query.strip().lower().split() if len(t) >= 2]
            filtered_jobs: list[GlobalJob] = []
            for j in all_jobs:
                hay = f"{j.role} {j.company} {j.description} {' '.join(j.required_skills or [])}".lower()
                if all(
                    any(alt in hay for alt in _token_synonyms.get(tok, (tok,)))
                    for tok in tokens
                ):
                    filtered_jobs.append(j)
            all_jobs = filtered_jobs
        if location.strip():
            loc_tokens = [t.strip(",") for t in location.strip().lower().split() if len(t.strip(",")) >= 2]
            all_jobs = [
                j
                for j in all_jobs
                if any(
                    tok in f"{j.location} {j.country_code} {j.work_mode}".lower()
                    for tok in loc_tokens
                )
            ]
        if work_mode.strip():
            wm = work_mode.strip().lower()
            all_jobs = [j for j in all_jobs if j.work_mode.lower() == wm]
        if skill.strip():
            sk = skill.strip().lower()
            all_jobs = [
                j
                for j in all_jobs
                if any(sk in s.lower() for s in (j.required_skills or [])) or sk in j.description.lower()
            ]
        if company.strip():
            comp = company.strip().lower()
            all_jobs = [j for j in all_jobs if comp in j.company.lower()]
        if seniority.strip():
            sen = seniority.strip().lower()
            _sen_map = {
                "intern": ("intern", "co-op", "coop", "trainee", "student"),
                "junior": ("junior", "jr", "entry", "new grad", "associate", "i "),
                "mid": ("software engineer", "developer", "ii", "mid"),
                "senior": ("senior", "sr", "iii"),
                "staff": ("staff", "principal", "lead", "architect", "manager", "director"),
            }
            markers = _sen_map.get(sen, (sen,))
            all_jobs = [j for j in all_jobs if any(m in j.role.lower() for m in markers)]

        existing_res = await self.session.execute(
            select(UserJobMatch).where(UserJobMatch.user_id == user_id)
        )
        existing_by_job = {m.global_job_id: m for m in existing_res.scalars().all()}

        output: list[dict] = []
        for job in all_jobs:
            evidence = evaluate_match(job, prefs, graph, user_embedding=user_embedding)
            match = existing_by_job.get(job.id)
            if match is None:
                match = UserJobMatch(
                    user_id=user_id,
                    global_job_id=job.id,
                    status=ApplicationStatus.MATCHED.value,
                    overall_score=evidence.overall_score,
                    hard_filter_passed=evidence.hard_filter_passed,
                    match_evidence_json=evidence.model_dump(),
                )
                self.session.add(match)
                await self.session.flush()
            else:
                match.overall_score = evidence.overall_score
                match.hard_filter_passed = evidence.hard_filter_passed
                match.match_evidence_json = evidence.model_dump()

            if not include_failed_hard_filters and not evidence.hard_filter_passed:
                continue

            output.append(
                {
                    "match_id": str(match.id),
                    "job_id": str(job.id),
                    "company": job.company,
                    "role": job.role,
                    "location": job.location,
                    "country_code": job.country_code,
                    "work_mode": job.work_mode,
                    "ats_provider": job.ats_provider,
                    "apply_url": job.apply_url,
                    "salary_min": job.salary_min,
                    "salary_max": job.salary_max,
                    "salary_currency": job.salary_currency,
                    "description": job.description,
                    "required_skills": job.required_skills,
                    "custom_questions": job.custom_questions,
                    "posted_at": job.posted_at.isoformat() if job.posted_at else None,
                    "status": match.status,
                    "overall_score": match.overall_score,
                    "hard_filter_passed": match.hard_filter_passed,
                    "evidence": evidence.model_dump(),
                }
            )

        await self.session.commit()
        if sort == "newest":
            output.sort(key=lambda item: item["posted_at"] or "", reverse=True)
        elif sort == "salary":
            output.sort(key=lambda item: item["salary_max"] or item["salary_min"] or 0, reverse=True)
        else:
            output.sort(key=lambda item: (item["hard_filter_passed"], item["overall_score"]), reverse=True)
        return output[:limit]
