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
    AnswerLibraryEntry,
    ApplicationKit,
    AuthToken,
    CreditLedgerEntry,
    ExperienceGraph,
    InboundEmail,
    InterviewSession,
    OAuthAccount,
    RefreshToken,
    Subscription,
    User,
    UserCreditWallet,
    UserJobMatch,
    UserProfile,
    UserSearchPreferences,
)
from smartresume.domain.enums import CreditTxType, PlanCode
from smartresume.integrations.mailer import (
    build_reset_password_html,
    build_verify_email_html,
    send_email,
)
from smartresume.integrations.storage import StorageBackend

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

        is_admin = normalized_email in self.cfg.admin_email_set
        initial_plan = PlanCode.POWER_MONTHLY.value if is_admin else PlanCode.FREE.value
        initial_credits = 9999 if is_admin else _SIGNUP_BONUS_CREDITS

        user = User(
            email=normalized_email,
            password_hash=hash_password(password),
            full_name=full_name.strip(),
            inbox_alias=_make_inbox_alias(normalized_email, self.cfg.inbox_domain),
            email_verified=is_admin,
        )
        self.session.add(user)
        await self.session.flush()

        # Bootstrap candidate profile, empty graph, preferences, tier, and welcome credits
        self.session.add_all(
            [
                UserProfile(user_id=user.id, full_name=user.full_name),
                ExperienceGraph(user_id=user.id, graph_json={}),
                UserSearchPreferences(user_id=user.id),
                Subscription(user_id=user.id, plan_code=initial_plan, status="active"),
                UserCreditWallet(user_id=user.id, balance=initial_credits),
                CreditLedgerEntry(
                    user_id=user.id,
                    delta=initial_credits,
                    tx_type=CreditTxType.GRANT_SIGNUP_BONUS.value,
                    idempotency_key=f"signup-bonus:{user.id}",
                    note="Admin Power account credits" if is_admin else "Welcome bonus credits",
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

        if stored is None:
            raise AuthError("Invalid or revoked refresh token.", status_code=401)

        in_rotation_grace = False
        if stored.revoked_at is not None:
            rotated_at = stored.rotated_at
            if rotated_at is not None:
                if rotated_at.tzinfo is None:
                    rotated_at = rotated_at.replace(tzinfo=UTC)
                grace = timedelta(seconds=self.cfg.jwt_refresh_grace_seconds)
                if now - rotated_at <= grace:
                    in_rotation_grace = True
            if not in_rotation_grace:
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

        if not in_rotation_grace:
            stored.revoked_at = now
            stored.rotated_at = now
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

    # ── Password Reset & Email Verification ──────────────────────────────────

    async def create_password_reset(self, email: str) -> tuple[str | None, dict[str, object]]:
        normalized = email.strip().lower()
        res = await self.session.execute(select(User).where(User.email == normalized))
        user = res.scalar_one_or_none()
        if user is None or not user.is_active:
            return None, {"delivered": False, "provider": "none"}

        raw = secrets.token_urlsafe(32)
        self.session.add(
            AuthToken(
                user_id=user.id,
                purpose="password_reset",
                token_hash=_hash_token(raw),
                expires_at=datetime.now(UTC) + timedelta(minutes=30),
            )
        )
        await self.session.commit()
        reset_url = f"{self.cfg.app_base_url.rstrip('/')}/reset-password?token={raw}"
        mail_info = await send_email(
            self.cfg,
            to_email=user.email,
            subject="Reset your SmartResume password",
            html_body=build_reset_password_html(reset_url, user.full_name),
            text_body=f"Reset your SmartResume password: {reset_url}",
        )
        return raw, mail_info

    async def reset_password(self, *, raw_token: str, new_password: str) -> User:
        token_hash = _hash_token(raw_token.strip())
        res = await self.session.execute(
            select(AuthToken).where(
                AuthToken.token_hash == token_hash,
                AuthToken.purpose == "password_reset",
            )
        )
        tok = res.scalar_one_or_none()
        now = datetime.now(UTC)
        if tok is None or tok.used_at is not None or tok.revoked_at is not None:
            raise AuthError("Invalid or already-used reset link.", status_code=400)
        exp = tok.expires_at
        if exp is not None:
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=UTC)
            if exp <= now:
                raise AuthError("Reset link has expired. Request a new one.", status_code=400)

        u_res = await self.session.execute(select(User).where(User.id == tok.user_id))
        user = u_res.scalar_one_or_none()
        if user is None:
            raise AuthError("User not found.", status_code=404)

        user.password_hash = hash_password(new_password)
        tok.used_at = now
        # Revoke all existing refresh tokens so compromised sessions die immediately
        rt_res = await self.session.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
            )
        )
        for row in rt_res.scalars().all():
            row.revoked_at = now
        await self.session.commit()
        return user

    async def send_email_verification(self, user: User) -> tuple[str, dict[str, object]]:
        raw = secrets.token_urlsafe(32)
        self.session.add(
            AuthToken(
                user_id=user.id,
                purpose="email_verify",
                token_hash=_hash_token(raw),
                expires_at=datetime.now(UTC) + timedelta(hours=24),
            )
        )
        await self.session.commit()
        verify_url = f"{self.cfg.app_base_url.rstrip('/')}/app/settings?verify_token={raw}"
        mail_info = await send_email(
            self.cfg,
            to_email=user.email,
            subject="Verify your SmartResume email",
            html_body=build_verify_email_html(verify_url, user.full_name),
            text_body=f"Verify your SmartResume email: {verify_url}",
        )
        return raw, mail_info

    async def verify_email(self, raw_token: str) -> User:
        token_hash = _hash_token(raw_token.strip())
        res = await self.session.execute(
            select(AuthToken).where(
                AuthToken.token_hash == token_hash,
                AuthToken.purpose == "email_verify",
            )
        )
        tok = res.scalar_one_or_none()
        now = datetime.now(UTC)
        if tok is None or tok.used_at is not None or tok.revoked_at is not None:
            raise AuthError("Invalid or used verification token.", status_code=400)
        exp = tok.expires_at
        if exp is not None:
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=UTC)
            if exp <= now:
                raise AuthError("Verification link has expired.", status_code=400)

        u_res = await self.session.execute(select(User).where(User.id == tok.user_id))
        user = u_res.scalar_one_or_none()
        if user is None:
            raise AuthError("User not found.", status_code=404)
        user.email_verified = True
        tok.used_at = now
        await self.session.commit()
        return user

    # ── OAuth2 (Google / GitHub) ─────────────────────────────────────────────

    async def oauth_login_or_register(
        self,
        *,
        provider: str,
        provider_account_id: str,
        email: str,
        full_name: str = "",
    ) -> tuple[User, str, str]:
        normalized_email = email.strip().lower()
        if not normalized_email:
            raise AuthError("OAuth provider did not supply a verified email address.", status_code=400)

        oa_res = await self.session.execute(
            select(OAuthAccount).where(
                OAuthAccount.provider == provider,
                OAuthAccount.provider_account_id == provider_account_id,
            )
        )
        oa = oa_res.scalar_one_or_none()
        user: User | None = None
        if oa is not None:
            u_res = await self.session.execute(select(User).where(User.id == oa.user_id))
            user = u_res.scalar_one_or_none()

        if user is None:
            u_res = await self.session.execute(select(User).where(User.email == normalized_email))
            user = u_res.scalar_one_or_none()

        if user is None:
            is_admin = normalized_email in self.cfg.admin_email_set
            initial_plan = PlanCode.POWER_MONTHLY.value if is_admin else PlanCode.FREE.value
            initial_credits = 9999 if is_admin else _SIGNUP_BONUS_CREDITS
            user = User(
                email=normalized_email,
                password_hash=None,
                full_name=full_name.strip(),
                inbox_alias=_make_inbox_alias(normalized_email, self.cfg.inbox_domain),
                email_verified=True,
            )
            self.session.add(user)
            await self.session.flush()
            self.session.add_all(
                [
                    UserProfile(user_id=user.id, full_name=user.full_name),
                    ExperienceGraph(user_id=user.id, graph_json={}),
                    UserSearchPreferences(user_id=user.id),
                    Subscription(user_id=user.id, plan_code=initial_plan, status="active"),
                    UserCreditWallet(user_id=user.id, balance=initial_credits),
                    CreditLedgerEntry(
                        user_id=user.id,
                        delta=initial_credits,
                        tx_type=CreditTxType.GRANT_SIGNUP_BONUS.value,
                        idempotency_key=f"signup-bonus:{user.id}",
                        note="Admin Power account credits" if is_admin else "Welcome bonus credits",
                    ),
                ]
            )
        else:
            if not user.is_active:
                raise AuthError("This account is disabled.", status_code=403)
            user.email_verified = True

        if oa is None:
            self.session.add(
                OAuthAccount(
                    user_id=user.id,
                    provider=provider,
                    provider_account_id=provider_account_id,
                )
            )

        access_token = create_access_token(user, self.cfg)
        refresh_token = await self._issue_refresh_token(user.id)
        await self.session.commit()
        await self.session.refresh(user)
        return user, access_token, refresh_token

    # ── Chrome Extension Personal API Tokens ─────────────────────────────────

    async def create_extension_token(self, user_id: uuid.UUID, label: str = "Chrome Extension") -> dict:
        raw = f"sr_ext_{secrets.token_urlsafe(32)}"
        tok = AuthToken(
            user_id=user_id,
            purpose="extension_api",
            token_hash=_hash_token(raw),
            label=(label or "Chrome Extension")[:120],
            expires_at=datetime.now(UTC) + timedelta(days=180),
        )
        self.session.add(tok)
        await self.session.commit()
        await self.session.refresh(tok)
        return {
            "id": str(tok.id),
            "label": tok.label,
            "token": raw,
            "created_at": tok.created_at.isoformat(),
            "expires_at": tok.expires_at.isoformat() if tok.expires_at else None,
        }

    async def list_extension_tokens(self, user_id: uuid.UUID) -> list[dict]:
        res = await self.session.execute(
            select(AuthToken).where(
                AuthToken.user_id == user_id,
                AuthToken.purpose == "extension_api",
                AuthToken.revoked_at.is_(None),
            )
        )
        return [
            {
                "id": str(t.id),
                "label": t.label,
                "created_at": t.created_at.isoformat(),
                "expires_at": t.expires_at.isoformat() if t.expires_at else None,
            }
            for t in res.scalars().all()
        ]

    async def revoke_extension_token(self, user_id: uuid.UUID, token_id: uuid.UUID) -> bool:
        res = await self.session.execute(
            select(AuthToken).where(
                AuthToken.id == token_id,
                AuthToken.user_id == user_id,
                AuthToken.purpose == "extension_api",
            )
        )
        tok = res.scalar_one_or_none()
        if tok is None:
            return False
        tok.revoked_at = datetime.now(UTC)
        await self.session.commit()
        return True

    async def authenticate_extension_token(self, raw_token: str) -> User | None:
        token_hash = _hash_token(raw_token.strip())
        res = await self.session.execute(
            select(AuthToken).where(
                AuthToken.token_hash == token_hash,
                AuthToken.purpose == "extension_api",
                AuthToken.revoked_at.is_(None),
            )
        )
        tok = res.scalar_one_or_none()
        if tok is None:
            return None
        if tok.expires_at is not None:
            exp = tok.expires_at if tok.expires_at.tzinfo else tok.expires_at.replace(tzinfo=UTC)
            if exp <= datetime.now(UTC):
                return None
        u_res = await self.session.execute(select(User).where(User.id == tok.user_id))
        return u_res.scalar_one_or_none()

    # ── GDPR Data Export & Account Deletion ──────────────────────────────────

    async def export_user_data(self, user: User) -> dict:
        prof = (await self.session.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalar_one_or_none()
        graph = (await self.session.execute(select(ExperienceGraph).where(ExperienceGraph.user_id == user.id))).scalar_one_or_none()
        prefs = (await self.session.execute(select(UserSearchPreferences).where(UserSearchPreferences.user_id == user.id))).scalar_one_or_none()
        answers = list((await self.session.execute(select(AnswerLibraryEntry).where(AnswerLibraryEntry.user_id == user.id))).scalars().all())
        kits = list((await self.session.execute(select(ApplicationKit).where(ApplicationKit.user_id == user.id))).scalars().all())
        matches = list((await self.session.execute(select(UserJobMatch).where(UserJobMatch.user_id == user.id))).scalars().all())
        interviews = list((await self.session.execute(select(InterviewSession).where(InterviewSession.user_id == user.id))).scalars().all())
        emails = list((await self.session.execute(select(InboundEmail).where(InboundEmail.user_id == user.id))).scalars().all())
        ledger = list((await self.session.execute(select(CreditLedgerEntry).where(CreditLedgerEntry.user_id == user.id))).scalars().all())

        return {
            "exported_at": datetime.now(UTC).isoformat(),
            "account": {
                "id": str(user.id),
                "email": user.email,
                "full_name": user.full_name,
                "inbox_alias": user.inbox_alias,
                "email_verified": user.email_verified,
                "created_at": user.created_at.isoformat(),
            },
            "profile": {
                "full_name": prof.full_name,
                "phone": prof.phone,
                "location": prof.location,
                "github_url": prof.github_url,
                "linkedin_url": prof.linkedin_url,
                "portfolio_url": prof.portfolio_url,
                "headline": prof.headline,
            }
            if prof
            else {},
            "experience_graph": graph.graph_json if graph else {},
            "preferences": {
                "target_roles": prefs.target_roles,
                "work_modes": prefs.work_modes,
                "allowed_countries": prefs.allowed_countries,
                "work_auth_matrix": prefs.work_auth_matrix,
            }
            if prefs
            else {},
            "answer_library": [
                {"question": a.question_text, "answer": a.answer_text} for a in answers
            ],
            "application_kits": [
                {
                    "id": str(k.id),
                    "role": (k.ai_json or {}).get("role", ""),
                    "company": (k.ai_json or {}).get("company", ""),
                    "template_name": k.template_name,
                    "cover_letter_text": k.cover_letter_text,
                    "created_at": k.created_at.isoformat(),
                }
                for k in kits
            ],
            "applications": [
                {
                    "id": str(m.id),
                    "status": m.status,
                    "overall_score": m.overall_score,
                    "notes": m.notes,
                    "applied_at": m.applied_at.isoformat() if m.applied_at else None,
                }
                for m in matches
            ],
            "interviews": [
                {"id": str(iv.id), "mode": iv.mode, "turns": iv.turns_json, "scores": iv.rubric_scores_json}
                for iv in interviews
            ],
            "inbox_emails": [
                {"sender": em.sender, "subject": em.subject, "classification": em.classification}
                for em in emails
            ],
            "credit_ledger": [
                {"delta": c.delta, "tx_type": c.tx_type, "note": c.note, "created_at": c.created_at.isoformat()}
                for c in ledger
            ],
        }

    async def delete_user_account(self, user: User, storage: StorageBackend) -> None:
        # Collect S3/RustFS object keys before deleting DB rows
        keys: list[str] = []
        graph = (await self.session.execute(select(ExperienceGraph).where(ExperienceGraph.user_id == user.id))).scalar_one_or_none()
        if graph and graph.raw_cv_r2_key:
            keys.append(graph.raw_cv_r2_key)
        kits = list((await self.session.execute(select(ApplicationKit).where(ApplicationKit.user_id == user.id))).scalars().all())
        for k in kits:
            for key in (k.resume_pdf_r2_key, k.resume_docx_r2_key, k.cover_letter_pdf_r2_key):
                if key:
                    keys.append(key)

        # Cancel active Stripe subscription if configured
        sub = (await self.session.execute(select(Subscription).where(Subscription.user_id == user.id))).scalar_one_or_none()
        if sub and sub.stripe_subscription_id and self.cfg.stripe_secret_key:
            try:
                import httpx

                async with httpx.AsyncClient(timeout=10.0) as client:
                    await client.delete(
                        f"https://api.stripe.com/v1/subscriptions/{sub.stripe_subscription_id}",
                        headers={"Authorization": f"Bearer {self.cfg.stripe_secret_key}"},
                    )
            except Exception:
                pass

        await self.session.delete(user)
        await self.session.commit()
        for key in keys:
            try:
                await storage.delete(key)
            except Exception:
                pass
