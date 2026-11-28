"""Transparent public pricing, billing summary, plan switching, credit packs & Stripe webhook."""

from __future__ import annotations

import uuid
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.api.deps import get_current_user
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.domain.enums import CreditTxType
from smartresume.services.billing_service import (
    CREDIT_PACKS,
    PRICING_CATALOG,
    BillingService,
)

router = APIRouter(tags=["billing"])


class SwitchPlanRequest(BaseModel):
    plan_code: str


class PurchasePackRequest(BaseModel):
    pack_code: str


class StripeWebhookPayload(BaseModel):
    id: str
    type: str
    user_id: uuid.UUID | None = None
    credits: int = 0


@router.get("/pricing")
async def public_pricing() -> dict:
    """100% transparent public pricing — never hidden behind a quiz or login wall."""
    return {
        "currency": "USD",
        "guarantees": [
            "Non-expiring Auto-Apply credits",
            "Automatic +1 credit refund on failed, closed, or Chrome-Extension-handoff submissions",
            "One-click self-serve cancel — permanent free read & export access to your history",
        ],
        "plans": [asdict(p) for p in PRICING_CATALOG],
        "credit_packs": [
            {"code": code, "credits": creds, "price_usd": price}
            for code, (creds, price) in CREDIT_PACKS.items()
        ],
    }


@router.get("/billing/summary")
async def get_billing_summary(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    return await BillingService(session).get_billing_summary(current_user.id)


@router.post("/billing/plan")
async def switch_plan(
    payload: SwitchPlanRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    try:
        return await BillingService(session).switch_plan(
            user_id=current_user.id, plan_code=payload.plan_code
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/billing/packs")
async def buy_credit_pack(
    payload: PurchasePackRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    try:
        return await BillingService(session).purchase_credit_pack(
            user_id=current_user.id, pack_code=payload.pack_code
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/webhooks/stripe")
async def stripe_webhook(
    payload: StripeWebhookPayload,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    billing = BillingService(session)
    is_new = await billing.record_stripe_event_once(payload.id, payload.type)
    if not is_new:
        return {"status": "duplicate_ignored", "event_id": payload.id}

    if payload.type == "checkout.session.completed" and payload.user_id and payload.credits > 0:
        await billing.grant_credits(
            user_id=payload.user_id,
            amount=payload.credits,
            tx_type=CreditTxType.GRANT_PACK,
            idempotency_key=f"stripe:{payload.id}",
            reference_id=payload.id,
            note="Stripe checkout credit pack",
        )
    return {"status": "processed", "event_id": payload.id}
