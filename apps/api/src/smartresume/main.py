"""FastAPI application factory for SmartResume."""

from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from smartresume import __version__
from smartresume.ai.router import close_router_redis
from smartresume.api.rate_limit import close_rate_limit_redis
from smartresume.api.v1 import auth, billing, health, inbox, interview, jobs, profile, studio, tools
from smartresume.config import Settings, settings
from smartresume.db.session import init_db_manager
from smartresume.logging import configure_logging

logger = structlog.get_logger(__name__)


def create_app(cfg: Settings | None = None) -> FastAPI:
    active_cfg = cfg or settings
    configure_logging(active_cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        db_manager = init_db_manager(active_cfg)
        logger.info("smartresume_api_starting", env=active_cfg.app_env, version=__version__)
        yield
        await close_router_redis()
        await close_rate_limit_redis()
        await db_manager.dispose()
        logger.info("smartresume_api_stopped")

    is_prod = active_cfg.app_env == "production"
    app = FastAPI(
        title="SmartResume API",
        version=__version__,
        description="Fact-grounded AI resume tailoring and career workspace backend.",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_observability_middleware(request: Request, call_next) -> Response:
        req_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        t0 = time.perf_counter()
        response = await call_next(request)
        duration_ms = int((time.perf_counter() - t0) * 1000)
        response.headers["X-Request-ID"] = req_id
        if active_cfg.app_env != "test":
            logger.info(
                "http_request",
                request_id=req_id,
                method=request.method,
                path=request.url.path,
                status=response.status_code,
                duration_ms=duration_ms,
            )
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_api_error", path=str(request.url.path), error=str(exc))
        detail = f"Internal server error: {exc}" if active_cfg.app_env != "production" else "Internal server error."
        headers: dict[str, str] = {}
        origin = request.headers.get("origin")
        if origin and origin in active_cfg.cors_origin_list:
            headers["Access-Control-Allow-Origin"] = origin
            headers["Access-Control-Allow-Credentials"] = "true"
        return JSONResponse(status_code=500, content={"detail": detail}, headers=headers)

    api_prefix = "/api/v1"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(profile.router, prefix=api_prefix)
    app.include_router(studio.router, prefix=api_prefix)
    app.include_router(jobs.router, prefix=api_prefix)
    app.include_router(inbox.router, prefix=api_prefix)
    app.include_router(billing.router, prefix=api_prefix)
    app.include_router(interview.router, prefix=api_prefix)
    app.include_router(tools.router, prefix=api_prefix)

    @app.get("/llms.txt", response_class=PlainTextResponse, tags=["root"])
    async def llms_txt() -> str:
        return (
            "# SmartResume (https://smartresume.dev)\n"
            "> Fact-grounded AI resume tailoring, cover letters, ATS optimization, and career workspace.\n\n"
            "## Guarantees\n"
            "- Zero hallucination: every tailored bullet cites a verified ExperienceGraph node.\n"
            "- Transparent public pricing (Free Beta + Pro Unlimited): https://smartresume.dev/pricing\n"
            "- One-click self-serve cancel with permanent read and export access to all documents.\n"
        )

    @app.get("/", tags=["root"])
    async def root() -> dict[str, str]:
        info = {
            "app": active_cfg.app_name,
            "web_ui": active_cfg.app_base_url,
            "health": "/api/v1/health",
            "llms_txt": "/llms.txt",
        }
        if not is_prod:
            info["version"] = __version__
            info["docs"] = "/docs"
        return info

    return app


app = create_app()
