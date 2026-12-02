"""Redis + ARQ distributed worker fleet & scheduled jobs for SmartResume."""

from __future__ import annotations

import uuid

import structlog
from arq import cron
from arq.connections import RedisSettings

from smartresume.ai.router import ModelRouter
from smartresume.config import settings
from smartresume.db.models import User
from smartresume.db.session import init_db_manager
from smartresume.integrations.storage import build_storage
from smartresume.logging import configure_logging
from smartresume.services.apply_service import ApplyService
from smartresume.services.matching_service import JobCatalogService
from smartresume.services.worker_jobs import (
    cleanup_expired_auth_tokens,
    send_daily_job_digests,
    send_followup_reminders,
)

logger = structlog.get_logger(__name__)


async def scout_board_task(ctx: dict, company: str, ats_provider: str, board_slug: str) -> int:
    db = ctx["db"]
    async with db.session_factory() as session:
        count = await JobCatalogService(session).sync_ats_board(company, ats_provider, board_slug)
    logger.info("scout_board_completed", company=company, ats=ats_provider, synced=count)
    return count


async def match_user_task(ctx: dict, user_id_str: str) -> int:
    db = ctx["db"]
    async with db.session_factory() as session:
        matches = await JobCatalogService(session).compute_user_matches(uuid.UUID(user_id_str))
    logger.info("match_user_completed", user_id=user_id_str, matches=len(matches))
    return len(matches)


async def apply_run_task(ctx: dict, user_id_str: str, match_id_str: str) -> dict:
    db = ctx["db"]
    async with db.session_factory() as session:
        user = await session.get(User, uuid.UUID(user_id_str))
        if user is None:
            return {"status": "USER_NOT_FOUND"}
        svc = ApplyService(session, build_storage(settings), ModelRouter(settings))
        return await svc.approve_and_submit(user=user, match_id=uuid.UUID(match_id_str))


async def daily_digest_cron(ctx: dict) -> int:
    db = ctx["db"]
    async with db.session_factory() as session:
        sent = await send_daily_job_digests(session, settings)
    logger.info("daily_digest_cron_done", sent=sent)
    return sent


async def followup_reminder_cron(ctx: dict) -> int:
    db = ctx["db"]
    async with db.session_factory() as session:
        sent = await send_followup_reminders(session, settings)
    logger.info("followup_reminder_cron_done", sent=sent)
    return sent


async def token_cleanup_cron(ctx: dict) -> int:
    db = ctx["db"]
    async with db.session_factory() as session:
        removed = await cleanup_expired_auth_tokens(session)
    logger.info("token_cleanup_cron_done", removed=removed)
    return removed


async def startup(ctx: dict) -> None:
    configure_logging(settings)
    ctx["db"] = init_db_manager(settings)
    logger.info("arq_worker_started")


async def shutdown(ctx: dict) -> None:
    await ctx["db"].dispose()
    logger.info("arq_worker_stopped")


class WorkerSettings:
    functions = [scout_board_task, match_user_task, apply_run_task]
    cron_jobs = [
        cron(daily_digest_cron, hour=14, minute=0),
        cron(followup_reminder_cron, hour=15, minute=0),
        cron(token_cleanup_cron, hour=3, minute=30),
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 16
    job_timeout = 180
