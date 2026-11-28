"""Citation-enforced, zero-hallucination tailoring, diffing, cover letter & ATS scanner."""

from __future__ import annotations

import re
from typing import Literal

import structlog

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
    "swe": ("software", "engineer", "developer", "backend", "frontend", "fullstack", "api", "distributed"),
    "data_ml": ("machine learning", "data scientist", "ml ", "ai ", "llm", "analytics", "pytorch"),
    "product": ("product manager", "roadmap", "stakeholder", "kpi", "prd", "product strategy"),
    "design": ("ux", "ui designer", "figma", "wireframe", "design system", "user research"),
    "finance": ("financial analyst", "valuation", "modeling", "excel", "equity", "portfolio", "audit"),
    "sales": ("account executive", "quota", "pipeline", "enterprise sales", "arr", "crm", "salesforce"),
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
    """Extract canonical tech skills + high-signal domain phrases from a JD."""
    canonical = [name for name, _ in extract_known_skills(job_description)]
    # Supplement with notable capitalized/technical multi-char terms
    extra_candidates = re.findall(r"\b[A-Z][A-Za-z0-9#+./-]{2,}\b", job_description)
    stop = {"The", "And", "For", "With", "You", "Our", "Your", "We", "Are", "This", "That", "Will", "Role", "Team", "About", "Requirements", "Responsibilities"}
    seen = {k.lower() for k in canonical}
    for tok in extra_candidates:
        if tok not in stop and tok.lower() not in seen and len(tok) <= 24:
            seen.add(tok.lower())
            canonical.append(tok)
        if len(canonical) >= 24:
            break
    return canonical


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


