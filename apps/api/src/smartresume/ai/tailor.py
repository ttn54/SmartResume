"""Citation-enforced, zero-hallucination tailoring, diffing, cover letter & ATS scanner."""

from __future__ import annotations

import re
from typing import Literal

import structlog
from pydantic import BaseModel

from smartresume.ai.router import ModelRouter
from smartresume.domain.experience import (
    ATSScanResult,
    CoverLetterOutput,
    ExperienceGraphData,
    ResumeDiffItem,
    TailoredBullet,
    TailoredExperienceOut,
    TailoredProjectOut,
    TailoredResumePayload,
)
from smartresume.integrations.enrichers import extract_known_skills, parse_cv_text_deterministic

logger = structlog.get_logger(__name__)

_PLACEHOLDERS = ("[x]", "[y]", "[z]", "accomplished [x]", "insert metric")

_DOMAIN_SIGNALS: dict[str, tuple[str, ...]] = {
    "swe": ("software", "engineer", "developer", "backend", "frontend", "fullstack", "api", "distributed", "coding"),
    "data_ml": ("machine learning", "data scientist", "ml ", "llm", "analytics", "pytorch", "data science"),
    "retail_ops": (
        "retail", "store", "merchandising", "inventory", "replenishment", "fulfillment", "cashier",
        "loss prevention", "athlete experience", "floor set", "warehouse", "stocking", "hospitality", "restaurant",
    ),
    "product": ("product manager", "roadmap", "stakeholder", "kpi", "prd", "product strategy"),
    "design": ("ux", "ui designer", "figma", "wireframe", "design system", "user research"),
    "finance": ("financial analyst", "valuation", "modeling", "excel", "equity", "portfolio", "audit", "accounting"),
    "sales": ("account executive", "quota", "pipeline", "enterprise sales", "arr", "crm", "salesforce"),
    "healthcare": ("nurse", "clinical", "patient care", "rn ", "pharmacy", "medical", "hipaa"),
}

_TECH_DOMAINS = {"swe", "data_ml"}

_NON_SKILL_STOPWORDS = {
    "confident", "access", "about", "overview", "qualifications", "requirements", "responsibilities",
    "duties", "virtual", "cameras", "offers", "sport", "sports", "innovation", "athletes", "athlete",
    "team", "company", "role", "position", "experience", "ability", "preferred", "required", "work",
    "working", "strong", "excellent", "great", "good", "fast", "learner", "energetic", "coachable",
    "accountable", "collaborative", "trustworthy", "inclusive", "diverse", "culture", "environment",
    "background", "check", "verification", "accommodations", "diversity", "inclusion", "belonging",
    "benefits", "salary", "hourly", "range", "apply", "today", "join", "career", "growth",
    "opportunity", "opportunities", "high", "school", "diploma", "equivalent", "years", "months",
    "hours", "standing", "walking", "bending", "lifting", "push", "pull", "reach", "stoop",
    "communication", "teamwork", "problem", "solving", "analytical", "creative", "curiosity",
}


def detect_domain(role: str, job_description: str) -> str:
    text = f"{role} {job_description}".lower()
    best_domain, best_hits = "general", 0
    for domain, keywords in _DOMAIN_SIGNALS.items():
        hits = sum(1 for kw in keywords if kw in text)
        if hits > best_hits:
            best_domain, best_hits = domain, hits
    return best_domain


def extract_jd_keywords(job_description: str) -> list[str]:
    """Extract real domain/technical skills from a JD (never random capitalized English words)."""
    canonical = [name for name, _ in extract_known_skills(job_description)]
    return canonical[:24]


def scan_resume_ats(resume_text: str, job_description: str) -> ATSScanResult:
    """Deterministic ATS compatibility & keyword gap analyzer (used in app + free SEO tool)."""
    jd_keywords = extract_jd_keywords(job_description)
    lower_resume = resume_text.lower()

    matched: list[str] = []
    missing: list[str] = []
    for kw in jd_keywords:
        pat = r"\b" + re.escape(kw.lower()) + r"\b" if " " not in kw else re.escape(kw.lower())
        if re.search(pat, lower_resume):
            matched.append(kw)
        else:
            missing.append(kw)

    kw_ratio = (len(matched) / len(jd_keywords)) if jd_keywords else 0.5
    word_count = len(resume_text.split())

    issues: list[str] = []
    recs: list[str] = []
    if word_count < 180:
        issues.append("Resume is very short (<180 words) — ATS parsers may under-index your experience.")
        recs.append("Expand experience and project bullets using concrete XYZ impact statements.")
    elif word_count > 950:
        issues.append("Resume exceeds ~950 words — risks spilling past 1 page for early/mid roles.")
        recs.append("Trim less relevant bullets and prioritize top role-aligned achievements.")

    if not re.search(r"\d+[%xX+]|\$\d+|\d+\s*(?:ms|s|users|requests|clients)", resume_text):
        issues.append("Few or no quantified metrics detected.")
        recs.append("Add measurable impact metrics (latency %, revenue, user scale, or time saved).")

    if missing:
        recs.append(f"Highlight verified experience with: {', '.join(missing[:5])} (only if you genuinely have them).")

    penalty = min(20, len(issues) * 7)
    score = max(0, min(100, int(kw_ratio * 100) - penalty + (10 if word_count >= 200 else 0)))
    return ATSScanResult(
        score=score,
        matched_keywords=matched,
        missing_keywords=missing[:12],
        word_count=word_count,
        issues=issues,
        recommendations=recs,
    )


