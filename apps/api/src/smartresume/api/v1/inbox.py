"""Smart Reply Inbox routes & HMAC-verified inbound email webhook."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.api.deps import get_app_settings, get_current_user, get_model_router
from smartresume.config import Settings
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.services.inbox_service import InboxService, verify_inbound_hmac

router = APIRouter(tags=["inbox"])


class InboundEmailWebhookPayload(BaseModel):
    to_alias: str
    sender: str
    subject: str
    body: str


class SimulateReplyRequest(BaseModel):
    sender: str = Field(default="recruiting@stripe.com")
    subject: str = Field(default="Interview Invitation - Backend Software Engineer at Stripe")
    body: str = Field(
        default="Hi! The hiring manager loved your background and would like to schedule a 45-minute technical interview next week."
    )


@router.get("/inbox")
async def get_inbox(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    messages = await InboxService(session, cfg=cfg).list_inbox(current_user.id)
    return {
        "inbox_alias": current_user.inbox_alias,
        "forwards_to": current_user.email,
        "webhook_configured": bool(cfg.inbound_email_webhook_secret),
        "messages": messages,
    }


@router.post("/inbox/simulate-reply", status_code=status.HTTP_201_CREATED)
async def simulate_reply(
    payload: SimulateReplyRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    return await InboxService(session, router_ai, cfg=cfg).ingest_inbound_email(
        to_alias=current_user.inbox_alias,
        sender=payload.sender,
        subject=payload.subject,
        body=payload.body,
    )


@router.post("/inbox/webhook/inbound")
@router.post("/webhooks/inbound-email")
async def inbound_email_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    raw_body = await request.body()
    if cfg.inbound_email_webhook_secret:
        sig = request.headers.get("x-smartresume-webhook-secret", "")
        if not verify_inbound_hmac(raw_body, sig, cfg.inbound_email_webhook_secret):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid inbound email webhook HMAC signature.",
            )
    elif cfg.app_env == "production":
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="INBOUND_EMAIL_WEBHOOK_SECRET is required in production.",
        )

    try:
        data = json.loads(raw_body.decode("utf-8"))
        # Support standard Cloudflare/Resend field aliases (to/from/text) as well as SmartResume fields
        to_alias = str(data.get("to_alias") or data.get("to") or "").strip()
        if isinstance(data.get("to"), list) and data["to"]:
            to_alias = str(data["to"][0]).strip()
        sender = str(data.get("sender") or data.get("from") or "recruiter@company.com").strip()
        subject = str(data.get("subject") or "(No subject)").strip()
        body = str(data.get("body") or data.get("text") or data.get("html") or "").strip()
        payload = InboundEmailWebhookPayload(to_alias=to_alias, sender=sender, subject=subject, body=body)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid payload: {exc}") from exc

    try:
        return await InboxService(session, router_ai, cfg=cfg).ingest_inbound_email(
            to_alias=payload.to_alias,
            sender=payload.sender,
            subject=payload.subject,
            body=payload.body,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
