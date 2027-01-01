"""API routes for Preferences, Global Jobs, Match Evidence, Review Queue, Kanban & Answer Library."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.api.deps import get_app_settings, get_current_user, get_model_router, get_storage
from smartresume.api.rate_limit import rate_limit
from smartresume.config import Settings
from smartresume.db.models import (
    ApplicationKit,
    ApplicationRun,
    GlobalJob,
    SavedJobSearch,
    User,
    UserJobMatch,
    UserSearchPreferences,
)
from smartresume.db.session import get_db_session
from smartresume.domain.enums import ApplicationStatus
from smartresume.integrations.storage import StorageBackend
from smartresume.services.apply_service import AnswerLibraryService, ApplyService
from smartresume.services.billing_service import InsufficientCreditsError, QuotaExceededError
from smartresume.services.matching_service import JobCatalogService

router = APIRouter(tags=["jobs_and_apply"])


class PreferencesPayload(BaseModel):
    target_roles: list[str] = Field(default_factory=list)
    excluded_title_keywords: list[str] = Field(default_factory=list)
    company_blocklist: list[str] = Field(default_factory=list)
    min_salary: int | None = None
    salary_currency: str = "USD"
    include_unlisted_salary: bool = True
    work_modes: list[str] = Field(default_factory=list)
    allowed_countries: list[str] = Field(default_factory=list)
    allowed_cities: list[str] = Field(default_factory=list)
    work_auth_matrix: dict[str, str] = Field(default_factory=dict)
    max_job_age_days: int = Field(default=30, ge=1, le=365)
    automation_mode: Literal["MANUAL", "REVIEW", "HYBRID", "AUTO"] = "REVIEW"
    auto_apply_min_score: int = Field(default=80, ge=0, le=100)
    daily_apply_cap: int = Field(default=20, ge=1, le=200)


class SyncBoardRequest(BaseModel):
    company: str
    ats_provider: Literal["greenhouse", "lever", "ashby"]
    board_slug: str
    max_jobs: int = Field(default=20, ge=1, le=50)


class SyncLiveRequest(BaseModel):
    companies: list[str] | None = None
    per_board_limit: int = Field(default=10, ge=1, le=25)


class LiveSearchRequest(BaseModel):
    role: str = Field(..., min_length=2, max_length=150)
    location: str = Field(default="", max_length=120)
    results_wanted: int = Field(default=20, ge=5, le=60)
    offset: int = Field(default=0, ge=0, le=300)
    limit: int = Field(default=100, ge=10, le=250)


class QueueReviewRequest(BaseModel):
    template_name: Literal["latex_swe", "harvard", "modern", "classic"] = "latex_swe"


class ApproveSubmitRequest(BaseModel):
    custom_answers: dict[str, str] = Field(default_factory=dict)
    simulate_failure: bool = False


class StatusUpdateRequest(BaseModel):
    status: ApplicationStatus


class AnswerUpsertRequest(BaseModel):
    canonical_key: str | None = None
    question_text: str = Field(..., min_length=3)
    answer_text: str = Field(..., min_length=1)


class AnswerUpdateRequest(BaseModel):
    canonical_key: str | None = None
    question_text: str | None = Field(default=None, min_length=3)
    answer_text: str | None = Field(default=None, min_length=1)


class AnswerAIDraftRequest(BaseModel):
    question_text: str = Field(..., min_length=3, max_length=600)
    role_context: str = Field(default="", max_length=400)


class SavedSearchCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    query: str = Field(..., min_length=1, max_length=200)
    location: str = Field(default="", max_length=120)
    remote_only: bool = False
    industry: str = Field(default="general", max_length=64)
    notify_daily: bool = False


class MarkAppliedRequest(BaseModel):
    notes: str = Field(default="", max_length=4000)


class ApplicationCreateRequest(BaseModel):
    company: str = Field(..., min_length=1, max_length=160)
    role: str = Field(..., min_length=1, max_length=200)
    location: str = Field(default="", max_length=160)
    apply_url: str = Field(default="", max_length=1000)
    status: ApplicationStatus = ApplicationStatus.SUBMITTED
    notes: str = Field(default="", max_length=4000)
    kit_id: uuid.UUID | None = None


class ApplicationPatchRequest(BaseModel):
    status: ApplicationStatus | None = None
    notes: str | None = Field(default=None, max_length=4000)
    next_followup_at: datetime | None = None
    clear_followup: bool = False


@router.get("/preferences", response_model=PreferencesPayload)
async def get_preferences(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> PreferencesPayload:
    res = await session.execute(
        select(UserSearchPreferences).where(UserSearchPreferences.user_id == current_user.id)
    )
    row = res.scalar_one_or_none()
    if row is None:
        return PreferencesPayload()
    return PreferencesPayload(
        target_roles=row.target_roles,
        excluded_title_keywords=row.excluded_title_keywords,
        company_blocklist=row.company_blocklist,
        min_salary=row.min_salary,
        salary_currency=row.salary_currency,
        include_unlisted_salary=row.include_unlisted_salary,
        work_modes=row.work_modes,
        allowed_countries=row.allowed_countries,
        allowed_cities=row.allowed_cities,
        work_auth_matrix=row.work_auth_matrix,
        max_job_age_days=row.max_job_age_days,
        automation_mode=row.automation_mode,  # type: ignore[arg-type]
        auto_apply_min_score=row.auto_apply_min_score,
        daily_apply_cap=row.daily_apply_cap,
    )


@router.put("/preferences", response_model=PreferencesPayload)
async def update_preferences(
    payload: PreferencesPayload,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> PreferencesPayload:
    res = await session.execute(
        select(UserSearchPreferences).where(UserSearchPreferences.user_id == current_user.id)
    )
    row = res.scalar_one_or_none()
    if row is None:
        row = UserSearchPreferences(user_id=current_user.id)
        session.add(row)
    for k, v in payload.model_dump().items():
        setattr(row, k, v)
    await session.commit()
    return payload


def _require_admin_in_prod(user: User, cfg: Settings) -> None:
    if cfg.app_env == "production" and user.email.strip().lower() not in cfg.admin_email_set:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This catalog operation is restricted to administrators in production.",
        )


@router.post("/jobs/seed-demo")
async def seed_demo_jobs(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    _require_admin_in_prod(current_user, cfg)
    count = await JobCatalogService(session, router_ai).seed_realistic_demo_jobs()
    return {"seeded_jobs": count}


@router.delete("/jobs/demo")
async def clear_demo_jobs(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    _require_admin_in_prod(current_user, cfg)
    removed = await JobCatalogService(session).clear_demo_jobs()
    return {"removed_demo_jobs": removed}


@router.post(
    "/jobs/sync-live",
    dependencies=[Depends(rate_limit("jobs_sync_live", limit=6, window_seconds=60))],
)
async def sync_live_boards(
    payload: SyncLiveRequest = SyncLiveRequest(),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    return await JobCatalogService(session, router_ai).sync_live_presets(
        companies=payload.companies,
        per_board_limit=payload.per_board_limit,
    )


@router.post(
    "/jobs/sync-board",
    dependencies=[Depends(rate_limit("jobs_sync_board", limit=10, window_seconds=60))],
)
async def sync_ats_board(
    payload: SyncBoardRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    count = await JobCatalogService(session, router_ai).sync_ats_board(
        payload.company, payload.ats_provider, payload.board_slug, max_jobs=payload.max_jobs
    )
    return {"synced_jobs": count, "company": payload.company, "ats_provider": payload.ats_provider}


@router.post(
    "/jobs/live-search",
    dependencies=[Depends(rate_limit("jobs_live_search", limit=12, window_seconds=60))],
)
async def live_search_jobs(
    payload: LiveSearchRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    svc = JobCatalogService(session, router_ai)
    fetched = await svc.live_search_jobs(
        role=payload.role,
        location=payload.location,
        results_wanted=payload.results_wanted,
        offset=payload.offset,
    )
    matches = await svc.compute_user_matches(
        current_user.id, query=payload.role, location=payload.location, limit=payload.limit
    )
    return {
        "fetched_live": fetched,
        "offset": payload.offset,
        "next_offset": payload.offset + payload.results_wanted,
        "total_matches": len(matches),
        "matches": matches,
    }


@router.get("/jobs")
async def search_matched_jobs(
    q: str = Query(default=""),
    location: str = Query(default=""),
    work_mode: str = Query(default=""),
    skill: str = Query(default=""),
    company: str = Query(default=""),
    seniority: str = Query(default=""),
    sort: Literal["relevant", "newest", "salary"] = Query(default="relevant"),
    hide_failed: bool = Query(default=False),
    bookmarked_only: bool = Query(default=False),
    limit: int = Query(default=60, ge=1, le=250),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> list[dict]:
    items = await JobCatalogService(session, router_ai).compute_user_matches(
        current_user.id,
        include_failed_hard_filters=not hide_failed,
        query=q,
        location=location,
        work_mode=work_mode,
        skill=skill,
        company=company,
        seniority=seniority,
        sort=sort,
        limit=limit,
    )
    bm_res = await session.execute(
        select(UserJobMatch.id, UserJobMatch.is_bookmarked).where(
            UserJobMatch.user_id == current_user.id,
            UserJobMatch.is_bookmarked.is_(True),
        )
    )
    bookmarked_ids = {str(mid) for mid, _bm in bm_res.all()}
    for item in items:
        item["is_bookmarked"] = item.get("match_id") in bookmarked_ids
    if bookmarked_only:
        items = [i for i in items if i["is_bookmarked"]]
    return items


@router.post("/jobs/{match_id}/bookmark")
async def toggle_job_bookmark(
    match_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    res = await session.execute(
        select(UserJobMatch).where(
            UserJobMatch.id == match_id, UserJobMatch.user_id == current_user.id
        )
    )
    match = res.scalar_one_or_none()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job match not found.")
    match.is_bookmarked = not bool(match.is_bookmarked)
    await session.commit()
    return {"match_id": str(match.id), "is_bookmarked": match.is_bookmarked}


@router.get("/jobs/saved-searches")
async def list_saved_searches(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    res = await session.execute(
        select(SavedJobSearch)
        .where(SavedJobSearch.user_id == current_user.id)
        .order_by(desc(SavedJobSearch.created_at))
    )
    return [
        {
            "id": str(s.id),
            "name": s.name,
            "query": s.query,
            "location": s.location,
            "remote_only": s.remote_only,
            "industry": s.industry,
            "notify_daily": s.notify_daily,
            "created_at": s.created_at.isoformat(),
        }
        for s in res.scalars().all()
    ]


@router.post("/jobs/saved-searches", status_code=status.HTTP_201_CREATED)
async def create_saved_search(
    payload: SavedSearchCreateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    row = SavedJobSearch(
        user_id=current_user.id,
        name=payload.name.strip(),
        query=payload.query.strip(),
        location=payload.location.strip(),
        remote_only=payload.remote_only,
        industry=payload.industry.strip() or "general",
        notify_daily=payload.notify_daily,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return {
        "id": str(row.id),
        "name": row.name,
        "query": row.query,
        "location": row.location,
        "remote_only": row.remote_only,
        "industry": row.industry,
        "notify_daily": row.notify_daily,
        "created_at": row.created_at.isoformat(),
    }


@router.delete("/jobs/saved-searches/{search_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_search(
    search_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    res = await session.execute(
        select(SavedJobSearch).where(
            SavedJobSearch.id == search_id, SavedJobSearch.user_id == current_user.id
        )
    )
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved search not found.")
    await session.delete(row)
    await session.commit()


@router.post("/jobs/{job_id}/queue")
async def queue_job_for_review(
    job_id: uuid.UUID,
    payload: QueueReviewRequest = QueueReviewRequest(),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    try:
        return await ApplyService(session, storage, router_ai).queue_for_review(
            user=current_user, job_id=job_id, template_name=payload.template_name
        )
    except QuotaExceededError as exc:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=exc.to_http_detail()) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/review-queue")
async def get_review_queue(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> list[dict]:
    return await ApplyService(session, storage, router_ai).list_review_queue(current_user.id)


@router.post("/review-queue/{match_id}/approve")
async def approve_review_item(
    match_id: uuid.UUID,
    payload: ApproveSubmitRequest = ApproveSubmitRequest(),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    try:
        return await ApplyService(session, storage, router_ai).approve_and_submit(
            user=current_user,
            match_id=match_id,
            custom_answers=payload.custom_answers,
            simulate_failure=payload.simulate_failure,
        )
    except InsufficientCreditsError as exc:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/review-queue/{match_id}/mark-applied")
async def mark_guided_applied(
    match_id: uuid.UUID,
    payload: MarkAppliedRequest = MarkAppliedRequest(),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    try:
        return await ApplyService(session, storage, router_ai).mark_guided_applied(
            user=current_user, match_id=match_id, notes=payload.notes
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/review-queue/{match_id}/skip")
async def skip_review_item(
    match_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    res = await session.execute(
        select(UserJobMatch).where(
            UserJobMatch.id == match_id, UserJobMatch.user_id == current_user.id
        )
    )
    match = res.scalar_one_or_none()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")
    match.status = ApplicationStatus.SKIPPED.value
    await session.commit()
    return {"match_id": str(match.id), "status": match.status}


@router.get("/applications")
async def list_applications(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    res = await session.execute(
        select(UserJobMatch, GlobalJob)
        .join(GlobalJob, UserJobMatch.global_job_id == GlobalJob.id)
        .where(UserJobMatch.user_id == current_user.id)
        .order_by(desc(UserJobMatch.updated_at))
    )
    pairs = res.all()
    if not pairs:
        return []

    match_ids = [match.id for match, _ in pairs]
    latest_run_by_match: dict[uuid.UUID, ApplicationRun] = {}
    runs_res = await session.execute(
        select(ApplicationRun)
        .where(ApplicationRun.match_id.in_(match_ids), ApplicationRun.user_id == current_user.id)
        .order_by(desc(ApplicationRun.created_at))
    )
    for run in runs_res.scalars().all():
        if run.match_id not in latest_run_by_match:
            latest_run_by_match[run.match_id] = run

    latest_kit_by_match: dict[uuid.UUID, ApplicationKit] = {}
    kits_res = await session.execute(
        select(ApplicationKit)
        .where(ApplicationKit.match_id.in_(match_ids), ApplicationKit.user_id == current_user.id)
        .order_by(desc(ApplicationKit.created_at))
    )
    for kit in kits_res.scalars().all():
        if kit.match_id and kit.match_id not in latest_kit_by_match:
            latest_kit_by_match[kit.match_id] = kit

    rows: list[dict] = []
    for match, job in pairs:
        run = latest_run_by_match.get(match.id)
        kit = latest_kit_by_match.get(match.id)
        rows.append(
            {
                "match_id": str(match.id),
                "job_id": str(job.id),
                "kit_id": str(kit.id) if kit else None,
                "has_cover_letter": bool(kit and kit.cover_letter_text),
                "company": job.company,
                "role": job.role,
                "location": job.location,
                "ats_provider": job.ats_provider,
                "apply_url": job.apply_url,
                "status": match.status,
                "overall_score": match.overall_score,
                "notes": match.notes or "",
                "next_followup_at": match.next_followup_at.isoformat() if match.next_followup_at else None,
                "applied_at": match.applied_at.isoformat() if match.applied_at else None,
                "latest_run": (
                    {
                        "id": str(run.id),
                        "tier": run.tier,
                        "status": run.status,
                        "proof_key": run.proof_screenshot_r2_key,
                        "error_message": run.error_message,
                    }
                    if run
                    else None
                ),
            }
        )
    return rows


@router.get("/applications/export.csv")
async def export_applications_csv(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    apps = await list_applications(current_user=current_user, session=session)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["Company", "Role", "Location", "Status", "Score", "Applied At", "Next Follow-Up", "Notes", "Apply URL"]
    )
    for a in apps:
        writer.writerow(
            [
                a["company"],
                a["role"],
                a["location"],
                a["status"],
                a["overall_score"],
                a["applied_at"] or "",
                a["next_followup_at"] or "",
                a["notes"] or "",
                a["apply_url"] or "",
            ]
        )
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="smartresume_applications.csv"'},
    )


@router.post("/applications", status_code=status.HTTP_201_CREATED)
async def create_manual_application(
    payload: ApplicationCreateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """Create or update a tracked application directly (from Resume Studio or external job boards)."""
    from datetime import UTC

    from smartresume.integrations.ats_collectors import compute_url_hash

    now = datetime.now(UTC)
    kit: ApplicationKit | None = None
    if payload.kit_id is not None:
        k_res = await session.execute(
            select(ApplicationKit).where(
                ApplicationKit.id == payload.kit_id, ApplicationKit.user_id == current_user.id
            )
        )
        kit = k_res.scalar_one_or_none()
        if kit is not None and kit.match_id is not None:
            m_res = await session.execute(
                select(UserJobMatch, GlobalJob)
                .join(GlobalJob, UserJobMatch.global_job_id == GlobalJob.id)
                .where(UserJobMatch.id == kit.match_id, UserJobMatch.user_id == current_user.id)
            )
            pair = m_res.one_or_none()
            if pair is not None:
                existing_match, existing_job = pair
                existing_match.status = payload.status.value
                if payload.status == ApplicationStatus.SUBMITTED and existing_match.applied_at is None:
                    existing_match.applied_at = now
                if payload.notes.strip():
                    existing_match.notes = payload.notes.strip()
                await session.commit()
                return {
                    "match_id": str(existing_match.id),
                    "job_id": str(existing_job.id),
                    "kit_id": str(kit.id),
                    "company": existing_job.company,
                    "role": existing_job.role,
                    "location": existing_job.location,
                    "apply_url": existing_job.apply_url,
                    "status": existing_match.status,
                    "applied_at": existing_match.applied_at.isoformat() if existing_match.applied_at else None,
                }

    url_clean = payload.apply_url.strip()
    dedupe_key = f"manual://{current_user.id}/{url_clean}" if url_clean else f"manual://{current_user.id}/{uuid.uuid4().hex}"
    url_hash = compute_url_hash(dedupe_key)
    existing_job_res = await session.execute(select(GlobalJob).where(GlobalJob.url_hash == url_hash))
    job = existing_job_res.scalar_one_or_none()
    if job is None:
        kit_jd = str((kit.ai_json or {}).get("job_description") or "") if kit else ""
        job = GlobalJob(
            ats_provider="external",
            company=payload.company.strip(),
            role=payload.role.strip(),
            location=payload.location.strip() or "Remote / Unspecified",
            apply_url=url_clean,
            url_hash=url_hash,
            description=kit_jd[:12000],
            is_active=False,
        )
        session.add(job)
        await session.flush()

    existing_match_res = await session.execute(
        select(UserJobMatch).where(
            UserJobMatch.user_id == current_user.id, UserJobMatch.global_job_id == job.id
        )
    )
    match = existing_match_res.scalar_one_or_none()
    if match is None:
        match = UserJobMatch(
            user_id=current_user.id,
            global_job_id=job.id,
            status=payload.status.value,
            overall_score=int(((kit.ai_json or {}).get("payload", {}) if kit else {}).get("ats_score_after", 85) or 85),
            hard_filter_passed=True,
            applied_at=now if payload.status == ApplicationStatus.SUBMITTED else None,
            notes=payload.notes.strip(),
        )
        session.add(match)
        await session.flush()
    else:
        match.status = payload.status.value
        if payload.status == ApplicationStatus.SUBMITTED and match.applied_at is None:
            match.applied_at = now
        if payload.notes.strip():
            match.notes = payload.notes.strip()

    if kit is not None and kit.match_id is None:
        kit.match_id = match.id

    await session.commit()
    return {
        "match_id": str(match.id),
        "job_id": str(job.id),
        "kit_id": str(kit.id) if kit else None,
        "company": job.company,
        "role": job.role,
        "location": job.location,
        "apply_url": job.apply_url,
        "status": match.status,
        "applied_at": match.applied_at.isoformat() if match.applied_at else None,
    }


@router.patch("/applications/{match_id}")
async def patch_application(
    match_id: uuid.UUID,
    payload: ApplicationPatchRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    res = await session.execute(
        select(UserJobMatch).where(
            UserJobMatch.id == match_id, UserJobMatch.user_id == current_user.id
        )
    )
    match = res.scalar_one_or_none()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    if payload.status is not None:
        match.status = payload.status.value
    if payload.notes is not None:
        match.notes = payload.notes
    if payload.clear_followup or ("next_followup_at" in payload.model_fields_set and payload.next_followup_at is None):
        match.next_followup_at = None
    elif payload.next_followup_at is not None:
        match.next_followup_at = payload.next_followup_at
    await session.commit()
    return {
        "match_id": str(match.id),
        "status": match.status,
        "notes": match.notes,
        "next_followup_at": match.next_followup_at.isoformat() if match.next_followup_at else None,
    }


@router.delete("/applications/{match_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    match_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    res = await session.execute(
        select(UserJobMatch).where(
            UserJobMatch.id == match_id, UserJobMatch.user_id == current_user.id
        )
    )
    match = res.scalar_one_or_none()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    await session.delete(match)
    await session.commit()


@router.patch("/applications/{match_id}/status")
async def update_application_status(
    match_id: uuid.UUID,
    payload: StatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    res = await session.execute(
        select(UserJobMatch).where(
            UserJobMatch.id == match_id, UserJobMatch.user_id == current_user.id
        )
    )
    match = res.scalar_one_or_none()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    match.status = payload.status.value
    await session.commit()
    return {"match_id": str(match.id), "status": match.status}


@router.get("/answers")
async def list_answers(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    return await AnswerLibraryService(session).list_entries(current_user.id)


@router.post("/answers", status_code=status.HTTP_201_CREATED)
async def upsert_answer(
    payload: AnswerUpsertRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    return await AnswerLibraryService(session, router_ai).upsert_entry(
        user_id=current_user.id,
        question_text=payload.question_text,
        answer_text=payload.answer_text,
        canonical_key=payload.canonical_key,
    )


@router.post(
    "/answers/draft-ai",
    dependencies=[Depends(rate_limit("answers_draft_ai", limit=20, window_seconds=60))],
)
async def draft_answer_ai(
    payload: AnswerAIDraftRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    return await AnswerLibraryService(session, router_ai).draft_answer_with_ai(
        user_id=current_user.id,
        question_text=payload.question_text,
        role_context=payload.role_context,
        storage=storage,
    )


@router.patch("/answers/{entry_id}")
async def update_answer(
    entry_id: uuid.UUID,
    payload: AnswerUpdateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    updated = await AnswerLibraryService(session, router_ai).update_entry(
        user_id=current_user.id,
        entry_id=entry_id,
        question_text=payload.question_text,
        answer_text=payload.answer_text,
        canonical_key=payload.canonical_key,
    )
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Answer not found.")
    return updated


@router.delete("/answers/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_answer(
    entry_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    deleted = await AnswerLibraryService(session).delete_entry(current_user.id, entry_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Answer not found.")
