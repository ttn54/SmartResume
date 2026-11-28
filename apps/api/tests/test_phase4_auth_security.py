"""Tests for Phase 4: rate limiting (429), forgot/reset password, email verify, OAuth mock, extension tokens, GDPR export/delete."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from smartresume.api import rate_limit as rl_mod
from smartresume.api.v1 import auth as auth_router


@pytest.mark.asyncio
async def test_rate_limit_returns_429_with_retry_after(client: AsyncClient) -> None:
    rl_mod.reset_in_memory_rate_limits()
    # forgot-password limit is 10/min
    statuses = []
    for _ in range(12):
        r = await client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
        statuses.append((r.status_code, r.headers.get("retry-after")))
    assert statuses[0][0] == 200
    assert statuses[-1][0] == 429
    assert statuses[-1][1] is not None
    rl_mod.reset_in_memory_rate_limits()


@pytest.mark.asyncio
async def test_forgot_reset_password_and_email_verification(client: AsyncClient) -> None:
    rl_mod.reset_in_memory_rate_limits()
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "resetme@smartresume.dev", "password": "OldPassword1!", "full_name": "Reset User"},
    )
    assert reg.status_code == 201
    old_refresh = reg.cookies.get("sr_refresh")
    assert old_refresh

    # Email verification flow
    sv = await client.post("/api/v1/auth/send-verification")
    assert sv.status_code == 200
    vtok = sv.json()["dev_verify_token"]
    ver = await client.post("/api/v1/auth/verify-email", json={"token": vtok})
    assert ver.status_code == 200
    assert ver.json()["verified"] is True

    # Forgot + reset password revokes old refresh token & invalidates old password
    fp = await client.post("/api/v1/auth/forgot-password", json={"email": "resetme@smartresume.dev"})
    assert fp.status_code == 200
    rtok = fp.json()["dev_reset_token"]
    rp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": rtok, "new_password": "BrandNewPassword9!"},
    )
    assert rp.status_code == 200

    # Old refresh cookie must now be rejected
    client.cookies.set("sr_refresh", old_refresh)
    ref = await client.post("/api/v1/auth/refresh")
    assert ref.status_code == 401

    # Old password fails, new password succeeds
    bad = await client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@smartresume.dev", "password": "OldPassword1!"},
    )
    assert bad.status_code == 401
    good = await client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@smartresume.dev", "password": "BrandNewPassword9!"},
    )
    assert good.status_code == 200


@pytest.mark.asyncio
async def test_oauth_callback_extension_tokens_and_gdpr_export_delete(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    rl_mod.reset_in_memory_rate_limits()

    async def _fake_exchange(provider, code, redirect_uri, cfg):
        return ("google-sub-999", "oauthuser@smartresume.dev", "OAuth Candidate")

    monkeypatch.setattr(auth_router, "_exchange_oauth_profile", _fake_exchange)

    # Invalid OAuth state rejected with 400
    bad_state = await client.get("/api/v1/auth/oauth/google/callback?code=abc&state=wrong")
    assert bad_state.status_code == 400

    # Valid state creates account and sets auth cookies
    client.cookies.set("sr_oauth_state", "good-state-123")
    ok = await client.get(
        "/api/v1/auth/oauth/google/callback?code=abc&state=good-state-123",
        follow_redirects=False,
    )
    assert ok.status_code == 302
    assert ok.cookies.get("sr_access")

    # Extension API token creation, usage, and revocation
    tok_res = await client.post("/api/v1/auth/extension-token", json={"label": "Work Laptop"})
    assert tok_res.status_code == 201
    ext_token = tok_res.json()["token"]
    ext_id = tok_res.json()["id"]
    assert ext_token.startswith("sr_ext_")

    # Clear cookies and authenticate solely with extension bearer token
    saved_access = ok.cookies.get("sr_access")
    client.cookies.clear()
    prof_ext = await client.get("/api/v1/profile", headers={"Authorization": f"Bearer {ext_token}"})
    assert prof_ext.status_code == 200
    assert prof_ext.json()["full_name"] == "OAuth Candidate"

    # Revoke extension token -> immediately 401
    rev = await client.delete(
        f"/api/v1/auth/extension-tokens/{ext_id}",
        headers={"Authorization": f"Bearer {saved_access}"},
    )
    assert rev.status_code == 204
    prof_dead = await client.get("/api/v1/profile", headers={"Authorization": f"Bearer {ext_token}"})
    assert prof_dead.status_code == 401

    # GDPR Export & Delete Account
    exp = await client.get("/api/v1/account/export", headers={"Authorization": f"Bearer {saved_access}"})
    assert exp.status_code == 200
    assert exp.json()["account"]["email"] == "oauthuser@smartresume.dev"

    deleted = await client.request(
        "DELETE",
        "/api/v1/account",
        json={"confirm_text": "DELETE"},
        headers={"Authorization": f"Bearer {saved_access}"},
    )
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    # Subsequent calls with old JWT return 401
    after = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {saved_access}"})
    assert after.status_code == 401