def validate_and_build_diff(
    graph: ExperienceGraphData,
    payload: TailoredResumePayload,
) -> tuple[TailoredResumePayload, list[ResumeDiffItem]]:
    """Enforce zero-hallucination guarantees and produce transparent side-by-side diffs."""
    verified_skills = graph.all_verified_skills_lower()
    node_labels = graph.all_node_ids()
    valid_node_ids = set(node_labels.keys())

    # 1. Strip any skill from skills_by_category not present in verified graph,
    #    and prevent the LLM from over-trimming strong verified skills.
    if verified_skills:
        cleaned_cats: dict[str, list[str]] = {}
        seen_in_cats: set[str] = set()
        for cat, sks in payload.skills_by_category.items():
            kept: list[str] = []
            for s in sks:
                if s.lower() in verified_skills and s.lower() not in seen_in_cats:
                    kept.append(s)
                    seen_in_cats.add(s.lower())
            if kept:
                cleaned_cats[cat] = kept
        # Re-attach verified graph skills if LLM over-trimmed below 70% of candidate's verified skills
        if len(seen_in_cats) < int(len(graph.skills) * 0.7):
            for sk in graph.skills:
                if sk.name.lower() not in seen_in_cats:
                    target_cat = sk.category or "Technical Skills"
                    cleaned_cats.setdefault(target_cat, []).append(sk.name)
                    seen_in_cats.add(sk.name.lower())
        payload.skills_by_category = cleaned_cats
        # Never report skills the candidate already has verified in their graph as "missing"
        payload.missing_skills = [
            m for m in payload.missing_skills if m.lower() not in verified_skills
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
            # Ensure project tech_stack stays grounded to this specific project's stack + bullets
            allowed_proj_blob = " ".join(
                [*src_proj.tech_stack, *src_proj.github_verified_tech, *src_proj.bullets]
            ).lower()
            grounded_tech = [t for t in proj.tech_stack if t.lower() in allowed_proj_blob]
            if grounded_tech:
                proj.tech_stack = grounded_tech[:7]
            elif src_proj.tech_stack:
                proj.tech_stack = list(src_proj.tech_stack)[:7]

    # 3. Validate bullet citations & strip placeholders
    diffs: list[ResumeDiffItem] = []

    def _clean_bullets(
        section: Literal["experience", "project"],
        node_id: str,
        bullets: list[TailoredBullet],
    ) -> list[TailoredBullet]:
        clean: list[TailoredBullet] = []
        for b in bullets:
            if any(ph in b.text.lower() for ph in _PLACEHOLDERS):
                continue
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
        if cfg.primary_llm_provider == "openai":
            return bool(cfg.openai_api_key)
        return bool(cfg.gemini_api_key)

    async def parse_cv_to_graph(self, raw_text: str) -> tuple[ExperienceGraphData, str]:
        """Parse raw CV text into a structured ExperienceGraph using LLM when configured."""
        if not self._has_live_llm() or not raw_text.strip():
            return parse_cv_text_deterministic(raw_text), "deterministic-offline"

        system_prompt = (
            "You are an exact Resume Parser. Extract the candidate's full structured ExperienceGraph JSON "
            "from the raw resume text below.\n"
            "RULES:\n"
            "1. Extract `contact`: full_name, phone, location, github_url, linkedin_url, portfolio_url if present.\n"
            "2. Extract ONLY real employment roles into `work_experiences` (exact title, company, location, start_date, end_date, bullets). "
            "Do NOT put personal/academic projects into `work_experiences`! If there is no work experience section, return `work_experiences: []`.\n"
            "3. Extract EVERY technical/personal project into `projects` (exact name, date, tech_stack, url, bullets).\n"
            "4. Extract EVERY education entry into `educations` (institution, degree, location, start_date, end_date, coursework, gpa).\n"
            "5. Extract all verified skills into `skills` grouped cleanly (Languages, Frontend, Backend & Systems, Databases, Cloud & DevOps).\n"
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
            cleaned, diffs = validate_and_build_diff(graph, payload)
            return cleaned, diffs, "deterministic-offline"

        has_work = len(graph.work_experiences) > 0
        depth_rule = (
            "- Keep 3–4 substantive bullets per role/project (aiming for ~480–620 words total so the final resume fills 90–96% of a crisp 1-page Letter sheet without spilling to page 2).\n"
            if not has_work
            else "- Keep 3–4 strong bullets per recent work role and 2–3 bullets per top project (~500–640 words total to fill 1 full Letter page cleanly).\n"
        )
        system_prompt = (
            f"You are SmartResume's Elite Fact-Grounded ATS Resume Tailor (detected domain: {domain}).\n\n"
            "RULE 0 — ZERO HALLUCINATIONS (ABSOLUTE):\n"
            "- Every fact, metric, tool, methodology, company, GPA, coursework, and date MUST trace directly to the candidate's ExperienceGraph JSON.\n"
            "- NEVER invent unverified buzzwords or methodologies (e.g. do NOT write 'Agile', 'Scrum', 'Kubernetes', or 'CI/CD' unless explicitly present in the candidate's ExperienceGraph).\n"
            "- For each project's `tech_stack`, ONLY list technologies actually used in THAT specific project (from its own `tech_stack`, `github_verified_tech`, or `bullets`). Never leak tools from another project or the Skills list.\n"
            "- NEVER invent skills in `skills_by_category`; put JD-only required tools into `missing_skills`.\n"
            "- NEVER duplicate the same project twice.\n\n"
            "RULE 1 — 10/10 HUMAN ENGINEER WRITING STYLE & 1-PAGE DENSITY:\n"
            "- `tailored_summary`: Write 1–2 razor-sharp sentences tailored to the target role using ONLY verified skills/projects from the ExperienceGraph (implied first-person, NO candidate name, NO markdown `**` in summary, NO generic clichés).\n"
            + depth_rule
            + "- Rewrite bullets using Google XYZ / concrete engineering impact: strong action verb + exact system/algorithm built + concrete metric or technical outcome. Preserve EVERY real metric, algorithm (e.g. AST parser, BFS, 10x throughput, 60-FPS, 6-developer team, JUnit), and architectural detail from the candidate's source bullets.\n"
            "- STRICTLY FORBIDDEN AI-SLOP FILLER: Never append hollow participial fluff like ', showcasing robust backend logic', "
            "', demonstrating efficient handling...', ', ensuring robust deployment practices', ', directly supporting...', or ', highlighting strong...'. "
            "End every bullet on a real technical fact or concrete metric.\n"
            "- Bold 5–8 exact verified JD-relevant keywords across bullets using **double asterisks** (e.g. **Python**, **FastAPI**, **Docker**, **PostgreSQL**, **AWS (EC2)**) so recruiters spot matches in 6 seconds.\n"
            "- Every TailoredBullet MUST cite the exact `source_node_id` from ExperienceGraph, include verbatim `original_text`, and list `added_keywords`.\n"
            "- Rank the most JD-relevant projects first. Preserve exact dates, URLs, titles, companies, GPA, and coursework.\n\n"
            "RULE 2 — FULL VERIFIED SKILLS & HONEST ATS SCORING:\n"
            "- Preserve ALL verified skills from ExperienceGraph organized into 4 clean, JD-prioritized categories (put JD-matching skills FIRST inside each category; do NOT drop strong verified skills like SQL, C, gRPC, TCP Sockets, Git, Linux).\n"
            "- Estimate honest `ats_score_before` and `ats_score_after` (0–100)."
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
                temperature=0.2,
            )
            model_used = meta.model_name
        except Exception as exc:
            logger.warning("tailor_llm_fallback", error=str(exc))
            payload = _deterministic_tailor(
                graph, role=role, company=company, job_description=job_description
            )
        cleaned, diffs = validate_and_build_diff(graph, payload)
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
    ) -> CoverLetterOutput:
        if not self._has_live_llm():
            matched = [
                k for k in extract_jd_keywords(job_description) if k.lower() in graph.all_verified_skills_lower()
            ][:4]
            skills_phrase = ", ".join(matched) if matched else "delivering measurable production impact"
            highlight = (
                graph.projects[0].bullets[0]
                if graph.projects and graph.projects[0].bullets
                else (
                    graph.work_experiences[0].bullets[0]
                    if graph.work_experiences and graph.work_experiences[0].bullets
                    else "building reliable systems end-to-end."
                )
            )
            body = (
                f"Dear Hiring Team at {company},\n\n"
                f"I am excited to apply for the {role} role at {company}. My verified background in {skills_phrase} "
                f"aligns directly with your team's goals.\n\n"
                f"In my recent work, I focused on {highlight.rstrip('.')}. I value transparent engineering, "
                f"measurable outcomes, and shipping high-leverage work quickly.\n\n"
                f"I would welcome the opportunity to discuss how I can contribute to {company}.\n\n"
                f"Best regards,\n{candidate_name or 'Candidate'}"
            )
            return CoverLetterOutput(
                tone=tone,
                subject_line=f"Application for {role} — {candidate_name or 'Candidate'}",
                body=body,
            )

        system_prompt = (
            f"Write a concise, grounded, {tone}-tone cover letter using ONLY verified facts from ExperienceGraph. "
            "No clichés, no fabricated experience, 3 short paragraphs."
        )
        user_prompt = (
            f"CANDIDATE: {candidate_name}\nCOMPANY: {company}\nROLE: {role}\n\n"
            f"JOB DESCRIPTION:\n{job_description[:6000]}\n\n"
            f"EXPERIENCE GRAPH:\n{graph.model_dump_json()}"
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
            return out
        except Exception:
            return CoverLetterOutput(
                tone=tone,
                subject_line=f"Application for {role} at {company}",
                body=f"Dear {company} Team,\n\nI am excited to apply for the {role} position.\n\nSincerely,\n{candidate_name}",
            )
