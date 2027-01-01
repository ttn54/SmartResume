"""Centralized typed configuration for SmartResume."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_HERE = Path(__file__).resolve()
_ROOT_ENV = next(
    (parent / ".env" for parent in _HERE.parents if (parent / ".env").is_file()),
    Path(".env"),
)


class Settings(BaseSettings):
    """Fail-fast application settings loaded from env vars or root .env."""

    model_config = SettingsConfigDict(
        env_file=str(_ROOT_ENV),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── App ──────────────────────────────────────────────────────────────────
    app_name: str = "SmartResume"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_base_url: str = "http://localhost:3000"
    api_base_url: str = "http://localhost:8000"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    admin_emails: str = "tat.tung1305@gmail.com"

    # ── Database ─────────────────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql+asyncpg://smartresume:smartresume_dev@localhost:5432/smartresume",
        description="Async SQLAlchemy DSN (PostgreSQL+asyncpg in prod/dev, SQLite for unit tests).",
    )
    db_echo: bool = False

    # ── Redis ────────────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"

    # ── Object Storage (Cloudflare R2 / MinIO / Local) ───────────────────────
    storage_backend: Literal["s3", "local"] = "local"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_bucket_name: str = "smartresume-dev"
    s3_region: str = "auto"
    local_storage_dir: str = ".local_storage"

    # ── Auth & Security ──────────────────────────────────────────────────────
    jwt_secret_key: str = Field(default="")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = Field(default=60, ge=5, le=1440)
    jwt_refresh_token_expire_days: int = Field(default=30, ge=1, le=90)
    jwt_refresh_grace_seconds: int = Field(default=15, ge=0, le=120)
    cookie_secure: bool = False
    cookie_domain: str = ""
    access_cookie_name: str = "sr_access"
    refresh_cookie_name: str = "sr_refresh"

    google_client_id: str = ""
    google_client_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""

    # ── Transactional Email (Resend / SMTP) ──────────────────────────────────
    resend_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    mail_from_address: str = "SmartResume <noreply@smartresume.dev>"

    # -- AI ModelRouter ------------------------------------------------------
    primary_llm_provider: Literal["gemini", "openai", "openrouter", "deepseek"] = "gemini"
    gemini_api_key: str = ""
    gemini_api_key_2: str = ""
    gemini_api_key_3: str = ""
    gemini_api_keys: str = ""
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    openai_api_key: str = ""
    openai_base_url: str = ""
    openrouter_api_key: str = ""
    anthropic_api_key: str = ""
    default_fast_model: str = "gemini-3.5-flash-lite"
    default_strong_model: str = "gemini-3.5-flash-lite"
    embedding_provider: Literal["gemini", "openai"] = "gemini"
    embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = Field(default=768, ge=128, le=3072)

    # ── Smart Reply Inbox & Billing ──────────────────────────────────────────
    inbox_domain: str = "mail.smartresume.dev"
    inbound_email_webhook_secret: str = ""
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_automatic_tax: bool = False
    stripe_price_pro_monthly: str = ""
    stripe_price_pro_annual: str = ""
    stripe_price_power_monthly: str = ""
    stripe_price_power_annual: str = ""
    stripe_price_pack_100: str = ""
    stripe_price_pack_300: str = ""

    @model_validator(mode="after")
    def _validate_jwt_secret(self) -> Settings:
        key = (self.jwt_secret_key or "").strip()
        if self.app_env == "production":
            if not key or len(key) < 32 or key.lower().startswith("change-me"):
                raise ValueError(
                    "JWT_SECRET_KEY must be explicitly configured (>= 32 chars, non-placeholder) "
                    "when APP_ENV=production."
                )
        elif not key:
            self.jwt_secret_key = secrets.token_hex(32)
        keys = self.all_gemini_api_keys
        if keys and not self.gemini_api_key:
            self.gemini_api_key = keys[0]
        return self

    @property
    def all_gemini_api_keys(self) -> list[str]:
        """Return deduplicated list of all configured Gemini API keys (primary + numbered + comma-separated)."""
        raw_items: list[str] = [
            self.gemini_api_key,
            self.gemini_api_key_2,
            self.gemini_api_key_3,
        ]
        if self.gemini_api_keys:
            raw_items.extend(
                part for chunk in self.gemini_api_keys.splitlines() for part in chunk.split(",")
            )
        seen: set[str] = set()
        out: list[str] = []
        for item in raw_items:
            cleaned = (item or "").strip()
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                out.append(cleaned)
        return out

    @property
    def has_live_llm(self) -> bool:
        """True when the configured primary LLM provider (or a fallback key) is available."""
        if self.primary_llm_provider == "deepseek":
            return bool(self.deepseek_api_key or self.all_gemini_api_keys)
        if self.primary_llm_provider == "openrouter":
            return bool(self.openrouter_api_key)
        if self.primary_llm_provider == "openai":
            return bool(self.openai_api_key)
        return bool(self.all_gemini_api_keys or self.deepseek_api_key)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @field_validator("cookie_secure", mode="before")
    @classmethod
    def _coerce_bool(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower() in {"1", "true", "yes", "on"}
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
