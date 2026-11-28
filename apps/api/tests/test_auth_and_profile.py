"""Integration tests for health, auth lifecycle, token rotation, and profile endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["app"] == "SmartResume"
    assert body["database"] == "ok"
    assert body["storage"] == "local"


@pytest.mark.asyncio
async def test_register_bootstraps_user_inbox_and_credits(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "Zen.Dev@Example.com",
            "password": "StrongPassword123!",
            "full_name": "Zen Nguyen",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["user"]["email"] == "zen.dev@example.com"
    assert data["user"]["full_name"] == "Zen Nguyen"
    assert data["user"]["inbox_alias"].endswith("@mail.smartresume.dev")
    assert data["access_token"]
    assert "sr_access" in resp.cookies
    assert "sr_refresh" in resp.cookies

    # Duplicate email must fail with 409
    dup = await client.post(
        "/api/v1/auth/register",
        json={"email": "zen.dev@example.com", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Profile should be bootstrapped with 5 signup bonus credits and free tier
    prof = await client.get("/api/v1/profile")
    assert prof.status_code == 200
    p = prof.json()
    assert p["full_name"] == "Zen Nguyen"
    assert p["credit_balance"] == 5
    assert p["plan_code"] == "free"


@pytest.mark.asyncio
async def test_login_refresh_rotation_and_logout(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "password": "MyPassword99!"},
    )
    client.cookies.clear()

    # Wrong password rejected
    bad = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad.status_code == 401

    # Valid login sets cookies + bearer token
    ok = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "MyPassword99!"},
    )
    assert ok.status_code == 200
    token = ok.json()["access_token"]
    old_refresh = ok.cookies.get("sr_refresh")
    assert old_refresh

    # Bearer header works without cookies
    me_bearer = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_bearer.status_code == 200
    assert me_bearer.json()["email"] == "alice@example.com"

    # Refresh rotates token and revokes the old refresh token
    refreshed = await client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200
    new_refresh = refreshed.cookies.get("sr_refresh")
    assert new_refresh and new_refresh != old_refresh

    # Reusing the revoked refresh token must fail
    client.cookies.set("sr_refresh", old_refresh)
    reused = await client.post("/api/v1/auth/refresh")
    assert reused.status_code == 401

    # Restore valid refresh, then logout revokes it
    client.cookies.set("sr_refresh", new_refresh)
    out = await client.post("/api/v1/auth/logout")
    assert out.status_code == 204

    client.cookies.set("sr_refresh", new_refresh)
    after_logout = await client.post("/api/v1/auth/refresh")
    assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_profile_update_persists(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "builder@example.com", "password": "BuildPassword1!"},
    )
    patch = await client.patch(
        "/api/v1/profile",
        json={
            "full_name": "Zen Builder",
            "location": "Vancouver, BC",
            "github_url": "https://github.com/zen",
            "domain_profile": "swe",
        },
    )
    assert patch.status_code == 200
    body = patch.json()
    assert body["full_name"] == "Zen Builder"
    assert body["location"] == "Vancouver, BC"
    assert body["github_url"] == "https://github.com/zen"
    assert body["domain_profile"] == "swe"

    me = await client.get("/api/v1/auth/me")
    assert me.json()["full_name"] == "Zen Builder"


@pytest.mark.asyncio
async def test_change_password_and_logout_all(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "sec@example.com", "password": "OldPassword123!", "full_name": "Old Name"},
    )
    assert reg.status_code == 201
    old_refresh = reg.cookies.get("sr_refresh")
    assert old_refresh

    # Wrong current password rejected
    bad = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "WrongPassword!", "new_password": "NewPassword456!"},
    )
    assert bad.status_code == 400

    # Valid password change rotates tokens and revokes previous refresh token
    changed = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "OldPassword123!", "new_password": "NewPassword456!"},
    )
    assert changed.status_code == 200
    new_refresh = changed.cookies.get("sr_refresh")
    assert new_refresh and new_refresh != old_refresh

    # Old refresh token must be revoked
    client.cookies.set("sr_refresh", old_refresh)
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401

    # Old password fails login, new password succeeds
    client.cookies.clear()
    assert (
        await client.post("/api/v1/auth/login", json={"email": "sec@example.com", "password": "OldPassword123!"})
    ).status_code == 401
    login_new = await client.post(
        "/api/v1/auth/login", json={"email": "sec@example.com", "password": "NewPassword456!"}
    )
    assert login_new.status_code == 200
    active_refresh = login_new.cookies.get("sr_refresh")
    assert active_refresh

    # Logout-all revokes all active sessions
    assert (await client.post("/api/v1/auth/logout-all")).status_code == 204
    client.cookies.set("sr_refresh", active_refresh)
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401
