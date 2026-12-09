"""AI Reply Assistant routes: recruiter email triage, Kanban auto-sync, and AI reply drafting."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.api.deps import get_app_settings, get_current_user, get_model_router
from smartresume.api.rate_limit import rate_limit
from smartresume.config import Settings
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.services.inbox_service import InboxService

router = APIRouter(tags=["inbox"])


class TriageEmailRequest(BaseModel):
    sender: str = Field(default="", max_length=255)
    subject: str = Field(default="", max_length=500)
    body: str = Field(..., min_length=1, max_length=12000)
    tone: Literal["professional", "enthusiastic", "concise"] = "professional"
    instruction: str = Field(default="", max_length=500)


class SampleInviteRequest(BaseModel):
    sender: str = Field(default="recruiting@stripe.com")
    subject: str = Field(default="Interview Invitation - Backend Software Engineer at Stripe")
    body: str = Field(
        default="Hi! The hiring manager loved your background and would like to schedule a 45-minute technical interview next week."
    )
    tone: Literal["professional", "enthusiastic", "concise"] = "professional"
    instruction: str = Field(default="", max_length=500)


class RegenerateDraftRequest(BaseModel):
    tone: Literal["professional", "enthusiastic", "concise"] = "professional"
    instruction: str = Field(default="", max_length=500)


class UpdateDraftRequest(BaseModel):
    draft_reply: str = Field(..., min_length=1, max_length=6000)


@router.get("/inbox")
async def get_inbox(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    messages = await InboxService(session, cfg=cfg).list_inbox(current_user.id)
    return {"messages": messages}


@router.post(
    "/inbox/triage",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("inbox_triage", limit=20, window_seconds=60))],
)
async def triage_recruiter_email(
    payload: TriageEmailRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    return await InboxService(session, router_ai, cfg=cfg).triage_email(
        user=current_user,
        sender=payload.sender,
        subject=payload.subject,
        body=payload.body,
        tone=payload.tone,
        instruction=payload.instruction,
    )


@router.post(
    "/inbox/simulate-reply",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("inbox_triage", limit=20, window_seconds=60))],
)
async def simulate_reply(
    payload: SampleInviteRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    return await InboxService(session, router_ai, cfg=cfg).triage_email(
        user=current_user,
        sender=payload.sender,
        subject=payload.subject,
        body=payload.body,
        tone=payload.tone,
        instruction=payload.instruction,
    )


@router.post(
    "/inbox/{email_id}/regenerate-draft",
    dependencies=[Depends(rate_limit("inbox_triage", limit=20, window_seconds=60))],
)
async def regenerate_inbox_draft(
    email_id: uuid.UUID,
    payload: RegenerateDraftRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    try:
        return await InboxService(session, router_ai, cfg=cfg).regenerate_draft(
            user=current_user,
            email_id=email_id,
            tone=payload.tone,
            instruction=payload.instruction,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch("/inbox/{email_id}/draft")
async def update_inbox_draft(
    email_id: uuid.UUID,
    payload: UpdateDraftRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    try:
        return await InboxService(session, cfg=cfg).update_draft(
            user_id=current_user.id,
            email_id=email_id,
            draft_reply=payload.draft_reply,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/inbox/{email_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_inbox_message(
    email_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> None:
    deleted = await InboxService(session, cfg=cfg).delete_message(
        user_id=current_user.id, email_id=email_id
    )
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inbox message not found.")
