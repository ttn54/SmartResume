"""Transparent public pricing, billing summary, Stripe Checkout/Portal, usage quotas & verified webhooks."""

from __future__ import annotations

import json
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.api.deps import get_app_settings, get_current_user
from smartresume.config import Settings
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.services.billing_service import (
    PRICING_CATALOG,
    BillingService,
    verify_stripe_signature,
)

router = APIRouter(tags=["billing"])


class SwitchPlanRequest(BaseModel):
    plan_code: str


class PurchasePackRequest(BaseModel):
    pack_code: str


@router.get("/pricing")
async def public_pricing() -> dict:
    """100% transparent public pricing - never hidden behind a quiz or login wall."""
    return {
        "currency": "USD",
        "guarantees": [
            "10 free tailored resumes/month with no credit card required",
            "Zero fabricated skills or unverified claims",
            "One-click self-serve cancel with permanent free read & export access to your history",
        ],
        "plans": [asdict(p) for p in PRICING_CATALOG],
    }


@router.get("/billing/summary")
async def get_billing_summary(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    return await BillingService(session).get_billing_summary(current_user.id, cfg=cfg)


@router.get("/billing/usage")
async def get_billing_usage(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    return await BillingService(session).get_monthly_usage(current_user.id)


@router.get("/billing/invoices")
async def get_billing_invoices(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    return await BillingService(session).list_stripe_invoices(user_id=current_user.id, cfg=cfg)


@router.post("/billing/checkout/subscription")
async def checkout_subscription(
    payload: SwitchPlanRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    try:
        return await BillingService(session).create_stripe_checkout(
            user=current_user, cfg=cfg, mode="subscription", plan_code=payload.plan_code
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/billing/checkout/credits")
async def checkout_credits(
    payload: PurchasePackRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    if cfg.app_env == "production":
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Credit packs have been retired in favor of Pro Unlimited.",
        )
    try:
        return await BillingService(session).create_stripe_checkout(
            user=current_user, cfg=cfg, mode="payment", pack_code=payload.pack_code
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/billing/portal")
async def billing_portal(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    try:
        return await BillingService(session).create_stripe_portal(user_id=current_user.id, cfg=cfg)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/billing/plan")
async def switch_plan(
    payload: SwitchPlanRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    if cfg.app_env == "production" or cfg.stripe_secret_key:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Direct plan switching requires Stripe Checkout in production.",
        )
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
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    if cfg.app_env == "production" or cfg.stripe_secret_key:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Credit packs require Stripe Checkout in production.",
        )
    try:
        return await BillingService(session).purchase_credit_pack(
            user_id=current_user.id, pack_code=payload.pack_code
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/billing/webhook")
@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    raw_body = await request.body()
    if cfg.stripe_webhook_secret:
        sig = request.headers.get("stripe-signature", "")
        if not verify_stripe_signature(raw_body, sig, cfg.stripe_webhook_secret):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Stripe signature.")
    elif cfg.app_env == "production":
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="STRIPE_WEBHOOK_SECRET is required in production.",
        )

    try:
        event = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Malformed webhook JSON.") from exc

    try:
        return await BillingService(session).process_stripe_event(event, cfg=cfg)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
