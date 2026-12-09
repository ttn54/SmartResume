"""Mock Interviewer API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.api.deps import get_current_user, get_model_router
from smartresume.api.rate_limit import rate_limit
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.services.billing_service import BillingService, QuotaExceededError
from smartresume.services.interview_service import InterviewService

router = APIRouter(prefix="/interviews", tags=["interview"])


class StartInterviewRequest(BaseModel):
    role: str = Field(..., min_length=2, max_length=160)
    company: str = Field(..., min_length=1, max_length=160)
    mode: str = "mock"
    match_id: uuid.UUID | None = None
    kit_id: uuid.UUID | None = None
    job_description: str = Field(default="", max_length=12000)


class ThankYouRequest(BaseModel):
    interviewer_name: str = Field(default="Hiring Team", max_length=120)


class AnswerInterviewRequest(BaseModel):
    answer_text: str = Field(..., min_length=5, max_length=6000)


@router.get("")
async def list_interviews(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> list[dict]:
    return await InterviewService(session, router_ai).list_sessions(current_user.id)


@router.post(
    "/start",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("interview_start", limit=15, window_seconds=60))],
)
async def start_interview(
    payload: StartInterviewRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    try:
        await BillingService(session).enforce_quota(current_user.id, "interview")
    except QuotaExceededError as exc:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=exc.to_http_detail()) from exc
    return await InterviewService(session, router_ai).start_session(
        user_id=current_user.id,
        role=payload.role,
        company=payload.company,
        mode=payload.mode,
        match_id=payload.match_id,
        kit_id=payload.kit_id,
        job_description=payload.job_description,
    )


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_interview(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> None:
    try:
        await InterviewService(session, router_ai).delete_session(
            user_id=current_user.id, session_id=session_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/{session_id}/thank-you",
    dependencies=[Depends(rate_limit("interview_thank_you", limit=15, window_seconds=60))],
)
async def generate_thank_you(
    session_id: uuid.UUID,
    payload: ThankYouRequest = ThankYouRequest(),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    try:
        return await InterviewService(session, router_ai).generate_thank_you_email(
            user_id=current_user.id,
            session_id=session_id,
            candidate_name=current_user.full_name,
            interviewer_name=payload.interviewer_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/{session_id}/answer",
    dependencies=[Depends(rate_limit("interview_answer", limit=30, window_seconds=60))],
)
async def answer_interview(
    session_id: uuid.UUID,
    payload: AnswerInterviewRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    try:
        return await InterviewService(session, router_ai).submit_answer(
            user_id=current_user.id, session_id=session_id, answer_text=payload.answer_text
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
