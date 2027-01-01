"""Liveness & deep readiness healthcheck endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from smartresume import __version__
from smartresume.api.deps import get_app_settings
from smartresume.config import Settings
from smartresume.db.session import get_db_manager
from smartresume.domain.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(cfg: Settings = Depends(get_app_settings)) -> HealthResponse:
    db_status = "ok"
    try:
        await get_db_manager().ping()
    except Exception:
        db_status = "unreachable"

    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        app=cfg.app_name,
        env=cfg.app_env,
        version=__version__,
        database=db_status,
        storage=cfg.storage_backend,
    )


@router.get("/health/ready")
async def readiness_check(cfg: Settings = Depends(get_app_settings)) -> dict:
    db_ok = False
    try:
        await get_db_manager().ping()
        db_ok = True
    except Exception:
        db_ok = False

    redis_status = "skipped"
    if cfg.app_env != "test" and cfg.redis_url:
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(cfg.redis_url, socket_connect_timeout=1.5, socket_timeout=1.5)
            try:
                await client.ping()
                redis_status = "ok"
            finally:
                await client.aclose()
        except Exception:
            redis_status = "unreachable"

    overall = "ready" if db_ok and redis_status != "unreachable" else "degraded"
    if cfg.app_env == "production":
        return {
            "status": overall,
            "checks": {
                "database": "ok" if db_ok else "unreachable",
                "redis": redis_status,
            },
        }
    ai_configured = bool(
        cfg.deepseek_api_key or cfg.openrouter_api_key or cfg.all_gemini_api_keys or cfg.openai_api_key
    )
    return {
        "status": overall,
        "version": __version__,
        "env": cfg.app_env,
        "checks": {
            "database": "ok" if db_ok else "unreachable",
            "redis": redis_status,
            "storage": cfg.storage_backend,
            "ai_provider": cfg.primary_llm_provider if ai_configured else "offline_fallback",
            "stripe": "configured" if cfg.stripe_secret_key else "beta_mode",
            "mailer": "resend" if cfg.resend_api_key else ("smtp" if cfg.smtp_host else "dev_log"),
        },
    }
