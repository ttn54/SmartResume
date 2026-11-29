"""Tests for Phase 3: Stripe webhook HMAC signature & idempotency, prod free-mint block, Free vs Pro quotas."""

from __future__ import annotations

import hashlib
import hmac
import json
import time

import pytest
from httpx import ASGITransport, AsyncClient

from smartresume.api.deps import get_app_settings
from smartresume.config import Settings
from smartresume.db.session import DatabaseManager, get_db_session
from smartresume.main import create_app


def _sign_stripe(body: bytes, secret: str) -> str:
    ts = int(time.time())
    sig = hmac.new(secret.encode("utf-8"), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={ts},v1={sig}"


@pytest.mark.asyncio
async def test_stripe_webhook_signature_idempotency_and_prod_billing_lock(
    db_manager: DatabaseManager,
    test_settings: Settings,
) -> None:
    wh_secret = "whsec_test_secret_1234567890"
    prod_cfg = test_settings.model_copy(
        update={
            "app_env": "production",
            "jwt_secret_key": "p" * 64,
            "stripe_secret_key": "sk_test_fake",
            "stripe_webhook_secret": wh_secret,
        }
    )
    app = create_app(prod_cfg)
    app.dependency_overrides[get_app_settings] = lambda: prod_cfg

    async def _override_session():
        async with db_manager.session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "payer@smartresume.dev", "password": "Password123!", "full_name": "Payer"},
        )
        assert reg.status_code == 201
        user_id = reg.json()["user"]["id"]

        # Free self-serve plan/pack minting MUST be blocked in production
        free_plan = await client.post("/api/v1/billing/plan", json={"plan_code": "pro_monthly"})
        assert free_plan.status_code == 402
        free_pack = await client.post("/api/v1/billing/packs", json={"pack_code": "pack_300"})
        assert free_pack.status_code == 402

        # Invalid Stripe signature rejected with 400
        sub_event = {
            "id": "evt_sub_activate_1",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "customer": "cus_123",
                    "subscription": "sub_123",
                    "metadata": {"user_id": user_id, "plan_code": "pro_monthly"},
                }
            },
        }
        raw = json.dumps(sub_event).encode("utf-8")
        bad = await client.post(
            "/api/v1/billing/webhook",
            content=raw,
            headers={"stripe-signature": "t=123,v1=invalid"},
        )
        assert bad.status_code == 400

        # Valid signature activates Pro and grants credits ONCE (idempotent on duplicate)
        valid_sig = _sign_stripe(raw, wh_secret)
        ok1 = await client.post("/api/v1/billing/webhook", content=raw, headers={"stripe-signature": valid_sig})
        assert ok1.status_code == 200
        assert ok1.json()["status"] == "processed"

        ok2 = await client.post("/api/v1/billing/webhook", content=raw, headers={"stripe-signature": valid_sig})
        assert ok2.status_code == 200
        assert ok2.json()["status"] == "duplicate_ignored"

        summary = await client.get("/api/v1/billing/summary")
        assert summary.json()["plan_code"] == "pro_monthly"
        assert summary.json()["credit_balance"] == 55  # 5 signup + 50 Pro once

        # Monthly renewal invoice.paid grants +50 Pro credits (and is idempotent on replay)
        renew_event = {
            "id": "evt_inv_renew_1",
            "type": "invoice.paid",
            "data": {
                "object": {
                    "customer": "cus_123",
                    "subscription": "sub_123",
                    "billing_reason": "subscription_cycle",
                }
            },
        }
        renew_raw = json.dumps(renew_event).encode("utf-8")
        rn1 = await client.post("/api/v1/billing/webhook", content=renew_raw, headers={"stripe-signature": _sign_stripe(renew_raw, wh_secret)})
        assert rn1.status_code == 200
        assert rn1.json()["status"] == "processed"
        rn2 = await client.post("/api/v1/billing/webhook", content=renew_raw, headers={"stripe-signature": _sign_stripe(renew_raw, wh_secret)})
        assert rn2.json()["status"] == "duplicate_ignored"
        assert (await client.get("/api/v1/billing/summary")).json()["credit_balance"] == 105

        # Subscription cancellation downgrades cleanly back to free
        del_event = {
            "id": "evt_sub_cancel_1",
            "type": "customer.subscription.deleted",
            "data": {"object": {"id": "sub_123", "customer": "cus_123"}},
        }
        del_raw = json.dumps(del_event).encode("utf-8")
        del_res = await client.post(
            "/api/v1/billing/webhook",
            content=del_raw,
            headers={"stripe-signature": _sign_stripe(del_raw, wh_secret)},
        )
        assert del_res.status_code == 200
        summary2 = await client.get("/api/v1/billing/summary")
        assert summary2.json()["plan_code"] == "free"


