"""Tests for Phase 7: HMAC inbound email webhook + AI draft reply + Kanban sync, kit-linked Interview Coach v2 & Thank-You email."""

from __future__ import annotations

import hashlib
import hmac
import json

import pytest
from httpx import ASGITransport, AsyncClient

from smartresume.api.deps import get_app_settings
from smartresume.config import Settings
from smartresume.db.session import DatabaseManager, get_db_session
from smartresume.main import create_app


@pytest.mark.asyncio
async def test_phase7_inbound_hmac_webhook_and_kit_linked_interview(
    db_manager: DatabaseManager,
    test_settings: Settings,
) -> None:
    secret = "inbound_hmac_secret_987654321"
    cfg = test_settings.model_copy(update={"inbound_email_webhook_secret": secret})
    app = create_app(cfg)
    app.dependency_overrides[get_app_settings] = lambda: cfg

    async def _override_session():
        async with db_manager.session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "phase7@smartresume.dev", "password": "Password123!", "full_name": "Morgan Reid"},
        )
        assert reg.status_code == 201
        alias = reg.json()["user"]["inbox_alias"]

        # Seed demo job so Stripe application exists for Kanban auto-sync
        await client.post("/api/v1/jobs/seed-demo")
        await client.get("/api/v1/jobs")

        payload = {
            "to": alias,
            "from": "recruiting@stripe.com",
            "subject": "Interview Invitation — Backend Software Engineer at Stripe",
            "text": "Hi Morgan, we would love to schedule a technical interview next week!",
        }
        raw = json.dumps(payload).encode("utf-8")

        # Invalid HMAC rejected with 401
        bad = await client.post(
            "/api/v1/inbox/webhook/inbound",
            content=raw,
            headers={"X-SmartResume-Webhook-Secret": "wrong_sig"},
        )
        assert bad.status_code == 401

        # Valid HMAC classifies interview, updates Kanban, and creates AI reply draft
        sig = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
        ok = await client.post(
            "/api/v1/inbox/webhook/inbound",
            content=raw,
            headers={"X-SmartResume-Webhook-Secret": f"sha256={sig}"},
        )
        assert ok.status_code == 200
        body = ok.json()
        assert body["classification"] == "INTERVIEW_INVITE"
        assert body["kanban_updated_to"] == "INTERVIEW"
        assert "Thank you" in body["draft_reply"]

        # Create a tailored kit and start a kit-linked mock interview + generate thank-you email
        kit = await client.post(
            "/api/v1/kits/tailor",
            json={
                "role": "Operations Specialist",
                "company": "Northstar Retail",
                "job_description": "Manage inventory accuracy, order fulfillment, replenishment, and customer service.",
            },
        )
        assert kit.status_code == 201
        kit_id = kit.json()["id"]

        iv = await client.post(
            "/api/v1/interviews/start",
            json={"role": "Placeholder", "company": "Placeholder", "kit_id": kit_id},
        )
        assert iv.status_code == 201
        assert iv.json()["company"] == "Northstar Retail"
        assert iv.json()["target_role"] == "Operations Specialist"
        sid = iv.json()["id"]

        ty = await client.post(
            f"/api/v1/interviews/{sid}/thank-you",
            json={"interviewer_name": "Sarah"},
        )
        assert ty.status_code == 200
        assert "Northstar Retail" in ty.json()["body"]
        assert "Sarah" in ty.json()["body"]
