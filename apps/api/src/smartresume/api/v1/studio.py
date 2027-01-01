"""Studio API routes: ExperienceGraph, CV/GitHub ingestion, Tailoring Kits, Exports & Hosted Links."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.api.deps import (
    get_app_settings,
    get_current_user,
    get_model_router,
    get_storage,
    read_upload_bounded,
)
from smartresume.api.rate_limit import rate_limit
from smartresume.config import Settings
from smartresume.db.models import (
    ApplicationKit,
    ExperienceGraph,
    GlobalJob,
    HostedResume,
    User,
    UserJobMatch,
)
from smartresume.db.session import get_db_session
from smartresume.documents.renderer import render_resume_html, render_resume_pdf
from smartresume.domain.experience import ExperienceGraphData, TailoredResumePayload
from smartresume.integrations.job_scraper import UnsafeURLError, fetch_and_extract_job_url
from smartresume.integrations.storage import StorageBackend
from smartresume.services.billing_service import (
    BillingService,
    ProFeatureRequiredError,
    QuotaExceededError,
)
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
    tailor_mode: Literal["grounded", "stretch"] = "grounded"


class CoverLetterRequest(BaseModel):
    job_description: str | None = Field(default=None)
    tone: Literal["professional", "friendly", "confident"] = "professional"


class UpdateCoverLetterRequest(BaseModel):
    body: str = Field(..., min_length=10, max_length=20000)


class HostToggleRequest(BaseModel):
    is_public: bool = True
    slug: str | None = Field(default=None, max_length=60)
    allow_download: bool | None = None


class UpdateTemplateRequest(BaseModel):
    template_name: Literal["latex_swe", "harvard", "modern", "classic"]


class RetailorKitRequest(BaseModel):
    tailor_mode: Literal["grounded", "stretch"] = "stretch"


class UpdatePayloadRequest(BaseModel):
    payload: TailoredResumePayload
    style_options: dict[str, object] | None = None


class RewriteBulletRequest(BaseModel):
    section: Literal["experience", "project"]
    item_index: int = Field(..., ge=0)
    bullet_index: int = Field(..., ge=0)
    instruction: str = Field(default="", max_length=300)
    bullet_text: str | None = Field(default=None, max_length=1200)


class ExtractJobUrlRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=2000)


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
        "style_options": kit.ai_json.get("style_options", {}),
        "matched_skills": kit.ai_json.get("matched_skills", []),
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


@router.delete("/experience-graph")
async def reset_experience_graph(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    graph = await StudioService(session, storage, router_ai).reset_graph(current_user.id)
    return {"reset": True, "graph": graph.model_dump()}


@router.post(
    "/experience-graph/upload-cv",
    response_model=ExperienceGraphData,
    dependencies=[Depends(rate_limit("studio_upload", limit=15, window_seconds=60))],
)
async def upload_cv(
    file: UploadFile = File(...),
    keep_github: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> ExperienceGraphData:
    data = await read_upload_bounded(file)
    try:
        return await StudioService(session, storage, router_ai).ingest_cv(
            current_user.id, file.filename or "resume.txt", data, keep_github=keep_github
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/experience-graph/enrich-github",
    response_model=ExperienceGraphData,
    dependencies=[Depends(rate_limit("studio_github_enrich", limit=10, window_seconds=60))],
)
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


@router.post(
    "/kits/tailor",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("studio_tailor", limit=30, window_seconds=60))],
)
async def tailor_kit(
    payload: TailorKitRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    try:
        await BillingService(session).enforce_quota(current_user.id, "tailor")
    except QuotaExceededError as exc:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=exc.to_http_detail()) from exc
    kit = await StudioService(session, storage, router_ai).create_tailored_kit(
        user=current_user,
        role=payload.role,
        company=payload.company,
        job_description=payload.job_description,
        template_name=payload.template_name,
        match_id=payload.match_id,
        tailor_mode=payload.tailor_mode,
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


@router.delete("/kits")
async def delete_all_kits(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    deleted = await StudioService(session, storage, router_ai).delete_all_kits(current_user.id)
    return {"deleted": deleted}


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


@router.post(
    "/kits/{kit_id}/retailor",
    dependencies=[Depends(rate_limit("studio_llm", limit=30, window_seconds=60))],
)
async def retailor_kit(
    kit_id: uuid.UUID,
    payload: RetailorKitRequest,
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
    updated = await StudioService(session, storage, router_ai).retailor_kit(
        user=current_user,
        kit=kit,
        tailor_mode=payload.tailor_mode,
    )
    return _serialize_kit(updated)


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


@router.post(
    "/kits/{kit_id}/cover-letter",
    dependencies=[Depends(rate_limit("studio_llm", limit=30, window_seconds=60))],
)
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
    if not kit.cover_letter_text:
        try:
            await BillingService(session).enforce_quota(current_user.id, "cover_letter")
        except QuotaExceededError as exc:
            raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=exc.to_http_detail()) from exc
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
    svc = StudioService(session, storage, router_ai)
    contact = (kit.ai_json or {}).get("contact") or await svc._contact_dict(current_user)
    try:
        content, media_type, filename = svc.render_cover_letter_artifact(
            kit, fmt, contact_override=contact
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.post(
    "/jobs/extract-url",
    dependencies=[Depends(rate_limit("extract_url", limit=30, window_seconds=60))],
)
async def extract_job_from_url(
    payload: ExtractJobUrlRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    try:
        await BillingService(session).enforce_pro_feature(
            current_user.id, "job_url_extractor", "Direct Job URL Extractor", cfg=cfg
        )
    except ProFeatureRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=exc.to_http_detail()) from exc
    try:
        extracted = await fetch_and_extract_job_url(payload.url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unable to extract job details from URL: {exc}",
        ) from exc
    return extracted.model_dump()


@router.patch("/kits/{kit_id}/payload")
async def update_kit_payload(
    kit_id: uuid.UUID,
    body: UpdatePayloadRequest,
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
    updated, _matched = await StudioService(session, storage, router_ai).update_kit_payload(
        kit, payload=body.payload, style_options=body.style_options
    )
    return _serialize_kit(updated)


@router.post(
    "/kits/{kit_id}/rewrite-bullet",
    dependencies=[Depends(rate_limit("studio_llm", limit=30, window_seconds=60))],
)
async def rewrite_kit_bullet(
    kit_id: uuid.UUID,
    body: RewriteBulletRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    try:
        await BillingService(session).enforce_pro_feature(
            current_user.id, "ai_bullet_rewrite", "AI Bullet Rewriter", cfg=cfg
        )
    except ProFeatureRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=exc.to_http_detail()) from exc
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    kit = res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    try:
        variants = await StudioService(session, storage, router_ai).rewrite_kit_bullet(
            kit,
            section=body.section,
            item_index=body.item_index,
            bullet_index=body.bullet_index,
            instruction=body.instruction,
            bullet_text=body.bullet_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"variants": variants}


@router.get("/kits/{kit_id}/packet.zip")
async def download_application_packet(
    kit_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> Response:
    try:
        await BillingService(session).enforce_pro_feature(
            current_user.id, "application_packet_zip", "5-File Application Packet (.zip)", cfg=cfg
        )
    except ProFeatureRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=exc.to_http_detail()) from exc
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    kit = res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    zip_bytes, filename = await StudioService(session, storage, router_ai).build_application_packet_zip(
        current_user, kit
    )
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _serialize_hosted(hosted: HostedResume) -> dict:
    analytics = hosted.analytics_json or {}
    return {
        "slug": hosted.slug,
        "is_public": hosted.is_public,
        "allow_download": hosted.allow_download,
        "view_count": hosted.view_count,
        "download_count": int(analytics.get("download_count", 0)),
        "last_viewed_at": hosted.last_viewed_at.isoformat() if hosted.last_viewed_at else None,
        "analytics": analytics,
        "public_path": f"/r/{hosted.slug}",
    }


@router.get("/kits/{kit_id}/hosted")
async def get_kit_hosted(
    kit_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    hosted = await StudioService(session, storage, router_ai).get_hosted_for_kit(current_user.id, kit_id)
    if hosted is None:
        return {"hosted": None}
    return {"hosted": _serialize_hosted(hosted)}


@router.post("/kits/{kit_id}/host")
@router.patch("/kits/{kit_id}/hosted")
async def host_kit(
    kit_id: uuid.UUID,
    payload: HostToggleRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    if payload.is_public:
        try:
            await BillingService(session).enforce_pro_feature(
                current_user.id,
                "hosted_resume",
                "Hosted Resume Links (/r/{slug}) & Recruiter Analytics",
                cfg=cfg,
            )
        except ProFeatureRequiredError as exc:
            raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=exc.to_http_detail()) from exc
    res = await session.execute(
        select(ApplicationKit).where(
            ApplicationKit.id == kit_id, ApplicationKit.user_id == current_user.id
        )
    )
    if res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application kit not found.")
    try:
        hosted = await StudioService(session, storage, router_ai).toggle_hosted_resume(
            user_id=current_user.id,
            kit_id=kit_id,
            is_public=payload.is_public,
            custom_slug=payload.slug,
            allow_download=payload.allow_download,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return _serialize_hosted(hosted)


@router.get("/r/{slug}/meta")
async def view_hosted_resume_meta(
    slug: str,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """Read-only metadata for OpenGraph link previews without incrementing recruiter view_count."""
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
    contact = kit.ai_json.get("contact") or {}
    return {
        "slug": hosted.slug,
        "candidate_name": str(contact.get("full_name") or "").strip(),
        "role": str(kit.ai_json.get("role") or "").strip(),
        "company": str(kit.ai_json.get("company") or "").strip(),
    }


@router.get("/r/{slug}")
async def view_hosted_resume(
    slug: str,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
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

    await StudioService(session, storage, router_ai).record_hosted_view(
        hosted,
        referrer=request.headers.get("referer", ""),
        user_agent=request.headers.get("user-agent", ""),
    )

    contact = kit.ai_json.get("contact") or {}
    payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])
    style_options = kit.ai_json.get("style_options") or {}
    html = render_resume_html(
        contact, payload, kit.template_name, style_options=style_options
    )
    return {
        "slug": hosted.slug,
        "candidate_name": str(contact.get("full_name") or "").strip(),
        "view_count": hosted.view_count,
        "last_viewed_at": hosted.last_viewed_at.isoformat() if hosted.last_viewed_at else None,
        "allow_download": hosted.allow_download,
        "role": kit.ai_json.get("role", ""),
        "company": kit.ai_json.get("company", ""),
        "template_name": kit.template_name,
        "html": html,
    }


@router.get("/r/{slug}/pdf")
async def download_hosted_resume_pdf(
    slug: str,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> Response:
    res = await session.execute(
        select(HostedResume).where(HostedResume.slug == slug, HostedResume.is_public.is_(True))
    )
    hosted = res.scalar_one_or_none()
    if hosted is None or not hosted.allow_download:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Download not available.")
    kit_res = await session.execute(
        select(ApplicationKit).where(ApplicationKit.id == hosted.kit_id)
    )
    kit = kit_res.scalar_one_or_none()
    if kit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume kit missing.")
    await StudioService(session, storage, router_ai).record_hosted_download(
        hosted,
        referrer=request.headers.get("referer", ""),
        user_agent=request.headers.get("user-agent", ""),
    )
    payload = TailoredResumePayload.model_validate(kit.ai_json["payload"])
    pdf_bytes = render_resume_pdf(
        kit.ai_json.get("contact", {}),
        payload,
        kit.template_name,
        style_options=kit.ai_json.get("style_options") or {},
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{slug}.pdf"'},
    )
