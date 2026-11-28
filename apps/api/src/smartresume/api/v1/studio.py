"""Studio API routes: ExperienceGraph, CV/GitHub ingestion, Tailoring Kits, Exports & Hosted Links."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.api.deps import get_current_user, get_model_router, get_storage
from smartresume.db.models import (
    ApplicationKit,
    ExperienceGraph,
    GlobalJob,
    HostedResume,
    User,
    UserJobMatch,
)
from smartresume.db.session import get_db_session
from smartresume.documents.renderer import render_resume_html
from smartresume.domain.experience import ExperienceGraphData, TailoredResumePayload
from smartresume.integrations.storage import StorageBackend
from smartresume.services.studio_service import StudioService

router = APIRouter(tags=["studio"])


class GithubEnrichRequest(BaseModel):
    github_username: str = Field(..., min_length=1, max_length=120)


class TailorKitRequest(BaseModel):
    role: str = Field(..., min_length=2, max_length=200)
    company: str = Field(..., min_length=1, max_length=180)
    job_description: str = Field(..., min_length=20)
    template_name: Literal["latex_swe", "harvard", "modern", "classic"] = "latex_swe"
    match_id: uuid.UUID | None = None


class CoverLetterRequest(BaseModel):
    job_description: str | None = Field(default=None)
    tone: Literal["professional", "friendly", "confident"] = "professional"


class UpdateCoverLetterRequest(BaseModel):
    body: str = Field(..., min_length=10, max_length=20000)


class HostToggleRequest(BaseModel):
    is_public: bool = True


class UpdateTemplateRequest(BaseModel):
    template_name: Literal["latex_swe", "harvard", "modern", "classic"]


def _serialize_kit(kit: ApplicationKit, fallback_jd: str = "") -> dict:
    return {
        "id": str(kit.id),
        "match_id": str(kit.match_id) if kit.match_id else None,
        "template_name": kit.template_name,
        "role": kit.ai_json.get("role", ""),
        "company": kit.ai_json.get("company", ""),
        "job_description": kit.ai_json.get("job_description") or fallback_jd,
        "model_used": kit.ai_json.get("model_used", "deterministic-offline"),
        "ai_powered": bool(kit.ai_json.get("ai_powered", False)),
        "payload": kit.ai_json.get("payload", {}),
        "diff": kit.diff_json.get("items", []),
        "cover_letter_text": kit.cover_letter_text,
        "created_at": kit.created_at.isoformat(),
    }


@router.get("/experience-graph", response_model=ExperienceGraphData)
async def get_experience_graph(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> ExperienceGraphData:
    return await StudioService(session, storage, router_ai).get_graph(current_user.id)


@router.get("/experience-graph/meta")
async def get_experience_graph_meta(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    res = await session.execute(
        select(ExperienceGraph).where(ExperienceGraph.user_id == current_user.id)
    )
    row = res.scalar_one_or_none()
    if row is None:
        return {
            "has_cv": False,
            "cv_filename": None,
            "has_embedding": False,
            "updated_at": None,
            "graph": ExperienceGraphData().model_dump(),
        }
    graph = ExperienceGraphData.model_validate(row.graph_json or {})
    raw_key = row.raw_cv_r2_key or ""
    # Strip the "{uuid}_" prefix from "users/.../uploads/{uuid}_{filename}"
    base = raw_key.rsplit("/", 1)[-1] if raw_key else ""
    cv_filename = base.split("_", 1)[1] if "_" in base else (base or None)
    return {
        "has_cv": bool(cv_filename or graph.skills or graph.projects or graph.work_experiences),
        "cv_filename": cv_filename,
        "has_embedding": row.summary_embedding is not None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        "graph": graph.model_dump(),
    }


@router.put("/experience-graph", response_model=ExperienceGraphData)
async def update_experience_graph(
    payload: ExperienceGraphData,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> ExperienceGraphData:
    return await StudioService(session, storage, router_ai).save_graph(current_user.id, payload)


@router.post("/experience-graph/upload-cv", response_model=ExperienceGraphData)
async def upload_cv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> ExperienceGraphData:
    data = await file.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    return await StudioService(session, storage, router_ai).ingest_cv(
        current_user.id, file.filename or "resume.txt", data
    )


@router.post("/experience-graph/enrich-github", response_model=ExperienceGraphData)
async def enrich_github(
    payload: GithubEnrichRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> ExperienceGraphData:
    return await StudioService(session, storage, router_ai).enrich_github(
        current_user.id, payload.github_username
    )


@router.post("/kits/tailor", status_code=status.HTTP_201_CREATED)
async def tailor_kit(
    payload: TailorKitRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    kit = await StudioService(session, storage, router_ai).create_tailored_kit(
        user=current_user,
        role=payload.role,
        company=payload.company,
        job_description=payload.job_description,
        template_name=payload.template_name,
        match_id=payload.match_id,
    )
    return _serialize_kit(kit)


@router.get("/kits")
async def list_kits(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    res = await session.execute(
        select(ApplicationKit)
        .where(ApplicationKit.user_id == current_user.id)
        .order_by(desc(ApplicationKit.created_at))
        .limit(50)
    )
    kits = list(res.scalars().all())
    missing_match_ids = [
        k.match_id for k in kits if k.match_id and not (k.ai_json or {}).get("job_description")
    ]
    jd_by_match: dict[uuid.UUID, str] = {}
    if missing_match_ids:
        jd_res = await session.execute(
            select(UserJobMatch.id, GlobalJob.description)
            .join(GlobalJob, UserJobMatch.global_job_id == GlobalJob.id)
            .where(UserJobMatch.id.in_(missing_match_ids))
        )
        jd_by_match = {mid: (desc or "") for mid, desc in jd_res.all()}
    return [_serialize_kit(k, jd_by_match.get(k.match_id, "") if k.match_id else "") for k in kits]


@router.get("/kits/{kit_id}")
async def get_kit(
    kit_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    kit = res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    return _serialize_kit(kit)


@router.delete("/kits/{kit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_kit(
    kit_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> None:
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    kit = res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    await StudioService(session, storage, router_ai).delete_kit(kit)


@router.patch("/kits/{kit_id}/template")
async def update_kit_template(
    kit_id: uuid.UUID,
    payload: UpdateTemplateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    kit = res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    updated = await StudioService(session, storage, router_ai).update_kit_template(
        kit, payload.template_name
    )
    return _serialize_kit(updated)


@router.get("/kits/{kit_id}/download")
async def download_kit(
    kit_id: uuid.UUID,
    fmt: Literal["pdf", "docx", "txt", "html"] = Query(default="pdf", alias="format"),
    template: Literal["latex_swe", "harvard", "modern", "classic"] | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> Response:
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    kit = res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")

    content, media_type, filename = await StudioService(session, storage, router_ai).render_kit_artifact(
        kit, fmt, template_override=template
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.post("/kits/{kit_id}/cover-letter")
async def generate_kit_cover_letter(
    kit_id: uuid.UUID,
    payload: CoverLetterRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    kit = res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    out = await StudioService(session, storage, router_ai).attach_cover_letter(
        user=current_user, kit=kit, job_description=payload.job_description, tone=payload.tone
    )
    return out.model_dump()


@router.patch("/kits/{kit_id}/cover-letter")
async def update_kit_cover_letter(
    kit_id: uuid.UUID,
    payload: UpdateCoverLetterRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    kit = res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    saved = await StudioService(session, storage, router_ai).save_cover_letter_text(kit, payload.body)
    return {"body": saved}


@router.get("/kits/{kit_id}/cover-letter/download")
async def download_kit_cover_letter(
    kit_id: uuid.UUID,
    fmt: Literal["pdf", "docx", "txt", "html"] = Query(default="pdf", alias="format"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> Response:
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    kit = res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    try:
        content, media_type, filename = StudioService(session, storage, router_ai).render_cover_letter_artifact(
            kit, fmt
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.post("/kits/{kit_id}/host")
async def host_kit(
    kit_id: uuid.UUID,
    payload: HostToggleRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    if res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    hosted = await StudioService(session, storage, router_ai).toggle_hosted_resume(
        user_id=current_user.id, kit_id=kit_id, is_public=payload.is_public
    )
    return {
        "slug": hosted.slug,
        "is_public": hosted.is_public,
        "view_count": hosted.view_count,
        "public_path": f"/r/{hosted.slug}",
    }


@router.get("/r/{slug}")
async def view_hosted_resume(
    slug: str,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    res = await session.execute(
        select(HostedResume).where(HostedResume.slug == slug, HostedResume.is_public.is_(True))
    )
    hosted = res.scalar_one_or_none()
    if hosted is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hosted resume not found.")
    kit_res = await session.execute(
        select(ApplicationKit).where(ApplicationKit.id == hosted.kit_id)
    )
    kit = kit_res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume kit missing.")

    hosted.view_count += 1
    await session.commit()

    payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])
    html = render_resume_html(kit.ai_json.get("contact", {}), payload, kit.template_name)
    return {
        "slug": hosted.slug,
        "view_count": hosted.view_count,
        "role": kit.ai_json.get("role", ""),
        "company": kit.ai_json.get("company", ""),
        "template_name": kit.template_name,
        "html": html,
    }
