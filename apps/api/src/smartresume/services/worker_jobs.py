"""Scheduled background worker tasks: daily job digests, follow-up reminders, token cleanup."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.config import Settings
from smartresume.db.models import AuthToken, GlobalJob, SavedJobSearch, User, UserJobMatch
from smartresume.domain.enums import ApplicationStatus
from smartresume.integrations.mailer import send_email


async def send_daily_job_digests(session: AsyncSession, cfg: Settings) -> int:
    """Send daily email digests for users with notify_daily=True saved job searches."""
    res = await session.execute(
        select(SavedJobSearch, User)
        .join(User, SavedJobSearch.user_id == User.id)
        .where(SavedJobSearch.notify_daily.is_(True), User.is_active.is_(True))
    )
    sent = 0
    now = datetime.now(UTC)
    for search, user in res.all():
        q_like = f"%{search.query}%"
        jobs_res = await session.execute(
            select(GlobalJob)
            .where(
                GlobalJob.is_active.is_(True),
                or_(GlobalJob.role.ilike(q_like), GlobalJob.description.ilike(q_like)),
            )
            .limit(5)
        )
        matches = list(jobs_res.scalars().all())
        if not matches:
            continue
        lines = [f"- {j.role} at {j.company} ({j.location or j.work_mode})" for j in matches]
        html = (
            f"<h3>Daily Job Digest: {search.name}</h3>"
            f"<p>Top {len(matches)} matching openings:</p>"
            f"<ul>{''.join(f'<li><strong>{j.role}</strong> — {j.company} ({j.location or j.work_mode})</li>' for j in matches)}</ul>"
            f'<p><a href="{cfg.app_base_url.rstrip("/")}/app/jobs">Open SmartResume Job Search →</a></p>'
        )
        await send_email(
            cfg,
            to_email=user.email,
            subject=f"SmartResume Daily Digest: {len(matches)} jobs for {search.name}",
            html_body=html,
            text_body="\n".join(lines),
        )
        search.last_run_at = now
        sent += 1
    await session.commit()
    return sent


async def send_followup_reminders(session: AsyncSession, cfg: Settings) -> int:
    """Notify users whose application next_followup_at is due today or overdue."""
    now = datetime.now(UTC)
    res = await session.execute(
        select(UserJobMatch, GlobalJob, User)
        .join(GlobalJob, UserJobMatch.global_job_id == GlobalJob.id)
        .join(User, UserJobMatch.user_id == User.id)
        .where(
            UserJobMatch.next_followup_at.is_not(None),
            UserJobMatch.next_followup_at <= now,
            UserJobMatch.status.in_(
                [
                    ApplicationStatus.SUBMITTED.value,
                    ApplicationStatus.ASSESSMENT.value,
                    ApplicationStatus.INTERVIEW.value,
                ]
            ),
            User.is_active.is_(True),
        )
    )
    sent = 0
    for match, job, user in res.all():
        await send_email(
            cfg,
            to_email=user.email,
            subject=f"Follow-up reminder: {job.role} at {job.company}",
            html_body=(
                f"<p>Hi {user.full_name or 'there'},</p>"
                f"<p>It&apos;s time to follow up on your <strong>{job.role}</strong> application at <strong>{job.company}</strong>.</p>"
                f'<p><a href="{cfg.app_base_url.rstrip("/")}/app/applications">Open Applications Board →</a></p>'
            ),
            text_body=f"Follow-up reminder for {job.role} at {job.company}.",
        )
        # Clear reminder once sent so we don't spam repeatedly
        match.next_followup_at = None
        sent += 1
    await session.commit()
    return sent


async def cleanup_expired_auth_tokens(session: AsyncSession) -> int:
    """Purge expired or already-used password_reset / email_verify tokens."""
    cutoff = datetime.now(UTC) - timedelta(hours=24)
    res = await session.execute(
        delete(AuthToken).where(
            AuthToken.purpose.in_(["password_reset", "email_verify"]),
            or_(
                AuthToken.expires_at <= datetime.now(UTC),
                AuthToken.used_at <= cutoff,
            ),
        )
    )
    await session.commit()
    return int(res.rowcount or 0)