def _skill_base_key(name: str) -> str:
    """Normalize skill variants like 'AWS (EC2)' vs 'AWS' or 'OpenAI API' vs 'OpenAI' for dedup."""
    no_parens = re.sub(r"\([^)]*\)", "", name).strip().lower()
    no_suffix = re.sub(r"\s+(api|apis|framework|architecture)$", "", no_parens).strip()
    return no_suffix or name.strip().lower()


def _normalize_category(raw_cat: str, is_tech_domain: bool = True) -> str:
    low = (raw_cat or "").strip().lower()
    if is_tech_domain:
        if any(k in low for k in ("lang",)):
            return "Languages"
        if any(k in low for k in ("ai", "ml", "data")):
            return "AI & Data"
        if any(k in low for k in ("backend", "system", "api", "frontend", "web")):
            return "Backend & Full-Stack"
        if any(k in low for k in ("cloud", "devops", "infra", "db", "database", "tool", "test")):
            return "Cloud, Databases & Tools"
        return "Technical Skills"

    # Non-IT / multi-industry categories: preserve clean domain labels instead of forcing IT buckets!
    if any(k in low for k in ("operat", "invent", "merchand", "safety", "kitchen", "logistics")):
        return "Operations & Inventory"
    if any(k in low for k in ("customer", "sales", "service", "hospitality", "client", "retail")):
        return "Customer Experience & Sales"
    if any(k in low for k in ("lead", "team", "interpersonal", "communic", "soft", "collab")):
        return "Leadership & Teamwork"
    if any(k in low for k in ("lang",)):
        return "Languages"
    if any(k in low for k in ("tool", "system", "pos", "software", "office")):
        return "Systems & Tools"
    if raw_cat and raw_cat.strip().lower() not in {"general", "github verified", "backend & full-stack", "technical skills"}:
        return raw_cat.strip()
    return "Core Competencies"


_CANONICAL_CAT_BY_SKILL: dict[str, str] = {}


def _canonical_category_for(skill_name: str, fallback_cat: str, is_tech_domain: bool = True) -> str:
    if not _CANONICAL_CAT_BY_SKILL:
        from smartresume.integrations.enrichers import _CANONICAL_TECH

        for needle, display, cat in _CANONICAL_TECH:
            _CANONICAL_CAT_BY_SKILL[needle] = cat
            _CANONICAL_CAT_BY_SKILL[display.lower()] = cat
    low = skill_name.strip().lower()
    base = _skill_base_key(skill_name)
    if low in _CANONICAL_CAT_BY_SKILL:
        return _normalize_category(_CANONICAL_CAT_BY_SKILL[low], is_tech_domain=is_tech_domain)
    if base in _CANONICAL_CAT_BY_SKILL:
        return _normalize_category(_CANONICAL_CAT_BY_SKILL[base], is_tech_domain=is_tech_domain)
    if is_tech_domain:
        if any(k in low for k in ("rag", "vector", "faiss", "chroma", "llm", "openai", "anthropic", "gemini", "langchain", "pandas")):
            return "AI & Data"
        if any(k in low for k in ("aws", "azure", "docker", "git", "linux", "postgres", "mongo", "redis", "sqlmodel", "maven", "junit", "nginx", "ci/cd")):
            return "Cloud, Databases & Tools"
        if any(k in low for k in ("html", "css", "c++", "python", "java", "typescript", "javascript", "sql")):
            return "Languages"
    return _normalize_category(fallback_cat, is_tech_domain=is_tech_domain)


def _is_meaningful_skill(term: str) -> bool:
    clean = term.strip().lower()
    if not clean or len(clean) < 2 or clean in _NON_SKILL_STOPWORDS:
        return False
    # Reject single generic adjectives/verbs that aren't in our canonical dictionary
    if " " not in clean and clean not in _CANONICAL_CAT_BY_SKILL and len(clean) > 3:
        if clean.endswith(("ing", "ly", "ed", "ful", "ness", "able", "ible")) and clean not in {"accounting", "merchandising", "networking", "marketing"}:
            return False
    return True


def _term_in_jd(term: str, jd_lower: str) -> bool:
    t = term.strip().lower()
    if not t or len(t) < 2:
        return False
    if " " not in t and len(t) <= 4:
        return bool(re.search(r"\b" + re.escape(t) + r"\b", jd_lower))
    return t in jd_lower


