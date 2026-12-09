"""Tests for Phase 6: job bookmarks, saved searches, Guided Apply, manual tracking, and Free+Pro pricing."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from smartresume.api.deps import get_app_settings
from smartresume.config import Settings
from smartresume.db.session import DatabaseManager, get_db_session
from smartresume.main import create_app
from smartresume.services.matching_service import JobCatalogService


@pytest.mark.asyncio
async def test_phase6_bookmarks_saved_searches_and_guided_apply(
    db_manager: DatabaseManager,
    test_settings: Settings,
) -> None:
    prod_cfg = test_settings.model_copy(
        update={"app_env": "production", "jwt_secret_key": "q" * 64}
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
            json={"email": "phase6@smartresume.dev", "password": "Password123!", "full_name": "Sam"},
        )
        assert reg.status_code == 201

        # Non-admin users cannot seed or delete shared demo jobs in production
        forbidden_seed = await client.post("/api/v1/jobs/seed-demo")
        assert forbidden_seed.status_code == 403
        forbidden_del = await client.delete("/api/v1/jobs/demo")
        assert forbidden_del.status_code == 403

        # Seed demo catalog directly (simulating admin/worker sync) & fetch matches
        async with db_manager.session_factory() as seed_session:
            await JobCatalogService(seed_session).seed_realistic_demo_jobs()
        jobs_res = await client.get("/api/v1/jobs")
        assert jobs_res.status_code == 200
        jobs = jobs_res.json()
        assert len(jobs) >= 1
        first = jobs[0]
        match_id = first["match_id"]
        job_id = first["job_id"]

        # Bookmark toggle + bookmarked_only filter
        bm = await client.post(f"/api/v1/jobs/{match_id}/bookmark")
        assert bm.status_code == 200
        assert bm.json()["is_bookmarked"] is True

        bm_list = await client.get("/api/v1/jobs?bookmarked_only=true")
        assert len(bm_list.json()) == 1
        assert bm_list.json()[0]["match_id"] == match_id

        # Saved Searches CRUD
        ss = await client.post(
            "/api/v1/jobs/saved-searches",
            json={"name": "Vancouver Retail", "query": "Retail Operations", "location": "Vancouver, BC", "notify_daily": True},
        )
        assert ss.status_code == 201
        sid = ss.json()["id"]
        assert len((await client.get("/api/v1/jobs/saved-searches")).json()) == 1
        assert (await client.delete(f"/api/v1/jobs/saved-searches/{sid}")).status_code == 204

        # Queue for review -> in production, approve_and_submit MUST NOT fabricate external ATS receipt
        q = await client.post(f"/api/v1/jobs/{job_id}/queue", json={"template_name": "latex_swe"})
        assert q.status_code == 200
        ap = await client.post(f"/api/v1/review-queue/{match_id}/approve", json={})
        assert ap.status_code == 200
        assert ap.json()["status"] == "NEEDS_USER_ACTION"
        assert ap.json()["credit_refunded"] is True

        # Transparent mark-applied records SUBMITTED via guided_apply + returns kit_id & CSV export
        ma = await client.post(
            f"/api/v1/review-queue/{match_id}/mark-applied",
            json={"notes": "Applied via company portal with tailored packet"},
        )
        assert ma.status_code == 200
        assert ma.json()["tier"] == "guided_apply"

        apps = await client.get("/api/v1/applications")
        assert apps.status_code == 200
        target_app = next(a for a in apps.json() if a["match_id"] == match_id)
        assert target_app["kit_id"] is not None
        assert target_app["notes"] == "Applied via company portal with tailored packet"

        csv_res = await client.get("/api/v1/applications/export.csv")
        assert csv_res.status_code == 200
        assert "Company,Role,Location" in csv_res.text

        # Manual external application creation + kit-linked tracking + follow-up set & clear
        manual = await client.post(
            "/api/v1/applications",
            json={
                "company": "Linear",
                "role": "Software Engineer Intern",
                "location": "Remote",
                "apply_url": "https://linear.app/careers/swe-intern",
                "status": "SUBMITTED",
            },
        )
        assert manual.status_code == 201
        manual_mid = manual.json()["match_id"]
        assert manual.json()["status"] == "SUBMITTED"

        # Submitting same URL again updates idempotently without unique-constraint error
        manual_dup = await client.post(
            "/api/v1/applications",
            json={
                "company": "Linear",
                "role": "Software Engineer Intern",
                "apply_url": "https://linear.app/careers/swe-intern",
                "status": "INTERVIEW",
                "notes": "Phone screen scheduled",
            },
        )
        assert manual_dup.status_code == 201
        assert manual_dup.json()["match_id"] == manual_mid
        assert manual_dup.json()["status"] == "INTERVIEW"

        # Set and then cleanly clear next_followup_at
        set_fu = await client.patch(
            f"/api/v1/applications/{manual_mid}",
            json={"next_followup_at": "2026-12-15T12:00:00Z"},
        )
        assert set_fu.status_code == 200
        assert set_fu.json()["next_followup_at"] is not None

        clear_fu = await client.patch(
            f"/api/v1/applications/{manual_mid}",
            json={"next_followup_at": None, "clear_followup": True},
        )
        assert clear_fu.status_code == 200
        assert clear_fu.json()["next_followup_at"] is None

        # Public pricing catalog cleanly exposes Free + Pro only
        plans_res = await client.get("/api/v1/pricing")
        assert plans_res.status_code == 200
        plan_codes = [p["code"] for p in plans_res.json()["plans"]]
        assert plan_codes == ["free", "pro_monthly"]
