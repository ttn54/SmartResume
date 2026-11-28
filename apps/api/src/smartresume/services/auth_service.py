"""Authentication service: Argon2id passwords, JWT access tokens, rotating refresh tokens."""

from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.config import Settings, settings
from smartresume.db.models import (
    CreditLedgerEntry,
    ExperienceGraph,
    RefreshToken,
    Subscription,
    User,
    UserCreditWallet,
    UserProfile,
    UserSearchPreferences,
)
from smartresume.domain.enums import CreditTxType, PlanCode

_PASSWORD_HASHER = PasswordHasher()
_SIGNUP_BONUS_CREDITS = 5


class AuthError(Exception):
    """Domain auth exception mapped to HTTP 401/409 by routers."""

    def __init__(self, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _make_inbox_alias(email: str, domain: str) -> str:
    local = email.split("@", 1)[0].lower()
    slug = re.sub(r"[^a-z0-9]+", "-", local).strip("-")[:24] or "user"
    suffix = secrets.token_hex(3)
    return f"{slug}-{suffix}@{domain}"


def hash_password(plain_password: str) -> str:
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _PASSWORD_HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(user: User, cfg: Settings | None = None) -> str:
    active = cfg or settings
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=active.jwt_access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, active.jwt_secret_key, algorithm=active.jwt_algorithm)


def decode_access_token(token: str, cfg: Settings | None = None) -> uuid.UUID:
    active = cfg or settings
    try:
        payload = jwt.decode(
            token,
            active.jwt_secret_key,
            algorithms=[active.jwt_algorithm],
        )
        if payload.get("type") != "access" or "sub" not in payload:
            raise AuthError("Invalid access token.")
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise AuthError("Invalid or expired access token.") from exc


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    cfg: Settings | None = None,
) -> None:
    active = cfg or settings
    cookie_kwargs: dict[str, object] = {
        "httponly": True,
        "secure": active.cookie_secure,
        "samesite": "lax",
        "path": "/",
    }
    if active.cookie_domain:
        cookie_kwargs["domain"] = active.cookie_domain

    response.set_cookie(
        key=active.access_cookie_name,
        value=access_token,
        max_age=active.jwt_access_token_expire_minutes * 60,
        **cookie_kwargs,
    )
    response.set_cookie(
        key=active.refresh_cookie_name,
        value=refresh_token,
        max_age=active.jwt_refresh_token_expire_days * 86400,
        **cookie_kwargs,
    )


def clear_auth_cookies(response: Response, cfg: Settings | None = None) -> None:
    active = cfg or settings
    domain = active.cookie_domain or None
    response.delete_cookie(active.access_cookie_name, path="/", domain=domain)
    response.delete_cookie(active.refresh_cookie_name, path="/", domain=domain)


