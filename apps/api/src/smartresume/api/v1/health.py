"""Healthcheck endpoint."""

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
