"""Studio service: ExperienceGraph, CV/GitHub ingestion, Tailoring Kits, Hosted Resumes."""

from __future__ import annotations

import io
import re
import secrets
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.ai.tailor import TailorEngine, scan_resume_ats
from smartresume.db.models import (
    AnswerLibraryEntry,
    ApplicationKit,
    ExperienceGraph,
    GlobalJob,
    HostedResume,
    User,
    UserJobMatch,
    UserProfile,
)
from smartresume.documents.renderer import (
    render_cover_letter_docx,
    render_cover_letter_html,
    render_cover_letter_pdf,
    render_resume_docx,
    render_resume_html,
    render_resume_pdf,
    render_resume_txt,
)
from smartresume.domain.experience import (
    CoverLetterOutput,
    ExperienceGraphData,
    ProjectNode,
    TailoredResumePayload,
    VerifiedSkill,
)
from smartresume.integrations.enrichers import (
    extract_known_skills,
    extract_text_from_cv_bytes,
    fetch_github_projects,
    image_mime_type,
    is_image_resume,
    is_setup_instruction_bullet,
)
from smartresume.integrations.storage import StorageBackend


def _proj_key(name: str) -> str:
    """Normalize project name by stripping parenthetical subtitles for smart dedup."""
    base = re.sub(r"\([^)]*\)", "", name or "")
    return re.sub(r"[^a-z0-9]+", "", base.lower())


def _merge_projects(primary: list[ProjectNode], secondary: list[ProjectNode]) -> list[ProjectNode]:
    """Merge CV projects and GitHub projects without duplicating entries like 'TitanSwarm (AI Co-Pilot)' + 'TitanSwarm'."""
    merged: list[ProjectNode] = []
    index_by_key: dict[str, int] = {}

    def _find_match(key: str) -> int | None:
        if key in index_by_key:
            return index_by_key[key]
        for existing_key, idx in index_by_key.items():
            if len(key) >= 4 and len(existing_key) >= 4 and (key in existing_key or existing_key in key):
                return idx
        return None

    for proj in primary:
        key = _proj_key(proj.name)
        if not key:
            continue
        index_by_key[key] = len(merged)
        merged.append(proj.model_copy(deep=True))

    def _is_placeholder_github_bullets(bullets: list[str]) -> bool:
        if not bullets:
            return True
        return any(is_setup_instruction_bullet(b) for b in bullets)

    for proj in secondary:
        key = _proj_key(proj.name)
        if not key:
            continue
        match_idx = _find_match(key)
        if match_idx is None and proj.url:
            url_low = proj.url.rstrip("/").lower()
            match_idx = next(
                (i for i, m in enumerate(merged) if m.url and m.url.rstrip("/").lower() == url_low),
                None,
            )
        if match_idx is not None:
            target = merged[match_idx]
            # Merge GitHub verified tech & URL into the existing project without duplicating
            target.github_verified_tech = list(
                dict.fromkeys([*target.github_verified_tech, *proj.github_verified_tech])
            )
            target.tech_stack = list(dict.fromkeys([*target.tech_stack, *proj.tech_stack]))[:8]
            if not target.url and proj.url:
                target.url = proj.url
            # Refresh GitHub-sourced projects (or stale 1-line placeholder bullets) with rich README bullets!
            if proj.bullets and (
                target.source == "github"
                or _is_placeholder_github_bullets(target.bullets)
            ):
                target.bullets = proj.bullets
                if target.source == "github" and proj.name:
                    target.name = proj.name
                if proj.date:
                    target.date = proj.date
        else:
            index_by_key[key] = len(merged)
            merged.append(proj.model_copy(deep=True))

    return merged


