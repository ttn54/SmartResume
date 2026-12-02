"""Backwards-compatible entry point delegating to smartresume.worker."""

from smartresume.worker import (
    WorkerSettings,
    apply_run_task,
    daily_digest_cron,
    followup_reminder_cron,
    match_user_task,
    scout_board_task,
    shutdown,
    startup,
    token_cleanup_cron,
)

__all__ = [
    "WorkerSettings",
    "apply_run_task",
    "daily_digest_cron",
    "followup_reminder_cron",
    "match_user_task",
    "scout_board_task",
    "shutdown",
    "startup",
    "token_cleanup_cron",
]