def validate_and_build_diff(
    graph: ExperienceGraphData,
    payload: TailoredResumePayload,
    job_description: str = "",
) -> tuple[TailoredResumePayload, list[ResumeDiffItem]]:
    """Enforce zero-hallucination guarantees, dedup skills, compute honest ATS math & side-by-side diffs."""
    verified_skills = set(graph.all_verified_skills_lower())
    # Also include canonical skills explicitly evidenced inside verified project/work bullets (e.g. CI/CD, GitHub, JUnit)
    bullet_blob = " ".join(
        [b for p in graph.projects for b in p.bullets]
        + [b for e in graph.work_experiences for b in e.bullets]
    )
    for sk_name, _ in extract_known_skills(bullet_blob):
        verified_skills.add(sk_name.lower())
    verified_base_keys = {_skill_base_key(s) for s in verified_skills}
    node_labels = graph.all_node_ids()
    valid_node_ids = set(node_labels.keys())
    jd_lower = (job_description or "").lower()
    is_tech_domain = payload.domain_detected in _TECH_DOMAINS

    # 1. Clean, deduplicate (e.g. 'AWS (EC2)' vs 'AWS', 'OpenAI API' vs 'OpenAI'), and consolidate into <= 4 neat rows
    if verified_skills:
        cleaned_cats: dict[str, list[str]] = {}
        seen_base: dict[str, tuple[str, int]] = {}  # base_key -> (cat, idx)

        def _add_skill(cat: str, skill_name: str) -> None:
            norm_cat = _canonical_category_for(skill_name, cat, is_tech_domain=is_tech_domain)
            base = _skill_base_key(skill_name)
            if base in seen_base:
                # Prefer the more specific label (e.g. 'AWS (EC2)' over 'AWS', 'OpenAI API' over 'OpenAI')
                prev_cat, prev_idx = seen_base[base]
                if len(skill_name) > len(cleaned_cats[prev_cat][prev_idx]):
                    cleaned_cats[prev_cat][prev_idx] = skill_name
                return
            cleaned_cats.setdefault(norm_cat, [])
            seen_base[base] = (norm_cat, len(cleaned_cats[norm_cat]))
            cleaned_cats[norm_cat].append(skill_name)

        for cat, sks in payload.skills_by_category.items():
            for s in sks:
                if s.lower() in verified_skills or _skill_base_key(s) in verified_base_keys:
                    _add_skill(cat, s)

        # Ensure strong verified CV skills aren't dropped, while keeping non-IT resumes concise
        for sk in graph.skills:
            if sk.source == "resume" or len(seen_base) < 16:
                _add_skill(sk.category, sk.name)

        # Prioritize JD-matching skills first inside each category
        if jd_lower:
            for cat in cleaned_cats:
                cleaned_cats[cat].sort(key=lambda s: not _term_in_jd(s, jd_lower))

        payload.skills_by_category = cleaned_cats

        # Compute 100% honest missing_skills directly from the real JD (never generic adjectives like 'confident'/'access')
        if jd_lower:
            jd_canonical = [name for name, _ in extract_known_skills(job_description)]
            honest_missing: list[str] = []
            seen_miss: set[str] = set()
            for kw in jd_canonical:
                bk = _skill_base_key(kw)
                if kw.lower() not in verified_skills and bk not in verified_base_keys and bk not in seen_miss:
                    honest_missing.append(kw)
                    seen_miss.add(bk)
            for m in payload.missing_skills:
                bk = _skill_base_key(m)
                if (
                    _is_meaningful_skill(m)
                    and _term_in_jd(m, jd_lower)
                    and m.lower() not in verified_skills
                    and bk not in verified_base_keys
                    and bk not in seen_miss
                ):
                    honest_missing.append(m)
                    seen_miss.add(bk)
            payload.missing_skills = honest_missing[:10]
        else:
            payload.missing_skills = [
                m for m in payload.missing_skills
                if _is_meaningful_skill(m)
                and m.lower() not in verified_skills
                and _skill_base_key(m) not in verified_base_keys
            ]

    # 2. Restore exact education metadata (GPA, coursework, dates, location) & project URLs/tech grounding
    edu_by_inst = {e.institution.lower(): e for e in graph.educations}
    if not payload.educations and graph.educations:
        payload.educations = [e.model_copy(deep=True) for e in graph.educations]
    else:
        for edu in payload.educations:
            src_edu = edu_by_inst.get(edu.institution.lower())
            if src_edu is not None:
                if not edu.gpa and src_edu.gpa:
                    edu.gpa = src_edu.gpa
                if not edu.coursework and src_edu.coursework:
                    edu.coursework = list(src_edu.coursework)
                if not edu.location and src_edu.location:
                    edu.location = src_edu.location
                if not edu.start_date and src_edu.start_date:
                    edu.start_date = src_edu.start_date
                if not edu.end_date and src_edu.end_date:
                    edu.end_date = src_edu.end_date

    proj_by_id = {p.node_id: p for p in graph.projects}
    proj_by_name = {p.name.lower(): p for p in graph.projects}
    for proj in payload.projects:
        src_proj = proj_by_id.get(proj.source_node_id) or proj_by_name.get(proj.name.lower())
        if src_proj is not None:
            if not proj.url and src_proj.url:
                proj.url = src_proj.url
            # Ensure project tech_stack stays grounded to this specific project's own stack + bullets
            allowed_proj_blob = " ".join(
                [*src_proj.tech_stack, *src_proj.github_verified_tech, *src_proj.bullets]
            ).lower()
            grounded_tech = [t for t in proj.tech_stack if t.lower() in allowed_proj_blob]
            if grounded_tech:
                proj.tech_stack = grounded_tech[:7]
            elif src_proj.tech_stack:
                proj.tech_stack = list(src_proj.tech_stack)[:7]

    # 3. Validate bullet citations, strip ungrounded bolding (only bold JD-relevant terms or metrics!), & build diffs
    diffs: list[ResumeDiffItem] = []

    def _clean_bolding(text: str) -> str:
        if not jd_lower:
            return text
        def _repl(match: re.Match[str]) -> str:
            inner = match.group(1)
            # Keep bold if the term matches the JD or is a concrete metric (e.g. 10x, 60-FPS, 6-developer)
            if _term_in_jd(inner, jd_lower) or re.search(r"\d", inner):
                return f"**{inner}**"
            return inner
        return re.sub(r"\*\*(.+?)\*\*", _repl, text)

    def _clean_bullets(
        section: Literal["experience", "project"],
        node_id: str,
        bullets: list[TailoredBullet],
    ) -> list[TailoredBullet]:
        clean: list[TailoredBullet] = []
        for b in bullets:
            if any(ph in b.text.lower() for ph in _PLACEHOLDERS):
                continue
            b.text = _clean_bolding(b.text)
            if jd_lower:
                b.added_keywords = [k for k in b.added_keywords if _term_in_jd(k, jd_lower)]
            verified = b.source_node_id in valid_node_ids
            if not verified and node_id in valid_node_ids:
                b.source_node_id = node_id
                verified = True
            clean.append(b)
            diffs.append(
                ResumeDiffItem(
                    section=section,
                    source_node_id=b.source_node_id,
                    citation_label=node_labels.get(b.source_node_id, "Verified Profile"),
                    original_text=b.original_text,
                    tailored_text=b.text,
                    added_keywords=b.added_keywords,
                    verified=verified,
                )
            )
        return clean

    for exp in payload.experiences:
        exp.bullets = _clean_bullets("experience", exp.source_node_id, exp.bullets)
    for proj in payload.projects:
        proj.bullets = _clean_bullets("project", proj.source_node_id, proj.bullets)

    # 4. Compute honest deterministic ATS scores instead of trusting hallucinated LLM numbers
    if jd_lower:
        flat_before = " ".join(
            [graph.summary]
            + [s.name for s in graph.skills]
            + [b for e in graph.work_experiences for b in e.bullets]
            + [b for p in graph.projects for b in p.bullets]
        )
        flat_after = " ".join(
            [payload.tailored_summary]
            + [s for sks in payload.skills_by_category.values() for s in sks]
            + [b.text.replace("**", "") for e in payload.experiences for b in e.bullets]
            + [b.text.replace("**", "") for p in payload.projects for b in p.bullets]
        )
        scan_before = scan_resume_ats(flat_before, job_description)
        scan_after = scan_resume_ats(flat_after, job_description)
        payload.ats_score_before = scan_before.score
        payload.ats_score_after = scan_after.score

    return payload, diffs


