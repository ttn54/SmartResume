"""Tests for Phase 7: AI Reply Assistant triage + Kanban auto-sync and kit-linked Interview Coach v2."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from smartresume.api.deps import get_app_settings
from smartresume.config import Settings
from smartresume.db.session import DatabaseManager, get_db_session
from smartresume.main import create_app


@pytest.mark.asyncio
async def test_phase7_ai_reply_assistant_triage_kanban_sync_and_kit_linked_interview(
    db_manager: DatabaseManager,
    test_settings: Settings,
) -> None:
    app = create_app(test_settings)
    app.dependency_overrides[get_app_settings] = lambda: test_settings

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

        # Removed alias webhook routes return 404
        old_wh = await client.post("/api/v1/inbox/webhook/inbound", json={})
        assert old_wh.status_code == 404

        # Seed demo job so Stripe application exists for Kanban auto-sync
        await client.post("/api/v1/jobs/seed-demo")
        await client.get("/api/v1/jobs")

        # 1-box raw email paste auto-extracts From/Subject, classifies interview, updates Kanban, drafts AI reply
        triage = await client.post(
            "/api/v1/inbox/triage",
            json={
                "body": (
                    "From: Sarah Chen <recruiting@stripe.com>\n"
                    "Subject: Interview Invitation - Backend Software Engineer at Stripe\n\n"
                    "Hi Morgan, we would love to schedule a technical interview next week!"
                ),
                "tone": "enthusiastic",
                "instruction": "Available Thu 2-4pm PT",
            },
        )
        assert triage.status_code == 201
        body = triage.json()
        assert body["sender"] == "Sarah Chen <recruiting@stripe.com>"
        assert body["subject"] == "Interview Invitation - Backend Software Engineer at Stripe"
        assert body["classification"] == "INTERVIEW_INVITE"
        assert body["kanban_updated_to"] == "INTERVIEW"
        assert body["linked_company"] == "Stripe"
        assert "Thank you" in body["draft_reply"]
        assert "\u2014" not in body["draft_reply"]

        # GET /api/v1/inbox returns clean list without alias or webhook clutter
        inbox_res = await client.get("/api/v1/inbox")
        assert inbox_res.status_code == 200
        inbox_json = inbox_res.json()
        assert "inbox_alias" not in inbox_json
        assert "webhook_configured" not in inbox_json
        assert len(inbox_json["messages"]) == 1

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