@pytest.mark.asyncio
async def test_free_quota_enforced_and_pro_unlimited(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "quota@smartresume.dev", "password": "Password123!", "full_name": "Quota Tester"},
    )
    assert reg.status_code == 201
    await client.put(
        "/api/v1/experience-graph",
        json={
            "summary": "Python developer",
            "skills": [{"name": "Python", "category": "Languages", "source": "resume"}],
            "work_experiences": [],
            "projects": [],
            "educations": [],
        },
    )

    body = {
        "role": "Backend Engineer",
        "company": "Acme",
        "job_description": "Hiring a Python engineer to build scalable APIs and microservices.",
    }
    # Free (Beta) tier allows 10 free tailors/month with 0 credits deducted (user starts with 5 signup credits)
    for _ in range(10):
        r = await client.post("/api/v1/kits/tailor", json=body)
        assert r.status_code == 201
    s_after_10 = await client.get("/api/v1/billing/summary")
    assert s_after_10.json()["credit_balance"] == 5

    # Next 5 tailors (11th-15th) automatically use 1 credit each from non-expiring wallet — never blocked while credits remain!
    for _ in range(5):
        r_over = await client.post("/api/v1/kits/tailor", json=body)
        assert r_over.status_code == 201
    s_after_15 = await client.get("/api/v1/billing/summary")
    assert s_after_15.json()["credit_balance"] == 0

    # 16th tailor (past 10 free AND 0 credits left) hits HTTP 402 QUOTA_EXCEEDED
    r16 = await client.post("/api/v1/kits/tailor", json=body)
    assert r16.status_code == 402
    assert r16.json()["detail"]["code"] == "QUOTA_EXCEEDED"
    assert r16.json()["detail"]["feature"] == "tailor"
    assert r16.json()["detail"]["limit"] == 10

    # Buying a credit pack immediately unlocks more resumes on Free (uses 1 credit -> 99 left)
    pack = await client.post("/api/v1/billing/packs", json={"pack_code": "pack_100"})
    assert pack.status_code == 200
    r16_ok = await client.post("/api/v1/kits/tailor", json=body)
    assert r16_ok.status_code == 201
    s_after_pack = await client.get("/api/v1/billing/summary")
    assert s_after_pack.json()["credit_balance"] == 99

    # Upgrade to Pro (in test mode) -> unlimited tailors with 0 credits deducted
    up = await client.post("/api/v1/billing/plan", json={"plan_code": "pro_monthly"})
    assert up.status_code == 200
    bal_before_pro_tailor = (await client.get("/api/v1/billing/summary")).json()["credit_balance"]
    r17 = await client.post("/api/v1/kits/tailor", json=body)
    assert r17.status_code == 201

    s_pro = await client.get("/api/v1/billing/summary")
    assert s_pro.json()["credit_balance"] == bal_before_pro_tailor
    assert s_pro.json()["usage"]["tailor"]["limit"] is None
    assert s_pro.json()["usage"]["tailor"]["used"] == 17


@pytest.mark.asyncio
async def test_admin_email_automatically_has_power_plan_and_unlimited_quotas(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "tat.tung1305@gmail.com", "password": "AdminPassword123!", "full_name": "Tung Admin"},
    )
    assert reg.status_code == 201

    prof = await client.get("/api/v1/profile")
    assert prof.status_code == 200
    assert prof.json()["plan_code"] == "power_monthly"
    assert prof.json()["credit_balance"] == 9999

    summary = await client.get("/api/v1/billing/summary")
    assert summary.status_code == 200
    assert summary.json()["plan_code"] == "power_monthly"
    assert summary.json()["is_admin"] is True
    assert summary.json()["usage"]["tailor"]["limit"] is None


@pytest.mark.asyncio
async def test_pro_to_ultra_upgrade_webhook_grants_credit_difference_once(
    client: AsyncClient, test_settings
) -> None:
    test_settings.stripe_price_pro_monthly = "price_test_pro_m"
    test_settings.stripe_price_power_monthly = "price_test_ultra_m"

    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "upgrade@smartresume.dev", "password": "Password123!", "full_name": "Upgrader"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    # 1. Checkout Pro -> +50 credits (total 55 with 5 signup credits)
    wh_pro = await client.post(
        "/api/v1/billing/webhook",
        json={
            "id": "evt_upgrade_checkout_pro",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "customer": "cus_upg_1",
                    "subscription": "sub_upg_1",
                    "metadata": {"user_id": user_id, "plan_code": "pro_monthly"},
                }
            },
        },
    )
    assert wh_pro.status_code == 200
    s1 = await client.get("/api/v1/billing/summary")
    assert s1.json()["plan_code"] == "pro_monthly"
    assert s1.json()["credit_balance"] == 55

    # 2. Switch Pro -> Ultra in Stripe Portal / Dashboard -> updates plan AND grants +200 difference (total 255)
    wh_ultra = await client.post(
        "/api/v1/billing/webhook",
        json={
            "id": "evt_upgrade_to_ultra",
            "type": "customer.subscription.updated",
            "data": {
                "object": {
                    "id": "sub_upg_1",
                    "customer": "cus_upg_1",
                    "status": "active",
                    "cancel_at_period_end": False,
                    "items": {"data": [{"price": {"id": "price_test_ultra_m"}}]},
                }
            },
        },
    )
    assert wh_ultra.status_code == 200
    s2 = await client.get("/api/v1/billing/summary")
    assert s2.json()["plan_code"] == "power_monthly"
    assert s2.json()["credit_balance"] == 255

    # 3. Downgrade Ultra -> Pro then upgrade again in the same month -> 0 duplicate upgrade credits!
    await client.post(
        "/api/v1/billing/webhook",
        json={
            "id": "evt_downgrade_to_pro",
            "type": "customer.subscription.updated",
            "data": {
                "object": {
                    "id": "sub_upg_1",
                    "customer": "cus_upg_1",
                    "status": "active",
                    "items": {"data": [{"price": {"id": "price_test_pro_m"}}]},
                }
            },
        },
    )
    await client.post(
        "/api/v1/billing/webhook",
        json={
            "id": "evt_reupgrade_to_ultra",
            "type": "customer.subscription.updated",
            "data": {
                "object": {
                    "id": "sub_upg_1",
                    "customer": "cus_upg_1",
                    "status": "active",
                    "items": {"data": [{"price": {"id": "price_test_ultra_m"}}]},
                }
            },
        },
    )
    s3 = await client.get("/api/v1/billing/summary")
    assert s3.json()["plan_code"] == "power_monthly"
    assert s3.json()["credit_balance"] == 255