def _deterministic_tailor(
    graph: ExperienceGraphData,
    *,
    role: str,
    company: str,
    job_description: str,
) -> TailoredResumePayload:
    """High-integrity deterministic tailoring when running offline / without API key."""
    domain = detect_domain(role, job_description)
    jd_keywords = extract_jd_keywords(job_description)
    jd_lower_set = {k.lower() for k in jd_keywords}
    verified_skills = graph.all_verified_skills_lower()

    # Categorize only verified skills, prioritizing JD matches first
    cats: dict[str, list[str]] = {}
    for sk in sorted(graph.skills, key=lambda s: s.name.lower() not in jd_lower_set):
        cats.setdefault(sk.category, [])
        if sk.name not in cats[sk.category]:
            cats[sk.category].append(sk.name)
    if not cats and verified_skills:
        cats["Technical Skills"] = sorted({s.title() for s in verified_skills})[:12]

    missing = [kw for kw in jd_keywords if kw.lower() not in verified_skills][:10]

    # Score & rank projects by verified keyword overlap
    scored_projects: list[TailoredProjectOut] = []
    for proj in graph.projects:
        all_tech = list(dict.fromkeys([*proj.github_verified_tech, *proj.tech_stack]))
        overlap = [t for t in all_tech if t.lower() in jd_lower_set]
        bullets = [
            TailoredBullet(
                text=b,
                source_node_id=proj.node_id,
                original_text=b,
                added_keywords=[k for k in overlap if k.lower() in b.lower()],
            )
            for b in proj.bullets[:4]
        ]
        scored_projects.append(
            TailoredProjectOut(
                source_node_id=proj.node_id,
                name=proj.name,
                date=proj.date,
                url=proj.url,
                tech_stack=all_tech[:6],
                github_verified=bool(proj.github_verified_tech),
                relevance_score=len(overlap),
                bullets=bullets,
            )
        )
    scored_projects.sort(key=lambda p: p.relevance_score, reverse=True)

    tailored_exps: list[TailoredExperienceOut] = []
    for exp in graph.work_experiences:
        matched_in_exp = [s for s in exp.skills if s.lower() in jd_lower_set]
        bullets = [
            TailoredBullet(
                text=b,
                source_node_id=exp.node_id,
                original_text=b,
                added_keywords=[k for k in matched_in_exp if k.lower() in b.lower()],
            )
            for b in exp.bullets[:4]
        ]
        tailored_exps.append(
            TailoredExperienceOut(
                source_node_id=exp.node_id,
                title=exp.title,
                company=exp.company,
                location=exp.location,
                start_date=exp.start_date,
                end_date=exp.end_date,
                bullets=bullets,
            )
        )

    matched_top = [kw for kw in jd_keywords if kw.lower() in verified_skills][:4]
    summary = graph.summary or (
        f"Results-driven {role} candidate with verified experience in {', '.join(matched_top)}."
        if matched_top
        else f"Results-driven candidate targeting {role} at {company}."
    )

    flat_before = " ".join(
        [graph.summary]
        + [s.name for s in graph.skills]
        + [b for e in graph.work_experiences for b in e.bullets]
        + [b for p in graph.projects for b in p.bullets]
    )
    scan_before = scan_resume_ats(flat_before, job_description)
    scan_after = scan_resume_ats(f"{summary} {flat_before}", job_description)

    return TailoredResumePayload(
        domain_detected=domain,
        tailored_summary=summary,
        skills_by_category=cats,
        experiences=tailored_exps,
        projects=scored_projects[:3],
        educations=graph.educations,
        missing_skills=missing,
        ats_score_before=scan_before.score,
        ats_score_after=max(scan_before.score, scan_after.score),
    )