class StudioService:
    def __init__(
        self,
        session: AsyncSession,
        storage: StorageBackend,
        router: ModelRouter,
    ) -> None:
        self.session = session
        self.storage = storage
        self.router = router
        self.tailor = TailorEngine(router)

    async def _compute_graph_embedding(self, graph: ExperienceGraphData) -> list[float] | None:
        cfg = self.router.cfg
        has_key = bool(cfg.openai_api_key if cfg.embedding_provider == "openai" else cfg.gemini_api_key)
        if not has_key:
            return None
        parts = [
            graph.summary,
            "Skills: " + ", ".join(s.name for s in graph.skills[:30]),
            " ".join(f"{e.title} at {e.company}: {' '.join(e.bullets[:3])}" for e in graph.work_experiences[:4]),
            " ".join(f"{p.name} ({', '.join(p.tech_stack[:6])}): {' '.join(p.bullets[:3])}" for p in graph.projects[:5]),
        ]
        blob = " ".join(p for p in parts if p).strip()[:4000]
        if not blob:
            return None
        try:
            vecs = await self.router.embed_texts([blob])
            return vecs[0] if vecs else None
        except Exception:
            return None

    async def get_graph(self, user_id: uuid.UUID) -> ExperienceGraphData:
        res = await self.session.execute(
            select(ExperienceGraph).where(ExperienceGraph.user_id == user_id)
        )
        row = res.scalar_one_or_none()
        if row is None or not row.graph_json:
            return ExperienceGraphData()
        return ExperienceGraphData.model_validate(row.graph_json)

    async def save_graph(self, user_id: uuid.UUID, graph: ExperienceGraphData) -> ExperienceGraphData:
        embedding = await self._compute_graph_embedding(graph)
        res = await self.session.execute(
            select(ExperienceGraph).where(ExperienceGraph.user_id == user_id)
        )
        row = res.scalar_one_or_none()
        if row is None:
            row = ExperienceGraph(user_id=user_id, graph_json=graph.model_dump(), summary_embedding=embedding)
            self.session.add(row)
        else:
            row.graph_json = graph.model_dump()
            if embedding is not None:
                row.summary_embedding = embedding
        # Sync non-empty contact edits to UserProfile
        if graph.contact:
            prof_res = await self.session.execute(
                select(UserProfile).where(UserProfile.user_id == user_id)
            )
            prof = prof_res.scalar_one_or_none()
            if prof is not None:
                c = graph.contact
                if c.full_name:
                    prof.full_name = c.full_name
                if c.phone:
                    prof.phone = c.phone
                if c.location:
                    prof.location = c.location
                if c.github_url:
                    prof.github_url = c.github_url
                if c.linkedin_url:
                    prof.linkedin_url = c.linkedin_url
                if c.portfolio_url:
                    prof.portfolio_url = c.portfolio_url
        await self.session.commit()
        return graph

    async def reset_graph(self, user_id: uuid.UUID) -> ExperienceGraphData:
        """Completely wipe the user's stored ExperienceGraph and raw CV upload."""
        res = await self.session.execute(
            select(ExperienceGraph).where(ExperienceGraph.user_id == user_id)
        )
        row = res.scalar_one_or_none()
        old_key = row.raw_cv_r2_key if row else None
        empty = ExperienceGraphData()
        if row is not None:
            row.graph_json = empty.model_dump()
            row.raw_cv_r2_key = None
            row.github_snapshot_json = {}
            row.website_snapshot_json = {}
            row.summary_embedding = None
            await self.session.commit()
        if old_key:
            try:
                await self.storage.delete(old_key)
            except Exception:
                pass
        return empty

    async def ingest_cv(
        self,
        user_id: uuid.UUID,
        filename: str,
        data: bytes,
        *,
        keep_github: bool = False,
    ) -> ExperienceGraphData:
        safe_base = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename or "resume.txt").name).strip("._") or "resume.txt"
        safe_base = safe_base[:120]
        if is_image_resume(safe_base):
            text = await self.router.extract_text_from_image(data, mime_type=image_mime_type(safe_base))
        else:
            text = extract_text_from_cv_bytes(safe_base, data)
        parsed, _model_used = await self.tailor.parse_cv_to_graph(text)
        r2_key = f"users/{user_id}/uploads/{uuid.uuid4().hex}_{safe_base}"
        await self.storage.put_bytes(r2_key, data)

        # Clean replace by default: never leak skills/projects from a prior candidate/CV
        work_exps = [e for e in parsed.work_experiences if e.company != "Parsed from CV"]
        projects = list(parsed.projects)
        skills_map = {sk.name.lower(): sk for sk in parsed.skills}

        if keep_github:
            existing = await self.get_graph(user_id)
            gh_existing = [p for p in existing.projects if p.github_verified_tech or p.source == "github"]
            projects = _merge_projects(projects, gh_existing)
            for proj in gh_existing:
                for tech in proj.github_verified_tech:
                    skills_map.setdefault(
                        tech.lower(),
                        VerifiedSkill(name=tech, category="GitHub Verified", source="github"),
                    )

        replaced = ExperienceGraphData(
            contact=parsed.contact,
            summary=parsed.summary,
            skills=list(skills_map.values()),
            work_experiences=work_exps,
            projects=projects,
            educations=list(parsed.educations),
            certifications=list(parsed.certifications),
        )

        # Refresh UserProfile contact fields from the newly uploaded CV:
        # If replacing with a DIFFERENT person's CV, reset stale fields so an old city (e.g. Regina, SK) never bleeds over;
        # if re-uploading the SAME candidate's CV and the PDF has no city line, keep their saved profile location!
        prof_res = await self.session.execute(
            select(UserProfile).where(UserProfile.user_id == user_id)
        )
        prof = prof_res.scalar_one_or_none()
        if prof is not None and parsed.contact:
            c = parsed.contact
            same_person = bool(
                c.full_name
                and prof.full_name
                and c.full_name.strip().lower() == prof.full_name.strip().lower()
            )
            if c.full_name:
                prof.full_name = c.full_name
            prof.phone = c.phone or (prof.phone if same_person else "")
            prof.location = c.location or (prof.location if same_person else "")
            prof.github_url = c.github_url or (prof.github_url if same_person else "")
            prof.linkedin_url = c.linkedin_url or (prof.linkedin_url if same_person else "")
            prof.portfolio_url = c.portfolio_url or (prof.portfolio_url if same_person else "")
            # Also reflect preserved location back onto the stored graph contact so UI & previews stay in sync
            if not replaced.contact.location and prof.location:
                replaced.contact.location = prof.location

        embedding = await self._compute_graph_embedding(replaced)
        res = await self.session.execute(
            select(ExperienceGraph).where(ExperienceGraph.user_id == user_id)
        )
        row = res.scalar_one_or_none()
        old_key = row.raw_cv_r2_key if row else None
        if row is None:
            row = ExperienceGraph(
                user_id=user_id,
                graph_json=replaced.model_dump(),
                raw_cv_r2_key=r2_key,
                summary_embedding=embedding,
            )
            self.session.add(row)
        else:
            row.graph_json = replaced.model_dump()
            row.raw_cv_r2_key = r2_key
            if not keep_github:
                row.github_snapshot_json = {}
            row.summary_embedding = embedding
        await self.session.commit()
        if old_key and old_key != r2_key:
            try:
                await self.storage.delete(old_key)
            except Exception:
                pass
        return replaced

    async def enrich_github(self, user_id: uuid.UUID, github_username_or_url: str) -> ExperienceGraphData:
        existing = await self.get_graph(user_id)
        # Skip redundant LLM calls for repos that already have rich hand-written CV bullets (prevents rate-limit bursts!)
        existing_cv_keys = {
            _proj_key(p.name)
            for p in existing.projects
            if p.source != "github" and len(p.bullets) >= 2 and not any(is_setup_instruction_bullet(b) for b in p.bullets)
        }
        gh_projects = await fetch_github_projects(
            github_username_or_url,
            router=self.router,
            existing_cv_keys=existing_cv_keys,
        )

        merged_projects = _merge_projects(existing.projects, gh_projects)

        by_skill = {s.name.lower(): s for s in existing.skills}
        for proj in gh_projects:
            for tech in proj.github_verified_tech:
                known = extract_known_skills(tech)
                canonical_name, canonical_cat = known[0] if known else (tech, "Cloud, Databases & Tools")
                by_skill.setdefault(
                    canonical_name.lower(),
                    VerifiedSkill(name=canonical_name, category=canonical_cat, source="github"),
                )

        updated = existing.model_copy(
            update={"projects": merged_projects, "skills": list(by_skill.values())}
        )
        embedding = await self._compute_graph_embedding(updated)
        res = await self.session.execute(
            select(ExperienceGraph).where(ExperienceGraph.user_id == user_id)
        )
        row = res.scalar_one_or_none()
        if row is None:
            row = ExperienceGraph(
                user_id=user_id,
                graph_json=updated.model_dump(),
                github_snapshot_json={"projects": [p.model_dump() for p in gh_projects]},
                summary_embedding=embedding,
            )
            self.session.add(row)
        else:
            row.graph_json = updated.model_dump()
            row.github_snapshot_json = {"projects": [p.model_dump() for p in gh_projects]}
            if embedding is not None:
                row.summary_embedding = embedding
        await self.session.commit()
        return updated

    async def _contact_dict(self, user: User, graph: ExperienceGraphData | None = None) -> dict[str, str]:
        res = await self.session.execute(select(UserProfile).where(UserProfile.user_id == user.id))
        prof = res.scalar_one_or_none()
        c = graph.contact if graph and graph.contact else None
        return {
            "full_name": (
                (c.full_name if c and c.full_name else "")
                or (prof.full_name if prof and prof.full_name else "")
                or user.full_name
                or "Candidate"
            ),
            "email": (c.email if c and c.email else "") or user.email,
            "phone": (c.phone if c and c.phone else "") or (prof.phone if prof else ""),
            "location": (c.location if c and c.location else "") or (prof.location if prof else ""),
            "github_url": (c.github_url if c and c.github_url else "") or (prof.github_url if prof else ""),
            "linkedin_url": (c.linkedin_url if c and c.linkedin_url else "") or (prof.linkedin_url if prof else ""),
            "portfolio_url": (c.portfolio_url if c and c.portfolio_url else "") or (prof.portfolio_url if prof else ""),
        }

    async def create_tailored_kit(
        self,
        *,
        user: User,
        role: str,
        company: str,
        job_description: str,
        template_name: str = "latex_swe",
        match_id: uuid.UUID | None = None,
        tailor_mode: Literal["grounded", "stretch"] = "grounded",
    ) -> ApplicationKit:
        graph = await self.get_graph(user.id)
        payload, diffs, model_used = await self.tailor.tailor_resume(
            graph=graph,
            role=role,
            company=company,
            job_description=job_description,
            tailor_mode=tailor_mode,
        )
        contact = await self._contact_dict(user, graph)
        pdf_bytes = render_resume_pdf(contact, payload, template_name=template_name)
        docx_bytes = render_resume_docx(contact, payload, template_name=template_name)

        kit_id = uuid.uuid4()
        pdf_key = f"users/{user.id}/kits/{kit_id}/resume.pdf"
        docx_key = f"users/{user.id}/kits/{kit_id}/resume.docx"
        await self.storage.put_bytes(pdf_key, pdf_bytes, content_type="application/pdf")
        await self.storage.put_bytes(
            docx_key,
            docx_bytes,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

        kit = ApplicationKit(
            id=kit_id,
            user_id=user.id,
            match_id=match_id,
            template_name=template_name,
            ai_json={
                "role": role,
                "company": company,
                "job_description": job_description[:12000],
                "model_used": model_used,
                "ai_powered": model_used != "deterministic-offline",
                "payload": payload.model_dump(),
                "contact": contact,
            },
            diff_json={"items": [d.model_dump() for d in diffs]},
            resume_pdf_r2_key=pdf_key,
            resume_docx_r2_key=docx_key,
        )
        self.session.add(kit)
        await self.session.commit()
        await self.session.refresh(kit)
        return kit

    async def retailor_kit(
        self,
        *,
        user: User,
        kit: ApplicationKit,
        tailor_mode: Literal["grounded", "stretch"],
    ) -> ApplicationKit:
        """Re-tailor an existing ApplicationKit in place (e.g. toggling Grounded <-> Stretch + Study)."""
        graph = await self.get_graph(user.id)
        role = (kit.ai_json or {}).get("role") or "Target Role"
        company = (kit.ai_json or {}).get("company") or "Company"
        jd = await self.resolve_kit_job_description(kit)
        if len(jd.strip()) < 10:
            jd = f"{role} at {company}."

        payload, diffs, model_used = await self.tailor.tailor_resume(
            graph=graph,
            role=role,
            company=company,
            job_description=jd,
            tailor_mode=tailor_mode,
        )
        contact = await self._contact_dict(user, graph)
        style_options = (kit.ai_json or {}).get("style_options") or {}
        pdf_bytes = render_resume_pdf(contact, payload, template_name=kit.template_name, style_options=style_options)
        docx_bytes = render_resume_docx(contact, payload, template_name=kit.template_name, style_options=style_options)

        pdf_key = kit.resume_pdf_r2_key or f"users/{user.id}/kits/{kit.id}/resume.pdf"
        docx_key = kit.resume_docx_r2_key or f"users/{user.id}/kits/{kit.id}/resume.docx"
        await self.storage.put_bytes(pdf_key, pdf_bytes, content_type="application/pdf")
        await self.storage.put_bytes(
            docx_key,
            docx_bytes,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

        updated_ai = dict(kit.ai_json or {})
        updated_ai.update(
            {
                "role": role,
                "company": company,
                "job_description": jd[:12000],
                "model_used": model_used,
                "ai_powered": model_used != "deterministic-offline",
                "payload": payload.model_dump(),
                "contact": contact,
            }
        )
        kit.ai_json = updated_ai
        kit.diff_json = {"items": [d.model_dump() for d in diffs]}
        kit.resume_pdf_r2_key = pdf_key
        kit.resume_docx_r2_key = docx_key
        await self.session.commit()
        await self.session.refresh(kit)
        return kit

    async def update_kit_template(
        self,
        kit: ApplicationKit,
        template_name: Literal["latex_swe", "harvard", "modern", "classic"],
    ) -> ApplicationKit:
        kit.template_name = template_name
        contact = kit.ai_json.get("contact", {})
        style_options = kit.ai_json.get("style_options") or {}
        payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])
        pdf_bytes = render_resume_pdf(contact, payload, template_name=template_name, style_options=style_options)
        docx_bytes = render_resume_docx(contact, payload, template_name=template_name, style_options=style_options)
        pdf_key = kit.resume_pdf_r2_key or f"users/{kit.user_id}/kits/{kit.id}/resume.pdf"
        docx_key = kit.resume_docx_r2_key or f"users/{kit.user_id}/kits/{kit.id}/resume.docx"
        await self.storage.put_bytes(pdf_key, pdf_bytes, content_type="application/pdf")
        await self.storage.put_bytes(
            docx_key,
            docx_bytes,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        kit.resume_pdf_r2_key = pdf_key
        kit.resume_docx_r2_key = docx_key
        await self.session.commit()
        await self.session.refresh(kit)
        return kit

    async def update_kit_payload(
        self,
        kit: ApplicationKit,
        *,
        payload: TailoredResumePayload,
        style_options: dict[str, object] | None = None,
    ) -> tuple[ApplicationKit, list[str]]:
        """Inline-edit a tailored resume payload, re-score ATS against the saved JD, and regenerate blobs."""
        # Strip empty/whitespace-only bullets and blank skill rows cleanly before rendering
        for exp in payload.experiences:
            exp.bullets = [b for b in exp.bullets if (b.text or "").strip()]
        for proj in payload.projects:
            proj.bullets = [b for b in proj.bullets if (b.text or "").strip()]
        payload.skills_by_category = {
            k.strip(): [s.strip() for s in v if s and s.strip()]
            for k, v in (payload.skills_by_category or {}).items()
            if k and k.strip() and any(s and s.strip() for s in v)
        }
        payload.certifications = [c.strip() for c in (payload.certifications or []) if c and c.strip()][:12]
        jd = await self.resolve_kit_job_description(kit)
        flat_after = " ".join(
            [payload.tailored_summary]
            + [s for sks in payload.skills_by_category.values() for s in sks]
            + list(payload.certifications)
            + [b.text.replace("**", "") for e in payload.experiences for b in e.bullets]
            + [b.text.replace("**", "") for p in payload.projects for b in p.bullets]
        )
        matched_skills: list[str] = []
        if jd.strip():
            scan = scan_resume_ats(flat_after, jd)
            payload.ats_score_after = scan.score
            payload.missing_skills = scan.missing_keywords[:12]
            matched_skills = scan.matched_keywords[:20]

        ai_updates = dict(kit.ai_json or {})
        merged_style = dict(ai_updates.get("style_options") or {})
        if style_options is not None:
            merged_style.update(style_options)
        ai_updates["payload"] = payload.model_dump()
        ai_updates["style_options"] = merged_style
        ai_updates["matched_skills"] = matched_skills
        kit.ai_json = ai_updates

        contact = ai_updates.get("contact", {})
        pdf_bytes = render_resume_pdf(contact, payload, template_name=kit.template_name, style_options=merged_style)
        docx_bytes = render_resume_docx(contact, payload, template_name=kit.template_name, style_options=merged_style)
        pdf_key = kit.resume_pdf_r2_key or f"users/{kit.user_id}/kits/{kit.id}/resume.pdf"
        docx_key = kit.resume_docx_r2_key or f"users/{kit.user_id}/kits/{kit.id}/resume.docx"
        await self.storage.put_bytes(pdf_key, pdf_bytes, content_type="application/pdf")
        await self.storage.put_bytes(
            docx_key,
            docx_bytes,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        kit.resume_pdf_r2_key = pdf_key
        kit.resume_docx_r2_key = docx_key
        await self.session.commit()
        await self.session.refresh(kit)
        return kit, matched_skills

    async def rewrite_kit_bullet(
        self,
        kit: ApplicationKit,
        *,
        section: Literal["experience", "project"],
        item_index: int,
        bullet_index: int,
        instruction: str = "",
        bullet_text: str | None = None,
    ) -> list[str]:
        payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])
        items = payload.experiences if section == "experience" else payload.projects
        if item_index < 0 or item_index >= len(items):
            raise ValueError("Invalid item index.")
        bullets = items[item_index].bullets
        draft_override = (bullet_text or "").strip()
        if 0 <= bullet_index < len(bullets):
            target = bullets[bullet_index]
            active_text = draft_override or target.text
            orig_text = target.original_text or active_text
        elif draft_override:
            active_text = draft_override
            orig_text = draft_override
        else:
            raise ValueError("Invalid bullet index. Type a bullet draft first before rewriting.")
        jd = await self.resolve_kit_job_description(kit)
        return await self.tailor.rewrite_single_bullet(
            bullet_text=active_text,
            original_text=orig_text,
            role=kit.ai_json.get("role", "Target Role"),
            company=kit.ai_json.get("company", "Company"),
            job_description=jd,
            instruction=instruction,
        )

    async def build_application_packet_zip(self, user: User, kit: ApplicationKit) -> tuple[bytes, str]:
        """Bundle Resume PDF, Resume DOCX, Cover Letter PDF & DOCX, and Screening Answers TXT into a ZIP."""
        if not (kit.cover_letter_text or "").strip():
            await self.attach_cover_letter(user=user, kit=kit, tone="professional")
            await self.session.refresh(kit)

        pdf_bytes, _, _ = await self.render_kit_artifact(kit, "pdf")
        docx_bytes, _, _ = await self.render_kit_artifact(kit, "docx")
        contact = (kit.ai_json or {}).get("contact") or await self._contact_dict(user)
        cl_pdf_bytes, _, _ = self.render_cover_letter_artifact(kit, "pdf", contact_override=contact)
        cl_docx_bytes, _, _ = self.render_cover_letter_artifact(kit, "docx", contact_override=contact)
        role = kit.ai_json.get("role", "Role")
        company = kit.ai_json.get("company", "Company")
        payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])

        ans_res = await self.session.execute(
            select(AnswerLibraryEntry).where(AnswerLibraryEntry.user_id == user.id).limit(20)
        )
        answers = list(ans_res.scalars().all())
        answer_lines = [
            f"APPLICATION PACKET - {role} at {company}",
            f"Candidate: {contact.get('full_name', '')} | {contact.get('email', '')} | {contact.get('phone', '')}",
            f"Location: {contact.get('location', '')}",
            f"LinkedIn: {contact.get('linkedin_url', '')} | GitHub: {contact.get('github_url', '')}",
            "",
            "--- WHY THIS ROLE (TAILORED PITCH) ---",
            payload.tailored_summary.replace("**", "")
            or f"Excited to contribute directly as a {role} at {company} with verified experience aligned to the role.",
            "",
            "--- SAVED SCREENING ANSWERS ---",
        ]
        if answers:
            for entry in answers:
                answer_lines.append(f"Q: {entry.question_text}")
                answer_lines.append(f"A: {entry.answer_text}")
                answer_lines.append("")
        else:
            answer_lines.append("(Add reusable answers in SmartResume → Answer Library to auto-include them here.)")

        safe_name = re.sub(r"[^A-Za-z0-9]+", "_", (contact.get("full_name") or "Candidate")).strip("_") or "Candidate"
        safe_company = re.sub(r"[^A-Za-z0-9]+", "_", company).strip("_")[:32] or "Company"

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"{safe_name}_{safe_company}_Resume.pdf", pdf_bytes)
            zf.writestr(f"{safe_name}_{safe_company}_Resume.docx", docx_bytes)
            zf.writestr(f"{safe_name}_{safe_company}_Cover_Letter.pdf", cl_pdf_bytes)
            zf.writestr(f"{safe_name}_{safe_company}_Cover_Letter.docx", cl_docx_bytes)
            zf.writestr("Screening_Answers.txt", "\n".join(answer_lines).encode("utf-8"))
        return buf.getvalue(), f"{safe_name}_{safe_company}_Application_Packet.zip"

    async def render_kit_artifact(
        self,
        kit: ApplicationKit,
        fmt: Literal["pdf", "docx", "txt", "html"],
        template_override: str | None = None,
    ) -> tuple[bytes, str, str]:
        contact = kit.ai_json.get("contact", {})
        style_options = kit.ai_json.get("style_options") or {}
        payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])
        tpl = template_override or kit.template_name
        if fmt == "pdf":
            if not template_override and kit.resume_pdf_r2_key:
                try:
                    return await self.storage.get_bytes(kit.resume_pdf_r2_key), "application/pdf", "resume.pdf"
                except FileNotFoundError:
                    pass
            return render_resume_pdf(contact, payload, tpl, style_options=style_options), "application/pdf", "resume.pdf"
        if fmt == "docx":
            if not template_override and kit.resume_docx_r2_key:
                try:
                    return (
                        await self.storage.get_bytes(kit.resume_docx_r2_key),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        "resume.docx",
                    )
                except FileNotFoundError:
                    pass
            return (
                render_resume_docx(contact, payload, template_name=tpl, style_options=style_options),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "resume.docx",
            )
        if fmt == "txt":
            return render_resume_txt(contact, payload), "text/plain; charset=utf-8", "resume.txt"
        html = render_resume_html(contact, payload, tpl, style_options=style_options)
        return html.encode("utf-8"), "text/html; charset=utf-8", "resume.html"

    async def resolve_kit_job_description(self, kit: ApplicationKit) -> str:
        saved = (kit.ai_json or {}).get("job_description") or ""
        if saved.strip():
            return saved
        if kit.match_id:
            res = await self.session.execute(
                select(GlobalJob.description)
                .join(UserJobMatch, UserJobMatch.global_job_id == GlobalJob.id)
                .where(UserJobMatch.id == kit.match_id)
            )
            desc = res.scalar_one_or_none()
            if desc and desc.strip():
                return desc
        role = (kit.ai_json or {}).get("role", "Role")
        company = (kit.ai_json or {}).get("company", "Company")
        return f"{role} at {company}"

    async def resolve_kit_job_location(self, kit: ApplicationKit) -> str:
        saved = (kit.ai_json or {}).get("job_location") or ""
        if saved.strip():
            return saved
        if kit.match_id:
            res = await self.session.execute(
                select(GlobalJob.location)
                .join(UserJobMatch, UserJobMatch.global_job_id == GlobalJob.id)
                .where(UserJobMatch.id == kit.match_id)
            )
            loc = res.scalar_one_or_none()
            if loc and loc.strip():
                return loc
        return ""

    async def attach_cover_letter(
        self,
        *,
        user: User,
        kit: ApplicationKit,
        job_description: str | None = None,
        tone: Literal["professional", "friendly", "confident"] = "professional",
    ) -> CoverLetterOutput:
        graph = await self.get_graph(user.id)
        contact = await self._contact_dict(user)
        effective_jd = (
            job_description.strip()
            if job_description and job_description.strip()
            else await self.resolve_kit_job_description(kit)
        )
        job_location = await self.resolve_kit_job_location(kit)
        tailored_payload = None
        if kit.ai_json and kit.ai_json.get("payload"):
            tailored_payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])
        out = await self.tailor.generate_cover_letter(
            graph=graph,
            candidate_name=contact["full_name"],
            role=kit.ai_json.get("role", "Role"),
            company=kit.ai_json.get("company", "Company"),
            job_description=effective_jd,
            tone=tone,
            tailored_resume=tailored_payload,
            job_location=job_location,
        )
        kit.cover_letter_text = out.body
        # Persist resolved JD & location onto older kits too so they stay attached
        ai_updates = dict(kit.ai_json or {})
        if effective_jd and not ai_updates.get("job_description"):
            ai_updates["job_description"] = effective_jd[:12000]
        if job_location and not ai_updates.get("job_location"):
            ai_updates["job_location"] = job_location
        kit.ai_json = ai_updates
        await self.session.commit()
        return out

    async def delete_kit(self, kit: ApplicationKit) -> None:
        keys = [k for k in (kit.resume_pdf_r2_key, kit.resume_docx_r2_key, kit.cover_letter_pdf_r2_key) if k]
        await self.session.execute(delete(HostedResume).where(HostedResume.kit_id == kit.id))
        await self.session.delete(kit)
        await self.session.commit()
        for key in keys:
            try:
                await self.storage.delete(key)
            except Exception:
                pass

    async def delete_all_kits(self, user_id: uuid.UUID) -> int:
        res = await self.session.execute(
            select(ApplicationKit).where(ApplicationKit.user_id == user_id)
        )
        kits = list(res.scalars().all())
        if not kits:
            return 0
        kit_ids = [k.id for k in kits]
        keys = [
            key
            for kit in kits
            for key in (kit.resume_pdf_r2_key, kit.resume_docx_r2_key, kit.cover_letter_pdf_r2_key)
            if key
        ]
        await self.session.execute(delete(HostedResume).where(HostedResume.kit_id.in_(kit_ids)))
        await self.session.execute(delete(ApplicationKit).where(ApplicationKit.user_id == user_id))
        await self.session.commit()
        for key in keys:
            try:
                await self.storage.delete(key)
            except Exception:
                pass
        return len(kits)

    async def save_cover_letter_text(self, kit: ApplicationKit, body: str) -> str:
        kit.cover_letter_text = body.strip()
        await self.session.commit()
        return kit.cover_letter_text

    def render_cover_letter_artifact(
        self,
        kit: ApplicationKit,
        fmt: Literal["pdf", "docx", "txt", "html"],
        contact_override: dict[str, str] | None = None,
    ) -> tuple[bytes, str, str]:
        body = (kit.cover_letter_text or "").strip()
        if not body:
            raise ValueError("No cover letter generated for this kit yet.")
        ai_json = kit.ai_json or {}
        role = ai_json.get("role", "")
        company = ai_json.get("company", "")
        contact = contact_override or ai_json.get("contact") or None
        tpl = kit.template_name or "latex_swe"
        style_options = ai_json.get("style_options") or None
        if fmt == "pdf":
            return (
                render_cover_letter_pdf(body, contact=contact, template_name=tpl, style_options=style_options),
                "application/pdf",
                "cover_letter.pdf",
            )
        if fmt == "docx":
            return (
                render_cover_letter_docx(body, contact=contact, template_name=tpl, style_options=style_options),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "cover_letter.docx",
            )
        if fmt == "txt":
            return body.encode("utf-8"), "text/plain; charset=utf-8", "cover_letter.txt"
        return (
            render_cover_letter_html(
                body,
                role=role,
                company=company,
                contact=contact,
                template_name=tpl,
                style_options=style_options,
            ).encode("utf-8"),
            "text/html; charset=utf-8",
            "cover_letter.html",
        )

    async def toggle_hosted_resume(
        self,
        *,
        user_id: uuid.UUID,
        kit_id: uuid.UUID,
        is_public: bool = True,
        custom_slug: str | None = None,
        allow_download: bool | None = None,
    ) -> HostedResume:
        res = await self.session.execute(
            select(HostedResume).where(HostedResume.kit_id == kit_id, HostedResume.user_id == user_id)
        )
        hosted = res.scalar_one_or_none()
        cleaned_slug: str | None = None
        if custom_slug is not None and custom_slug.strip():
            cleaned_slug = re.sub(r"[^a-z0-9-]+", "-", custom_slug.strip().lower()).strip("-")[:60]
            if len(cleaned_slug) < 3:
                raise ValueError("Custom slug must be at least 3 alphanumeric characters.")
            dup = await self.session.execute(
                select(HostedResume).where(HostedResume.slug == cleaned_slug)
            )
            existing_slug = dup.scalar_one_or_none()
            if existing_slug is not None and (hosted is None or existing_slug.id != hosted.id):
                raise ValueError("That custom URL slug is already taken.")

        if hosted is None:
            hosted = HostedResume(
                slug=cleaned_slug or f"sr-{secrets.token_urlsafe(6).lower().replace('_', '-')}",
                user_id=user_id,
                kit_id=kit_id,
                is_public=is_public,
                allow_download=True if allow_download is None else allow_download,
            )
            self.session.add(hosted)
        else:
            hosted.is_public = is_public
            if cleaned_slug:
                hosted.slug = cleaned_slug
            if allow_download is not None:
                hosted.allow_download = allow_download
        await self.session.commit()
        await self.session.refresh(hosted)
        return hosted

    async def get_hosted_for_kit(self, user_id: uuid.UUID, kit_id: uuid.UUID) -> HostedResume | None:
        res = await self.session.execute(
            select(HostedResume).where(HostedResume.kit_id == kit_id, HostedResume.user_id == user_id)
        )
        return res.scalar_one_or_none()

    @staticmethod
    def _classify_referrer(referrer: str) -> str:
        raw = (referrer or "").strip()
        if not raw:
            return "Direct"
        host = re.sub(r"^https?://", "", raw).split("/")[0].lower()[:80]
        host = re.sub(r"^www\.", "", host)
        if not host or "smartresume.dev" in host:
            return "Direct"
        if "linkedin" in host or "lnkd.in" in host:
            return "LinkedIn"
        if "indeed" in host:
            return "Indeed"
        if "mail.google" in host or "gmail" in host:
            return "Gmail"
        if "outlook" in host or "live.com" in host:
            return "Outlook"
        if "greenhouse" in host:
            return "Greenhouse"
        if "lever.co" in host:
            return "Lever"
        if "workday" in host:
            return "Workday"
        if "github" in host:
            return "GitHub"
        return host

    @staticmethod
    def _is_bot_user_agent(user_agent: str) -> bool:
        ua = (user_agent or "").lower()
        if not ua:
            return False
        bot_tokens = (
            "slackbot",
            "linkedinbot",
            "twitterbot",
            "facebookexternalhit",
            "discordbot",
            "whatsapp",
            "telegrambot",
            "googlebot",
            "bingbot",
            "applebot",
            "duckduckbot",
            "yandex",
            "baiduspider",
            "semrush",
            "ahrefs",
            "bytespider",
            "gptbot",
            "claudebot",
            "oai-searchbot",
            "embedly",
            "quora link preview",
            "pinterest",
            "headlesschrome",
            "crawler",
            "spider",
            "bot/",
        )
        return any(tok in ua for tok in bot_tokens)

    @staticmethod
    def _classify_device(user_agent: str) -> str:
        ua = (user_agent or "").lower()
        if any(tok in ua for tok in ("iphone", "android", "mobile", "ipad", "tablet")):
            return "Mobile"
        return "Desktop"

    async def record_hosted_view(self, hosted: HostedResume, referrer: str = "", user_agent: str = "") -> None:
        if self._is_bot_user_agent(user_agent):
            return
        now = datetime.now(UTC)
        hosted.view_count += 1
        hosted.last_viewed_at = now
        analytics = dict(hosted.analytics_json or {})
        day_key = now.strftime("%Y-%m-%d")
        daily = dict(analytics.get("daily_views") or {})
        daily[day_key] = int(daily.get(day_key, 0)) + 1
        analytics["daily_views"] = dict(sorted(daily.items())[-14:])

        source = self._classify_referrer(referrer)
        refs = dict(analytics.get("referrers") or {})
        refs[source] = int(refs.get(source, 0)) + 1
        analytics["referrers"] = refs

        device = self._classify_device(user_agent)
        devices = dict(analytics.get("devices") or {})
        devices[device] = int(devices.get(device, 0)) + 1
        analytics["devices"] = devices

        recent = list(analytics.get("recent_events") or [])
        recent.insert(0, {"ts": now.isoformat(), "type": "view", "source": source, "device": device})
        analytics["recent_events"] = recent[:15]

        hosted.analytics_json = analytics
        await self.session.commit()

    async def record_hosted_download(self, hosted: HostedResume, referrer: str = "", user_agent: str = "") -> None:
        if self._is_bot_user_agent(user_agent):
            return
        now = datetime.now(UTC)
        analytics = dict(hosted.analytics_json or {})
        analytics["download_count"] = int(analytics.get("download_count", 0)) + 1
        source = self._classify_referrer(referrer)
        device = self._classify_device(user_agent)
        recent = list(analytics.get("recent_events") or [])
        recent.insert(0, {"ts": now.isoformat(), "type": "pdf_download", "source": source, "device": device})
        analytics["recent_events"] = recent[:15]
        hosted.analytics_json = analytics
        await self.session.commit()