class AuthService:
    """Handles registration, login, token rotation, and user bootstrapping."""

    def __init__(self, session: AsyncSession, cfg: Settings | None = None) -> None:
        self.session = session
        self.cfg = cfg or settings

    async def register(
        self,
        *,
        email: str,
        password: str,
        full_name: str = "",
    ) -> tuple[User, str, str]:
        normalized_email = email.strip().lower()
        existing = await self.session.execute(
            select(User).where(User.email == normalized_email)
        )
        if existing.scalar_one_or_none() is not None:
            raise AuthError("An account with this email already exists.", status_code=409)

        user = User(
            email=normalized_email,
            password_hash=hash_password(password),
            full_name=full_name.strip(),
            inbox_alias=_make_inbox_alias(normalized_email, self.cfg.inbox_domain),
        )
        self.session.add(user)
        await self.session.flush()

        # Bootstrap candidate profile, empty graph, preferences, free tier, and bonus credits
        self.session.add_all(
            [
                UserProfile(user_id=user.id, full_name=user.full_name),
                ExperienceGraph(user_id=user.id, graph_json={}),
                UserSearchPreferences(user_id=user.id),
                Subscription(user_id=user.id, plan_code=PlanCode.FREE.value, status="active"),
                UserCreditWallet(user_id=user.id, balance=_SIGNUP_BONUS_CREDITS),
                CreditLedgerEntry(
                    user_id=user.id,
                    delta=_SIGNUP_BONUS_CREDITS,
                    tx_type=CreditTxType.GRANT_SIGNUP_BONUS.value,
                    idempotency_key=f"signup-bonus:{user.id}",
                    note="Welcome bonus credits",
                ),
            ]
        )

        access_token = create_access_token(user, self.cfg)
        refresh_token = await self._issue_refresh_token(user.id)
        await self.session.commit()
        await self.session.refresh(user)
        return user, access_token, refresh_token

    async def login(self, *, email: str, password: str) -> tuple[User, str, str]:
        normalized_email = email.strip().lower()
        result = await self.session.execute(
            select(User).where(User.email == normalized_email)
        )
        user = result.scalar_one_or_none()
        if user is None or not user.password_hash or not verify_password(password, user.password_hash):
            raise AuthError("Invalid email or password.", status_code=401)
        if not user.is_active:
            raise AuthError("This account is disabled.", status_code=403)

        access_token = create_access_token(user, self.cfg)
        refresh_token = await self._issue_refresh_token(user.id)
        await self.session.commit()
        return user, access_token, refresh_token

    async def rotate_refresh_token(self, raw_refresh_token: str) -> tuple[User, str, str]:
        token_hash = _hash_token(raw_refresh_token)
        result = await self.session.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        stored = result.scalar_one_or_none()
        now = datetime.now(UTC)

        if stored is None or stored.revoked_at is not None:
            raise AuthError("Invalid or revoked refresh token.", status_code=401)

        expires_at = stored.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= now:
            raise AuthError("Refresh token has expired.", status_code=401)

        user_result = await self.session.execute(select(User).where(User.id == stored.user_id))
        user = user_result.scalar_one_or_none()
        if user is None or not user.is_active:
            raise AuthError("Account not available.", status_code=401)

        stored.revoked_at = now
        access_token = create_access_token(user, self.cfg)
        new_refresh = await self._issue_refresh_token(user.id)
        await self.session.commit()
        return user, access_token, new_refresh

    async def revoke_refresh_token(self, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        token_hash = _hash_token(raw_refresh_token)
        result = await self.session.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        stored = result.scalar_one_or_none()
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(UTC)
            await self.session.commit()

    async def revoke_all_refresh_tokens(self, user_id: uuid.UUID) -> int:
        result = await self.session.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
        )
        now = datetime.now(UTC)
        rows = list(result.scalars().all())
        for row in rows:
            row.revoked_at = now
        await self.session.commit()
        return len(rows)

    async def change_password(
        self,
        *,
        user: User,
        current_password: str,
        new_password: str,
    ) -> tuple[User, str, str]:
        if not user.password_hash or not verify_password(current_password, user.password_hash):
            raise AuthError("Current password is incorrect.", status_code=400)
        if current_password == new_password:
            raise AuthError("New password must be different from your current password.", status_code=400)

        user.password_hash = hash_password(new_password)

        # Revoke all previous refresh tokens so other devices must re-authenticate
        now = datetime.now(UTC)
        res = await self.session.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
            )
        )
        for row in res.scalars().all():
            row.revoked_at = now

        access_token = create_access_token(user, self.cfg)
        refresh_token = await self._issue_refresh_token(user.id)
        await self.session.commit()
        await self.session.refresh(user)
        return user, access_token, refresh_token

    async def _issue_refresh_token(self, user_id: uuid.UUID) -> str:
        raw = secrets.token_urlsafe(48)
        expires_at = datetime.now(UTC) + timedelta(days=self.cfg.jwt_refresh_token_expire_days)
        self.session.add(
            RefreshToken(
                user_id=user_id,
                token_hash=_hash_token(raw),
                expires_at=expires_at,
            )
        )
        return raw
