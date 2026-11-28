"""Studio service: ExperienceGraph, CV/GitHub ingestion, Tailoring Kits, Hosted Resumes."""

from __future__ import annotations

import re
import secrets
import uuid
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.ai.tailor import TailorEngine
from smartresume.db.models import (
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
    extract_text_from_cv_bytes,
    fetch_github_projects,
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

    for proj in secondary:
        key = _proj_key(proj.name)
        if not key:
            continue
        match_idx = _find_match(key)
        if match_idx is not None:
            target = merged[match_idx]
            # Merge GitHub verified tech & URL into the richer CV project without duplicating
            target.github_verified_tech = list(
                dict.fromkeys([*target.github_verified_tech, *proj.github_verified_tech])
            )
            target.tech_stack = list(dict.fromkeys([*target.tech_stack, *proj.tech_stack]))[:8]
            if not target.url and proj.url:
                target.url = proj.url
            if not target.bullets and proj.bullets:
                target.bullets = proj.bullets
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
        await self.session.commit()
        return graph

    async def ingest_cv(self, user_id: uuid.UUID, filename: str, data: bytes) -> ExperienceGraphData:
        r2_key = f"users/{user_id}/uploads/{uuid.uuid4().hex}_{filename}"
        await self.storage.put_bytes(r2_key, data)
        text = extract_text_from_cv_bytes(filename, data)
        parsed, model_used = await self.tailor.parse_cv_to_graph(text)

        existing = await self.get_graph(user_id)
        # Drop any stale synthetic offline-parser placeholder experience
        clean_existing_exp = [
            e for e in existing.work_experiences if e.company != "Parsed from CV"
        ]
        # When LLM parsed the CV cleanly, trust its structure completely;
        # when offline fallback ran, preserve richer existing projects/work_experiences.
        if model_used != "deterministic-offline":
            work_exps = parsed.work_experiences
            gh_existing = [p for p in existing.projects if p.github_verified_tech or p.source == "github"]
            merged_projects = _merge_projects(parsed.projects, gh_existing)
        else:
            work_exps = clean_existing_exp or [
                e for e in parsed.work_experiences if e.company != "Parsed from CV"
            ]
            merged_projects = _merge_projects(existing.projects, parsed.projects)

        merged_skills = {s.name.lower(): s for s in existing.skills}
        for sk in parsed.skills:
            merged_skills[sk.name.lower()] = sk

        merged = ExperienceGraphData(
            contact=parsed.contact,
            summary=parsed.summary or existing.summary,
            skills=list(merged_skills.values()),
            work_experiences=work_exps,
            projects=merged_projects,
            educations=parsed.educations or existing.educations,
            certifications=parsed.certifications or existing.certifications,
        )

        # Auto-populate blank UserProfile contact fields from parsed CV
        prof_res = await self.session.execute(
            select(UserProfile).where(UserProfile.user_id == user_id)
        )
        prof = prof_res.scalar_one_or_none()
        if prof is not None and parsed.contact:
            c = parsed.contact
            if c.full_name and not prof.full_name:
                prof.full_name = c.full_name
            if c.phone and not prof.phone:
                prof.phone = c.phone
            if c.location and not prof.location:
                prof.location = c.location
            if c.github_url and not prof.github_url:
                prof.github_url = c.github_url
            if c.linkedin_url and not prof.linkedin_url:
                prof.linkedin_url = c.linkedin_url
            if c.portfolio_url and not prof.portfolio_url:
                prof.portfolio_url = c.portfolio_url

        embedding = await self._compute_graph_embedding(merged)
        res = await self.session.execute(
            select(ExperienceGraph).where(ExperienceGraph.user_id == user_id)
        )
        row = res.scalar_one_or_none()
        if row is None:
            row = ExperienceGraph(
                user_id=user_id,
                graph_json=merged.model_dump(),
                raw_cv_r2_key=r2_key,
                summary_embedding=embedding,
            )
            self.session.add(row)
        else:
            row.graph_json = merged.model_dump()
            row.raw_cv_r2_key = r2_key
            if embedding is not None:
                row.summary_embedding = embedding
        await self.session.commit()
        return merged

    async def enrich_github(self, user_id: uuid.UUID, github_username_or_url: str) -> ExperienceGraphData:
        gh_projects = await fetch_github_projects(github_username_or_url)
        existing = await self.get_graph(user_id)

        merged_projects = _merge_projects(existing.projects, gh_projects)

        by_skill = {s.name.lower(): s for s in existing.skills}
        for proj in gh_projects:
            for tech in proj.github_verified_tech:
                by_skill.setdefault(tech.lower(), VerifiedSkill(name=tech, category="GitHub Verified", source="github"))

        updated = existing.model_copy(
            update={"projects": merged_projects, "skills": list(by_skill.values())}
        )
        res = await self.session.execute(
            select(ExperienceGraph).where(ExperienceGraph.user_id == user_id)
        )
        row = res.scalar_one_or_none()
        if row is None:
            row = ExperienceGraph(
                user_id=user_id,
                graph_json=updated.model_dump(),
                github_snapshot_json={"projects": [p.model_dump() for p in gh_projects]},
            )
            self.session.add(row)
        else:
            row.graph_json = updated.model_dump()
            row.github_snapshot_json = {"projects": [p.model_dump() for p in gh_projects]}
        await self.session.commit()
        return updated

    async def _contact_dict(self, user: User) -> dict[str, str]:
        res = await self.session.execute(select(UserProfile).where(UserProfile.user_id == user.id))
        prof = res.scalar_one_or_none()
        return {
            "full_name": (prof.full_name if prof and prof.full_name else user.full_name) or "Candidate",
            "email": user.email,
            "phone": prof.phone if prof else "",
            "location": prof.location if prof else "",
            "github_url": prof.github_url if prof else "",
            "linkedin_url": prof.linkedin_url if prof else "",
            "portfolio_url": prof.portfolio_url if prof else "",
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
    ) -> ApplicationKit:
        graph = await self.get_graph(user.id)
        payload, diffs, model_used = await self.tailor.tailor_resume(
            graph=graph,
            role=role,
            company=company,
            job_description=job_description,
        )
        contact = await self._contact_dict(user)
        pdf_bytes = render_resume_pdf(contact, payload, template_name=template_name)
        docx_bytes = render_resume_docx(contact, payload)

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

    async def update_kit_template(
        self,
        kit: ApplicationKit,
        template_name: Literal["latex_swe", "harvard", "modern", "classic"],
    ) -> ApplicationKit:
        kit.template_name = template_name
        contact = kit.ai_json.get("contact", {})
        payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])
        pdf_bytes = render_resume_pdf(contact, payload, template_name=template_name)
        pdf_key = kit.resume_pdf_r2_key or f"users/{kit.user_id}/kits/{kit.id}/resume.pdf"
        await self.storage.put_bytes(pdf_key, pdf_bytes, content_type="application/pdf")
        kit.resume_pdf_r2_key = pdf_key
        await self.session.commit()
        await self.session.refresh(kit)
        return kit

    async def render_kit_artifact(
        self,
        kit: ApplicationKit,
        fmt: Literal["pdf", "docx", "txt", "html"],
        template_override: str | None = None,
    ) -> tuple[bytes, str, str]:
        contact = kit.ai_json.get("contact", {})
        payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])
        tpl = template_override or kit.template_name
        if fmt == "pdf":
            if not template_override and kit.resume_pdf_r2_key:
                try:
                    return await self.storage.get_bytes(kit.resume_pdf_r2_key), "application/pdf", "resume.pdf"
                except FileNotFoundError:
                    pass
            return render_resume_pdf(contact, payload, tpl), "application/pdf", "resume.pdf"
        if fmt == "docx":
            if kit.resume_docx_r2_key:
                try:
                    return (
                        await self.storage.get_bytes(kit.resume_docx_r2_key),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        "resume.docx",
                    )
                except FileNotFoundError:
                    pass
            return (
                render_resume_docx(contact, payload),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "resume.docx",
            )
        if fmt == "txt":
            return render_resume_txt(contact, payload), "text/plain; charset=utf-8", "resume.txt"
        html = render_resume_html(contact, payload, tpl)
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

    async def save_cover_letter_text(self, kit: ApplicationKit, body: str) -> str:
        kit.cover_letter_text = body.strip()
        await self.session.commit()
        return kit.cover_letter_text

    def render_cover_letter_artifact(
        self,
        kit: ApplicationKit,
        fmt: Literal["pdf", "docx", "txt", "html"],
    ) -> tuple[bytes, str, str]:
        body = (kit.cover_letter_text or "").strip()
        if not body:
            raise ValueError("No cover letter generated for this kit yet.")
        role = (kit.ai_json or {}).get("role", "")
        company = (kit.ai_json or {}).get("company", "")
        if fmt == "pdf":
            return render_cover_letter_pdf(body), "application/pdf", "cover_letter.pdf"
        if fmt == "docx":
            return (
                render_cover_letter_docx(body),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "cover_letter.docx",
            )
        if fmt == "txt":
            return body.encode("utf-8"), "text/plain; charset=utf-8", "cover_letter.txt"
        return render_cover_letter_html(body, role=role, company=company).encode("utf-8"), "text/html; charset=utf-8", "cover_letter.html"

    async def toggle_hosted_resume(
        self,
        *,
        user_id: uuid.UUID,
        kit_id: uuid.UUID,
        is_public: bool = True,
    ) -> HostedResume:
        res = await self.session.execute(
            select(HostedResume).where(HostedResume.kit_id == kit_id, HostedResume.user_id == user_id)
        )
        hosted = res.scalar_one_or_none()
        if hosted is None:
            hosted = HostedResume(
                slug=f"sr-{secrets.token_urlsafe(6).lower().replace('_', '-')}",
                user_id=user_id,
                kit_id=kit_id,
                is_public=is_public,
            )
            self.session.add(hosted)
        else:
            hosted.is_public = is_public
        await self.session.commit()
        await self.session.refresh(hosted)
        return hosted
