"""Tests for Phase 0 (production safety, JWT validation, refresh grace) and Phase 1 (clean CV replace, reset, editor)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from smartresume.config import Settings


def test_production_requires_explicit_jwt_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(app_env="production", jwt_secret_key="")
    with pytest.raises(ValidationError):
        Settings(app_env="production", jwt_secret_key="change-me-to-a-64-char-random-hex-secret-in-production")
    with pytest.raises(ValidationError):
        Settings(app_env="production", jwt_secret_key="short-secret")

    ok = Settings(app_env="production", jwt_secret_key="a" * 64)
    assert len(ok.jwt_secret_key) == 64


@pytest.mark.asyncio
async def test_multi_tab_refresh_grace_window_and_logout_revocation(
    db_manager, test_settings: Settings
) -> None:
    from smartresume.services.auth_service import AuthError, AuthService

    grace_cfg = test_settings.model_copy(update={"jwt_refresh_grace_seconds": 15})
    async with db_manager.session_factory() as session:
        svc = AuthService(session, grace_cfg)
        _user, _access, initial_refresh = await svc.register(
            email="multitab@smartresume.dev",
            password="Password123!",
            full_name="Multi Tab",
        )

        # Tab 1 rotates refresh token
        _u1, _a1, r1_refresh = await svc.rotate_refresh_token(initial_refresh)
        assert r1_refresh != initial_refresh

        # Tab 2 sends the just-rotated token within 15s grace window -> succeeds
        _u2, _a2, r2_refresh = await svc.rotate_refresh_token(initial_refresh)
        assert r2_refresh

        # Explicit logout revokes token without grace window -> must fail immediately
        await svc.revoke_refresh_token(r2_refresh)
        with pytest.raises(AuthError):
            await svc.rotate_refresh_token(r2_refresh)


@pytest.mark.asyncio
async def test_clean_cv_replace_reset_and_manual_editor(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "replace@smartresume.dev", "password": "Password123!", "full_name": "Alex Rivera"},
    )
    assert reg.status_code == 201

    # Seed CV A (Software Engineer)
    cv_a = (
        b"Alex Rivera\n"
        b"alex@example.com | (555) 111-2222 | Seattle, WA\n"
        b"TECHNICAL SKILLS\n"
        b"Python, FastAPI, PostgreSQL, Kubernetes, Docker\n"
        b"PROJECTS\n"
        b"CloudMesh Engine | 2025\n"
        b"- Built distributed Python microservices with Kubernetes and Docker.\n"
    )
    up_a = await client.post(
        "/api/v1/experience-graph/upload-cv",
        files={"file": ("swe_resume.txt", cv_a, "text/plain")},
    )
    assert up_a.status_code == 200
    skills_a = {s["name"].lower() for s in up_a.json()["skills"]}
    assert "python" in skills_a or "kubernetes" in skills_a

    # Upload CV B (Retail Operations) — must cleanly replace CV A with zero stale IT skills/projects
    cv_b = (
        b"Jordan Lee\n"
        b"jordan@example.com | (555) 999-8888 | Vancouver, BC\n"
        b"SKILLS\n"
        b"Inventory Management, Order Fulfillment, Customer Service, POS Systems, Merchandising\n"
        b"EXPERIENCE\n"
        b"Sales Associate - Sporting Goods Co. | 2024 - Present\n"
        b"- Delivered customer service, maintained inventory accuracy, and executed floor sets.\n"
    )
    up_b = await client.post(
        "/api/v1/experience-graph/upload-cv",
        files={"file": ("retail_resume.txt", cv_b, "text/plain")},
    )
    assert up_b.status_code == 200
    body_b = up_b.json()
    skills_b = {s["name"].lower() for s in body_b["skills"]}
    assert "kubernetes" not in skills_b
    assert "fastapi" not in skills_b
    assert all(p["name"] != "CloudMesh Engine" for p in body_b["projects"])

    # Profile contact info should refresh to Jordan Lee's contact
    prof = await client.get("/api/v1/profile")
    assert prof.status_code == 200
    assert prof.json()["phone"] == "(555) 999-8888"

    # Manual editor PUT /api/v1/experience-graph persists changes
    body_b["skills"].append({"name": "Loss Prevention", "category": "Operations & Retail", "source": "manual"})
    put = await client.put("/api/v1/experience-graph", json=body_b)
    assert put.status_code == 200
    assert any(s["name"] == "Loss Prevention" for s in put.json()["skills"])

    # DELETE /api/v1/experience-graph resets completely
    deleted = await client.delete("/api/v1/experience-graph")
    assert deleted.status_code == 200
    assert deleted.json()["reset"] is True
    assert deleted.json()["graph"]["skills"] == []
    assert deleted.json()["graph"]["projects"] == []
