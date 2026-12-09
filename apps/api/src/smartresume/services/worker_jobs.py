"""Scheduled background worker tasks: daily job digests, follow-up reminders, token cleanup."""

from __future__ import annotations

import html as html_lib
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.config import Settings
from smartresume.db.models import AuthToken, GlobalJob, SavedJobSearch, User, UserJobMatch
from smartresume.domain.enums import ApplicationStatus, WorkMode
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
    app_url = html_lib.escape(cfg.app_base_url.rstrip("/"), quote=True)
    for search, user in res.all():
        q_like = f"%{search.query}%"
        conditions = [
            GlobalJob.is_active.is_(True),
            or_(GlobalJob.role.ilike(q_like), GlobalJob.description.ilike(q_like)),
        ]
        if search.location and search.location.strip():
            loc_like = f"%{search.location.strip()}%"
            conditions.append(
                or_(GlobalJob.location.ilike(loc_like), GlobalJob.country_code.ilike(loc_like))
            )
        if search.remote_only:
            conditions.append(GlobalJob.work_mode == WorkMode.REMOTE.value)
        if search.last_run_at is not None:
            conditions.append(
                or_(
                    GlobalJob.created_at > search.last_run_at,
                    GlobalJob.posted_at > search.last_run_at,
                )
            )

        jobs_res = await session.execute(
            select(GlobalJob)
            .where(*conditions)
            .order_by(desc(GlobalJob.posted_at), desc(GlobalJob.created_at))
            .limit(5)
        )
        matches = list(jobs_res.scalars().all())
        if not matches:
            continue
        lines = [f"- {j.role} at {j.company} ({j.location or j.work_mode})" for j in matches]
        safe_search_name = html_lib.escape(search.name or "Saved Search")
        items_html = "".join(
            f"<li><strong>{html_lib.escape(j.role)}</strong> - {html_lib.escape(j.company)} "
            f"({html_lib.escape(j.location or j.work_mode)})</li>"
            for j in matches
        )
        html = (
            f"<h3>Daily Job Digest: {safe_search_name}</h3>"
            f"<p>Top {len(matches)} new matching openings:</p>"
            f"<ul>{items_html}</ul>"
            f'<p><a href="{app_url}/app/jobs">Open SmartResume Job Search →</a></p>'
        )
        mail_info = await send_email(
            cfg,
            to_email=user.email,
            subject=f"SmartResume Daily Digest: {len(matches)} jobs for {search.name}",
            html_body=html,
            text_body="\n".join(lines),
        )
        if mail_info.get("provider") != "error":
            search.last_run_at = now
            sent += 1
    await session.commit()
    return sent


async def send_followup_reminders(session: AsyncSession, cfg: Settings) -> int:
    """Notify users whose application next_followup_at is due today or overdue."""
    now = datetime.now(UTC)
    app_url = html_lib.escape(cfg.app_base_url.rstrip("/"), quote=True)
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
        safe_name = html_lib.escape(user.full_name or "there")
        safe_role = html_lib.escape(job.role or "your target role")
        safe_company = html_lib.escape(job.company or "the company")
        mail_info = await send_email(
            cfg,
            to_email=user.email,
            subject=f"Follow-up reminder: {job.role} at {job.company}",
            html_body=(
                f"<p>Hi {safe_name},</p>"
                f"<p>It&apos;s time to follow up on your <strong>{safe_role}</strong> application at <strong>{safe_company}</strong>.</p>"
                f'<p><a href="{app_url}/app/applications">Open Applications Board →</a></p>'
            ),
            text_body=f"Follow-up reminder for {job.role} at {job.company}.",
        )
        # Clear reminder only once sent so failed mail delivery retries next cycle
        if mail_info.get("provider") != "error":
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
