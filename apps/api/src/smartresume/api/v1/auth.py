"""Authentication, OAuth2, Password Reset, Extension API Tokens & GDPR Account Lifecycle."""

from __future__ import annotations

import json
import secrets
import uuid
from typing import Literal
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.api.deps import get_app_settings, get_current_user, get_storage
from smartresume.api.rate_limit import rate_limit
from smartresume.config import Settings
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.domain.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from smartresume.integrations.mailer import is_email_configured
from smartresume.integrations.storage import StorageBackend
from smartresume.services.auth_service import (
    AuthError,
    AuthService,
    clear_auth_cookies,
    set_auth_cookies,
    verify_password,
)

router = APIRouter(tags=["auth"])


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)


class ExtensionTokenCreateRequest(BaseModel):
    label: str = Field(default="Chrome Extension", max_length=120)


class DeleteAccountRequest(BaseModel):
    confirm_text: str = Field(default="")
    password: str = Field(default="")


async def _exchange_oauth_profile(
    provider: Literal["google", "github"],
    code: str,
    redirect_uri: str,
    cfg: Settings,
) -> tuple[str, str, str]:
    """Exchange OAuth authorization code for (provider_account_id, email, full_name)."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        if provider == "google":
            tok = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": cfg.google_client_id,
                    "client_secret": cfg.google_client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            tok.raise_for_status()
            access = tok.json()["access_token"]
            info = await client.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {access}"},
            )
            info.raise_for_status()
            data = info.json()
            return str(data["sub"]), str(data.get("email") or ""), str(data.get("name") or "")

        tok = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "code": code,
                "client_id": cfg.github_client_id,
                "client_secret": cfg.github_client_secret,
                "redirect_uri": redirect_uri,
            },
        )
        tok.raise_for_status()
        access = tok.json()["access_token"]
        headers = {"Authorization": f"Bearer {access}", "Accept": "application/vnd.github+json"}
        info = await client.get("https://api.github.com/user", headers=headers)
        info.raise_for_status()
        u = info.json()
        email = str(u.get("email") or "")
        if not email:
            emails_res = await client.get("https://api.github.com/user/emails", headers=headers)
            if emails_res.status_code == 200:
                primary = next((e for e in emails_res.json() if e.get("primary") and e.get("verified")), None)
                if primary:
                    email = str(primary.get("email") or "")
        return str(u["id"]), email, str(u.get("name") or u.get("login") or "")


@router.post(
    "/auth/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("auth_register", limit=30, window_seconds=60))],
)
async def register(
    payload: RegisterRequest,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> AuthResponse:
    service = AuthService(session, cfg)
    try:
        user, access_token, refresh_token = await service.register(
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    set_auth_cookies(response, access_token=access_token, refresh_token=refresh_token, cfg=cfg)
    return AuthResponse(user=UserResponse.model_validate(user), access_token=access_token)


@router.post(
    "/auth/login",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit("auth_login", limit=40, window_seconds=60))],
)
async def login(
    payload: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> AuthResponse:
    service = AuthService(session, cfg)
    try:
        user, access_token, refresh_token = await service.login(
            email=payload.email,
            password=payload.password,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    set_auth_cookies(response, access_token=access_token, refresh_token=refresh_token, cfg=cfg)
    return AuthResponse(user=UserResponse.model_validate(user), access_token=access_token)


@router.post("/auth/refresh", response_model=AuthResponse)
async def refresh_session(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> AuthResponse:
    raw_refresh = request.cookies.get(cfg.refresh_cookie_name)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token cookie.",
        )
    service = AuthService(session, cfg)
    try:
        user, access_token, new_refresh = await service.rotate_refresh_token(raw_refresh)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    set_auth_cookies(response, access_token=access_token, refresh_token=new_refresh, cfg=cfg)
    return AuthResponse(user=UserResponse.model_validate(user), access_token=access_token)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> None:
    raw_refresh = request.cookies.get(cfg.refresh_cookie_name)
    service = AuthService(session, cfg)
    await service.revoke_refresh_token(raw_refresh)
    clear_auth_cookies(response, cfg)


@router.get("/auth/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post("/auth/change-password", response_model=AuthResponse)
async def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> AuthResponse:
    service = AuthService(session, cfg)
    try:
        user, access_token, refresh_token = await service.change_password(
            user=current_user,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    set_auth_cookies(response, access_token=access_token, refresh_token=refresh_token, cfg=cfg)
    return AuthResponse(user=UserResponse.model_validate(user), access_token=access_token)


@router.post("/auth/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(
    response: Response,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> None:
    service = AuthService(session, cfg)
    await service.revoke_all_refresh_tokens(current_user.id)
    clear_auth_cookies(response, cfg)


# ── Password Reset & Email Verification ──────────────────────────────────────


@router.post(
    "/auth/forgot-password",
    dependencies=[Depends(rate_limit("auth_forgot", limit=10, window_seconds=60))],
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    if cfg.app_env == "production" and not is_email_configured(cfg):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Password reset email delivery is not configured on this server yet "
                "(configure RESEND_API_KEY or SMTP_HOST in .env)."
            ),
        )
    raw, mail_info = await AuthService(session, cfg).create_password_reset(str(payload.email))
    if mail_info.get("provider") == "error":
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to deliver password reset email via the configured mail provider. Please check mail settings or try again.",
        )
    resp: dict[str, object] = {
        "sent": True,
        "delivered": bool(mail_info.get("delivered", False)),
        "message": "If an account with that email exists, a password reset link has been sent.",
    }
    if cfg.app_env == "test" and raw:
        resp["dev_reset_token"] = raw
        resp["mail_provider"] = mail_info.get("provider")
    elif cfg.app_env == "development" and raw and mail_info.get("provider") == "dev_log":
        resp["dev_reset_url"] = f"{cfg.app_base_url.rstrip('/')}/reset-password?token={raw}"
        resp["message"] = "Local dev mode (no SMTP/Resend key set): use the direct reset link below."
    return resp


@router.post("/auth/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    try:
        await AuthService(session, cfg).reset_password(
            raw_token=payload.token, new_password=payload.new_password
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return {"reset": True, "message": "Password updated. You can now sign in with your new password."}


@router.post("/auth/send-verification")
async def send_verification(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    if cfg.app_env == "production" and not is_email_configured(cfg):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email delivery is not configured on this server yet (set RESEND_API_KEY or SMTP_HOST).",
        )
    raw, mail_info = await AuthService(session, cfg).send_email_verification(current_user)
    if mail_info.get("provider") == "error":
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to deliver verification email via the configured mail provider.",
        )
    resp: dict[str, object] = {
        "sent": True,
        "delivered": bool(mail_info.get("delivered", False)),
        "provider": mail_info.get("provider"),
    }
    if cfg.app_env == "test":
        resp["dev_verify_token"] = raw
    return resp


@router.post("/auth/verify-email")
async def verify_email(
    payload: VerifyEmailRequest,
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    try:
        user = await AuthService(session, cfg).verify_email(payload.token)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return {"verified": True, "email": user.email}


# ── OAuth2 (Google & GitHub) ─────────────────────────────────────────────────


@router.get("/auth/oauth/providers")
async def oauth_providers(cfg: Settings = Depends(get_app_settings)) -> dict:
    return {
        "google": bool(cfg.google_client_id and cfg.google_client_secret),
        "github": bool(cfg.github_client_id and cfg.github_client_secret),
    }


@router.get("/auth/oauth/{provider}/start")
async def oauth_start(
    provider: Literal["google", "github"],
    cfg: Settings = Depends(get_app_settings),
) -> RedirectResponse:
    state = secrets.token_urlsafe(24)
    redirect_uri = f"{cfg.api_base_url.rstrip('/')}/api/v1/auth/oauth/{provider}/callback"

    if provider == "google":
        if not cfg.google_client_id or not cfg.google_client_secret:
            raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Google OAuth is not configured.")
        params = urlencode(
            {
                "client_id": cfg.google_client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "prompt": "select_account",
            }
        )
        url = f"https://accounts.google.com/o/oauth2/v2/auth?{params}"
    else:
        if not cfg.github_client_id or not cfg.github_client_secret:
            raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="GitHub OAuth is not configured.")
        params = urlencode(
            {
                "client_id": cfg.github_client_id,
                "redirect_uri": redirect_uri,
                "scope": "read:user user:email",
                "state": state,
            }
        )
        url = f"https://github.com/login/oauth/authorize?{params}"

    resp = RedirectResponse(url=url, status_code=status.HTTP_302_FOUND)
    resp.set_cookie(
        key="sr_oauth_state",
        value=state,
        max_age=600,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite="lax",
        path="/",
    )
    return resp


@router.get("/auth/oauth/{provider}/callback")
async def oauth_callback(
    provider: Literal["google", "github"],
    request: Request,
    code: str = Query(..., min_length=1),
    state: str = Query(..., min_length=1),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> RedirectResponse:
    expected_state = request.cookies.get("sr_oauth_state", "")
    if not expected_state or not secrets.compare_digest(expected_state, state):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OAuth state parameter.")

    redirect_uri = f"{cfg.api_base_url.rstrip('/')}/api/v1/auth/oauth/{provider}/callback"
    try:
        provider_account_id, email, full_name = await _exchange_oauth_profile(
            provider, code, redirect_uri, cfg
        )
        _user, access_token, refresh_token = await AuthService(session, cfg).oauth_login_or_register(
            provider=provider,
            provider_account_id=provider_account_id,
            email=email,
            full_name=full_name,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"OAuth exchange failed: {exc}") from exc

    redirect = RedirectResponse(url=f"{cfg.app_base_url.rstrip('/')}/app", status_code=status.HTTP_302_FOUND)
    set_auth_cookies(redirect, access_token=access_token, refresh_token=refresh_token, cfg=cfg)
    redirect.delete_cookie("sr_oauth_state", path="/")
    return redirect


# ── Chrome Extension Personal API Tokens ─────────────────────────────────────


@router.post("/auth/extension-token", status_code=status.HTTP_201_CREATED)
async def create_extension_token(
    payload: ExtensionTokenCreateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    if cfg.app_env == "production":
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Browser extension API tokens have been retired.",
        )
    return await AuthService(session, cfg).create_extension_token(current_user.id, payload.label)


@router.get("/auth/extension-tokens")
async def list_extension_tokens(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> list[dict]:
    return await AuthService(session, cfg).list_extension_tokens(current_user.id)


@router.delete("/auth/extension-tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_extension_token(
    token_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> None:
    revoked = await AuthService(session, cfg).revoke_extension_token(current_user.id, token_id)
    if not revoked:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Extension token not found.")


# ── GDPR Export & Account Deletion ───────────────────────────────────────────


@router.get("/account/export")
async def export_account_data(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> Response:
    payload = await AuthService(session, cfg).export_user_data(current_user)
    raw = json.dumps(payload, indent=2).encode("utf-8")
    return Response(
        content=raw,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="smartresume_data_export.json"'},
    )


@router.delete("/account")
async def delete_account(
    payload: DeleteAccountRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    confirmed = payload.confirm_text.strip().upper() == "DELETE"
    pw_ok = bool(
        payload.password
        and current_user.password_hash
        and verify_password(payload.password, current_user.password_hash)
    )
    if not (confirmed or pw_ok):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Please confirm account deletion by typing "DELETE" or entering your password.',
        )

    await AuthService(session, cfg).delete_user_account(current_user, storage)
    clear_auth_cookies(response, cfg)
    return {"deleted": True}