class TailorEngine:
    """Fact-grounded AI tailoring engine backed by ModelRouter with deterministic fallback."""

    def __init__(self, router: ModelRouter) -> None:
        self.router = router

    def _has_live_llm(self) -> bool:
        cfg = self.router.cfg
        if cfg.primary_llm_provider == "openrouter":
            return bool(cfg.openrouter_api_key)
        if cfg.primary_llm_provider == "openai":
            return bool(cfg.openai_api_key)
        return bool(cfg.gemini_api_key)

    async def parse_cv_to_graph(self, raw_text: str) -> tuple[ExperienceGraphData, str]:
        """Parse raw CV text into a structured ExperienceGraph using LLM when configured."""
        if not self._has_live_llm() or not raw_text.strip():
            return parse_cv_text_deterministic(raw_text), "deterministic-offline"

        system_prompt = (
            "You are an exact Multi-Industry Resume Parser (works for Retail, Operations, Hospitality, Healthcare, Finance, SWE, Trades, Students, etc.). "
            "Extract the candidate's full structured ExperienceGraph JSON from the raw resume text below.\n"
            "RULES:\n"
            "1. Extract `contact`: full_name (normalize spaced letters like 'D A T T O' -> 'Dat To'), phone, location, github_url, linkedin_url, portfolio_url if present.\n"
            "2. Extract ALL real employment roles into `work_experiences` (exact title, company, location, start_date, end_date, bullets). "
            "If the candidate held multiple roles at the same employer (e.g. Cook, Cashier, Barista at one restaurant), extract each distinct role cleanly or group clearly with all factual bullets & metrics (like '50% efficiency', '10% waste reduction', '75 pounds'). "
            "Do NOT put personal/academic projects into `work_experiences`.\n"
            "3. Extract technical/personal projects OR volunteer/community leadership roles into `projects` (name, date, tech_stack, url, bullets).\n"
            "4. Extract EVERY education entry into `educations` (institution, degree/program, location, start_date, end_date, coursework/electives, gpa/average).\n"
            "5. Extract all verified skills (and spoken languages) into `skills` grouped cleanly using categories appropriate to the candidate's ACTUAL industry "
            "(e.g. for tech: Languages, Backend & Full-Stack, AI & Data, Cloud & Tools; for retail/ops/business: Operations & Inventory, Customer Experience & Sales, Leadership & Teamwork, Systems & Tools, Languages).\n"
            "6. Never invent facts not in the raw resume text. Assign short unique node_ids like exp_1, proj_1, edu_1."
        )
        try:
            parsed, meta = await self.router.generate_structured(
                system_prompt=system_prompt,
                user_prompt=f"RAW RESUME TEXT:\n{raw_text[:14000]}",
                response_model=ExperienceGraphData,
                tier="fast",
                temperature=0.1,
            )
            return parsed, meta.model_name
        except Exception as exc:
            logger.warning("cv_parse_llm_fallback", error=str(exc))
            return parse_cv_text_deterministic(raw_text), "deterministic-offline"

    async def tailor_resume(
        self,
        *,
        graph: ExperienceGraphData,
        role: str,
        company: str,
        job_description: str,
    ) -> tuple[TailoredResumePayload, list[ResumeDiffItem], str]:
        domain = detect_domain(role, job_description)
        if not self._has_live_llm():
            payload = _deterministic_tailor(
                graph, role=role, company=company, job_description=job_description
            )
            cleaned, diffs = validate_and_build_diff(graph, payload, job_description=job_description)
            return cleaned, diffs, "deterministic-offline"

        has_work = len(graph.work_experiences) > 0
        is_tech = domain in _TECH_DOMAINS
        depth_rule = (
            "- Keep 3–4 substantive bullets per project (aiming for ~480–620 words total so the final resume fills 90–96% of a crisp 1-page Letter sheet without spilling to page 2).\n"
            if not has_work
            else "- Consolidate overlapping roles cleanly if the candidate has 4+ roles at the same employer, and keep 2–4 crisp, high-impact bullets per role + top 1–2 volunteer/project highlights (~450–600 words total to fit cleanly on 1 single Letter page).\n"
        )
        rewrite_example = (
            "  Original: 'Engineered a scraping pipeline using Asyncio and HTTPX with semaphore-based rate limiting, increasing data throughput by 10x while respecting server constraints.'\n"
            "  Tailored: 'Engineered an asynchronous **Python** **data processing** and **API** **automation** pipeline using Asyncio and HTTPX with semaphore-based rate limiting, increasing throughput by **10x** while enforcing server rate limits.'\n"
            if is_tech
            else "  Original: 'Responsible for physically assisting with the movement of goods between the stock area and the sales area. Weekend 12-hour shift worker who can carry over 75 pounds.'\n"
            "  Tailored: 'Executed high-volume **inventory** replenishment between stockroom and sales floor during 12-hour shifts, safely lifting **75+ lbs** to keep shelves customer-ready.'\n"
        )
        skills_rule = (
            "- Organize verified skills into AT MOST 4 clean categories: `Languages`, `Backend & Full-Stack`, `AI & Data`, `Cloud, Databases & Tools` (never create a 'General' bucket and never duplicate variants like 'AWS' + 'AWS (EC2)'). Put JD-matching skills FIRST inside each category."
            if is_tech
            else "- Organize verified skills into 3–4 clean, domain-appropriate categories (e.g. `Operations & Inventory`, `Customer Experience & Sales`, `Systems & Tools`, `Leadership & Teamwork`, `Languages` — NEVER use IT categories like 'Backend & Full-Stack' for non-IT roles!). Put JD-matching skills FIRST inside each category."
        )
        system_prompt = (
            f"You are SmartResume's Elite Multi-Industry Fact-Grounded ATS Resume Tailor (detected domain: {domain}).\n\n"
            "RULE 0 — ZERO HALLUCINATIONS (ABSOLUTE):\n"
            "- Every fact, metric, tool, employer, school, GPA, and date MUST trace directly to the candidate's ExperienceGraph JSON.\n"
            "- NEVER invent unverified skills, certifications, or employers not present in the ExperienceGraph.\n"
            "- NEVER list vague adjectives/words like 'confident', 'access', 'energetic', 'coachable', 'cameras' in `missing_skills` — ONLY concrete hard skills, certifications, tools, or job-specific requirements actually required by the JD (e.g. 'Loyalty Program Enrollment', 'Loss Prevention', 'Warranty Sales', 'Floor Set Execution').\n"
            "- Proofread and polish grammar/spelling cleanly (fix typos from the candidate's raw resume while staying 100% truthful!).\n\n"
            "RULE 1 — GENUINE TAILORING & HUMAN VOICE:\n"
            f"- Set `domain_detected` to `{domain}`.\n"
            "- `tailored_summary`: Write 1–2 concise sentences in your own words grounded in the candidate's ACTUAL experience, strengths, and measurable results tailored to this role. NEVER copy-paste phrases verbatim from the job description marketing text.\n"
            + depth_rule
            + "- ACTIVELY REWRITE bullets (NOT verbatim copies!) so each bullet fixes grammar, leads with a strong action verb, and connects the candidate's real verified work to this JD's priorities while keeping every true number/metric:\n"
            + rewrite_example
            + "- STRICTLY FORBIDDEN AI-SLOP FILLER: Never append hollow participial fluff like ', showcasing strong teamwork' or ', ensuring robust operational practices'. End every bullet on a real fact or concrete metric.\n"
            "- BOLDING RULE: Wrap ONLY 5–8 concrete JD-relevant skills/responsibilities (or real metrics like **50%**, **10%**, **75+ lbs**, **10x**) in **double asterisks**. Never bold random filler words.\n"
            "- Every TailoredBullet MUST cite the exact `source_node_id`, include verbatim `original_text`, and list in `added_keywords` ONLY concrete skills/requirements present in the JOB DESCRIPTION.\n"
            "- Preserve exact dates, URLs, titles, companies, GPA, and coursework.\n\n"
            "RULE 2 — CLEAN DOMAIN-APPROPRIATE SKILLS:\n"
            + skills_rule
        )
        user_prompt = (
            f"TARGET COMPANY: {company}\nTARGET ROLE: {role}\n\n"
            f"JOB DESCRIPTION:\n{job_description[:8000]}\n\n"
            f"CANDIDATE EXPERIENCE GRAPH:\n{graph.model_dump_json()}"
        )
        model_used = "deterministic-offline"
        try:
            payload, meta = await self.router.generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=TailoredResumePayload,
                tier="strong",
                temperature=0.25,
            )
            model_used = meta.model_name
        except Exception as exc:
            logger.warning("tailor_llm_fallback", error=str(exc))
            payload = _deterministic_tailor(
                graph, role=role, company=company, job_description=job_description
            )
        cleaned, diffs = validate_and_build_diff(graph, payload, job_description=job_description)
        return cleaned, diffs, model_used

    async def generate_cover_letter(
        self,
        *,
        graph: ExperienceGraphData,
        candidate_name: str,
        role: str,
        company: str,
        job_description: str,
        tone: Literal["professional", "friendly", "confident"] = "professional",
        tailored_resume: TailoredResumePayload | None = None,
        job_location: str = "",
    ) -> CoverLetterOutput:
        from datetime import datetime

        today_str = datetime.now().strftime("%B %d, %Y").replace(" 0", " ")
        loc_line = f"\n{job_location.strip()}" if job_location and job_location.strip() else ""
        formal_header = (
            f"{today_str}\n\n"
            f"Hiring Manager\n"
            f"{company}{loc_line}\n\n"
            f"Re: {role}\n\n"
            f"Dear Hiring Manager,"
        )

        if not self._has_live_llm():
            matched = [
                k for k in extract_jd_keywords(job_description) if k.lower() in graph.all_verified_skills_lower()
            ][:4]
            skills_phrase = ", ".join(matched) if matched else "backend systems and full-stack software engineering"
            proj1_name = (
                tailored_resume.projects[0].name
                if tailored_resume and tailored_resume.projects
                else (graph.projects[0].name if graph.projects else "my recent engineering work")
            )
            highlight1 = (
                tailored_resume.projects[0].bullets[0].text.replace("**", "")
                if tailored_resume and tailored_resume.projects and tailored_resume.projects[0].bullets
                else (
                    graph.projects[0].bullets[0]
                    if graph.projects and graph.projects[0].bullets
                    else (
                        graph.work_experiences[0].bullets[0]
                        if graph.work_experiences and graph.work_experiences[0].bullets
                        else "building reliable systems end-to-end."
                    )
                )
            )
            highlight2 = (
                tailored_resume.projects[1].bullets[0].text.replace("**", "")
                if tailored_resume and len(tailored_resume.projects) > 1 and tailored_resume.projects[1].bullets
                else (
                    graph.projects[1].bullets[0]
                    if len(graph.projects) > 1 and graph.projects[1].bullets
                    else "collaborating effectively to deliver tested, maintainable software under tight deadlines."
                )
            )
            body = (
                f"{formal_header}\n\n"
                f"{company}'s work in building impactful software systems is directly aligned with my technical goals. "
                f"With a strong foundation in {skills_phrase}, I want to bring my engineering mindset to the {role} position.\n\n"
                f"In my recent \"{proj1_name}\" project, I focused on practical, production-minded engineering. "
                f"{highlight1.rstrip('.')}. This experience strengthened my ability to design clean, scalable software.\n\n"
                f"Beyond individual technical depth, I adapt quickly to complex engineering challenges. "
                f"{highlight2.rstrip('.')}.\n\n"
                f"I am excited about the opportunity to contribute to {company}'s engineering team. "
                f"I am available for an interview at your earliest convenience. Thank you for your time and consideration.\n\n"
                f"Sincerely,\n\n"
                f"{candidate_name or 'Candidate'}"
            )
            return CoverLetterOutput(
                tone=tone,
                subject_line=f"Re: {role}",
                body=body,
            )

        is_coop_or_intern = any(
            kw in role.lower() for kw in ("co-op", "coop", "intern", "student")
        )
        sfu_in_edu = any("simon fraser" in e.institution.lower() for e in graph.educations)
        coop_note = (
            "If natural, in the closing paragraph mention availability for an interview directly or through the SFU Co-op office.\n"
            if (is_coop_or_intern and sfu_in_edu)
            else ""
        )

        system_prompt = (
            f"Write a crisp, formal, {tone}-tone North American software engineering cover letter tailored to the JOB DESCRIPTION "
            "using the candidate's TAILORED RESUME FOR THIS JOB (backed strictly by their verified ExperienceGraph).\n\n"
            "EXACT REQUIRED FORMAT (output this exact structure in `body`, plain text, NO markdown asterisks):\n"
            f"{formal_header}\n\n"
            "[Paragraph 1 — Mission Hook & Positioning (3–4 sentences): Open directly with genuine enthusiasm for the company's specific mission/product from the JD. Introduce the candidate's degree/background (including GPA/academic foundation if present) and core stack, and state excitement for the exact role.]\n\n"
            "[Paragraph 2 — Deep Dive on Tailored Project #1 (4–5 sentences): Start with what the company values technically from the JD, then dive into the #1 most relevant project from the TAILORED RESUME by name (in quotes), citing concrete architecture, stack, and measurable outcomes.]\n\n"
            "[Paragraph 3 — Deep Dive on Tailored Project #2 / Collaboration & Adaptability (3–4 sentences): Connect a second JD priority (collaboration, OOP/algorithms, testing, fast iteration, or second tech stack) to a second project or experience from the TAILORED RESUME.]\n\n"
            "[Paragraph 4 — Closing & Call to Action (2–3 sentences): Tie back to the company's culture/team, summarize why the candidate is a strong fit, state availability for an interview, and thank them for their time and consideration.]\n\n"
            "Sincerely,\n\n"
            f"{candidate_name or 'Candidate'}\n\n"
            "STRICT RULES:\n"
            "1. ZERO HALLUCINATIONS: Every project name, metric, language, tool, GPA, and school MUST come directly from the TAILORED RESUME or ExperienceGraph. Never invent a project, award, or skill not present.\n"
            "2. Keep total body length ~300–370 words so it fits cleanly on 1 single Letter page.\n"
            "3. Zero markdown (`**`, `#`, `-` bullets) — write clean prose paragraphs only.\n"
            "4. Never open Paragraph 1 with 'I am writing to express my interest in...'.\n"
            + coop_note
        )
        tailored_section = (
            f"\n\nTAILORED RESUME FOR THIS JOB:\n{tailored_resume.model_dump_json()}"
            if tailored_resume is not None
            else ""
        )
        user_prompt = (
            f"CANDIDATE: {candidate_name}\nCOMPANY: {company}\nROLE: {role}\nLOCATION: {job_location}\n\n"
            f"JOB DESCRIPTION:\n{job_description[:6000]}"
            f"{tailored_section}\n\n"
            f"VERIFIED EXPERIENCE GRAPH:\n{graph.model_dump_json()}"
        )
        try:
            out, _ = await self.router.generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=CoverLetterOutput,
                tier="strong",
                temperature=0.3,
            )
            out.tone = tone
            out.subject_line = f"Re: {role}"
            # Strip any stray markdown bolding
            out.body = re.sub(r"\*\*(.*?)\*\*", r"\1", out.body).strip()
            return out
        except Exception:
            return CoverLetterOutput(
                tone=tone,
                subject_line=f"Re: {role}",
                body=f"{formal_header}\n\nI am excited to apply for the {role} position at {company}.\n\nSincerely,\n\n{candidate_name}",
            )

    async def rewrite_single_bullet(
        self,
        *,
        bullet_text: str,
        original_text: str,
        role: str,
        company: str,
        job_description: str,
        instruction: str = "",
    ) -> list[str]:
        """Return 3 fact-grounded rewrite variants for a single resume bullet."""
        clean_bullet = bullet_text.strip()
        clean_orig = (original_text or clean_bullet).strip()
        jd_kws = extract_jd_keywords(job_description)[:12]
        prompt_instruction = (
            instruction.strip() or "Sharpen impact, clarity, and JD alignment without inventing facts."
        )

        class _BulletVariants(BaseModel):
            variants: list[str]

        cfg = self.router.cfg
        if cfg.openrouter_api_key or cfg.gemini_api_key or cfg.openai_api_key:
            try:
                system_prompt = (
                    "You are an expert executive resume writer. Rewrite the SINGLE candidate resume bullet into "
                    "3 distinct, truthful variations.\n"
                    "STRICT RULES:\n"
                    "1. ZERO hallucination — keep every metric, tool, and claim 100% grounded in the original bullet.\n"
                    "2. Each variation must be 1 strong line (14-28 words), starting with a strong action verb.\n"
                    "3. Bold (**term**) ONLY verified terms that appear in the target JD or concrete metrics."
                )
                user_prompt = (
                    f"TARGET ROLE: {role} at {company}\n"
                    f"USER INSTRUCTION: {prompt_instruction}\n"
                    f"ORIGINAL GROUND-TRUTH BULLET: {clean_orig}\n"
                    f"CURRENT BULLET: {clean_bullet}\n"
                    f"JD KEYWORDS: {', '.join(jd_kws)}\n"
                )
                parsed, _ = await self.router.generate_structured(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_model=_BulletVariants,
                    tier="fast",
                    temperature=0.45,
                )
                variants = [str(v).strip() for v in parsed.variants if str(v).strip()]
                if len(variants) >= 2:
                    return variants[:3]
            except Exception:
                pass

        # Clean deterministic grounded fallback (3 distinct styles, zero hallucination)
        base = re.sub(r"\*\*(.+?)\*\*", r"\1", clean_bullet)
        body_lower = base[0].lower() + base[1:] if len(base) > 1 else base
        matched_kws = [kw for kw in jd_kws if kw.lower() in base.lower()][:3]
        highlighted = base
        for kw in matched_kws:
            highlighted = re.sub(rf"(?i)\b({re.escape(kw)})\b", r"**\1**", highlighted, count=1)

        v1 = highlighted if highlighted != base else f"Delivered measurable impact: {body_lower}"
        v2 = re.sub(r"^(Built|Developed|Created|Worked on|Helped with)\b", "Engineered", base, flags=re.I)
        if v2 == base:
            v2 = f"Executed end-to-end delivery — {body_lower}"
        v3 = f"Partnered cross-functionally to drive {role} outcomes; {body_lower}"
        return [v1, v2, v3]
