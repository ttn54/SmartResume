"""Mock Interviewer API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.api.deps import get_current_user, get_model_router
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.services.interview_service import InterviewService

router = APIRouter(prefix="/interviews", tags=["interview"])


class StartInterviewRequest(BaseModel):
    role: str = Field(..., min_length=2, max_length=160)
    company: str = Field(..., min_length=1, max_length=160)
    mode: str = "mock"
    match_id: uuid.UUID | None = None


class AnswerInterviewRequest(BaseModel):
    answer_text: str = Field(..., min_length=5, max_length=6000)


@router.get("")
async def list_interviews(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> list[dict]:
    return await InterviewService(session, router_ai).list_sessions(current_user.id)


@router.post("/start", status_code=status.HTTP_201_CREATED)
async def start_interview(
    payload: StartInterviewRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    return await InterviewService(session, router_ai).start_session(
        user_id=current_user.id,
        role=payload.role,
        company=payload.company,
        mode=payload.mode,
        match_id=payload.match_id,
    )


@router.post("/{session_id}/answer")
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
