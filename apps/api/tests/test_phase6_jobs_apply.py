"""Tests for Phase 6: job bookmarks, saved searches, honest Guided Apply, production Chrome Extension manifest."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from smartresume.api.deps import get_app_settings
from smartresume.config import Settings
from smartresume.db.session import DatabaseManager, get_db_session
from smartresume.main import create_app


def test_chrome_extension_manifest_is_valid_mv3_for_prod() -> None:
    manifest_path = Path(__file__).resolve().parents[2] / "extension" / "manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data["manifest_version"] == 3
    assert "https://smartresume.dev/*" in data["host_permissions"]
    assert any("myworkdayjobs.com" in h for h in data["host_permissions"])
    assert any("greenhouse.io" in h for h in data["host_permissions"])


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

        # Seed demo jobs & fetch matches
        await client.post("/api/v1/jobs/seed-demo")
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
