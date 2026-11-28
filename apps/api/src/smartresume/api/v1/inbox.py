"""Smart Reply Inbox routes & inbound email webhook."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.api.deps import get_current_user, get_model_router
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.services.inbox_service import InboxService

router = APIRouter(tags=["inbox"])


class InboundEmailWebhookPayload(BaseModel):
    to_alias: str
    sender: str
    subject: str
    body: str


class SimulateReplyRequest(BaseModel):
    sender: str = Field(default="recruiting@stripe.com")
    subject: str = Field(default="Interview Invitation — Backend Software Engineer at Stripe")
    body: str = Field(
        default="Hi! The hiring manager loved your background and would like to schedule a 45-minute technical interview next week."
    )


@router.get("/inbox")
async def get_inbox(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    messages = await InboxService(session).list_inbox(current_user.id)
    return {
        "inbox_alias": current_user.inbox_alias,
        "forwards_to": current_user.email,
        "messages": messages,
    }


@router.post("/inbox/simulate-reply", status_code=status.HTTP_201_CREATED)
async def simulate_reply(
    payload: SimulateReplyRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    return await InboxService(session, router_ai).ingest_inbound_email(
        to_alias=current_user.inbox_alias,
        sender=payload.sender,
        subject=payload.subject,
        body=payload.body,
    )


@router.post("/webhooks/inbound-email")
async def inbound_email_webhook(
    payload: InboundEmailWebhookPayload,
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    try:
        return await InboxService(session, router_ai).ingest_inbound_email(
            to_alias=payload.to_alias,
            sender=payload.sender,
            subject=payload.subject,
            body=payload.body,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
