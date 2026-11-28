"""Additive SaaS v2 schema migration (zero data loss, idempotent for Postgres & SQLite).

Revision ID: 0002_saas_v2_schema
Revises: 0001_initial_schema
Create Date: 2026-11-28 00:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

from smartresume.db import models as _models  # noqa: F401
from smartresume.db.base import JSONType

revision: str = "0002_saas_v2_schema"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    if not _has_table(inspector, table_name):
        return False
    return any(col["name"] == column_name for col in inspector.get_columns(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if not _has_column(inspector, "refresh_tokens", "rotated_at"):
        op.add_column(
            "refresh_tokens",
            sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _has_column(inspector, "user_job_matches", "is_bookmarked"):
        op.add_column(
            "user_job_matches",
            sa.Column("is_bookmarked", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
    if not _has_column(inspector, "user_job_matches", "notes"):
        op.add_column(
            "user_job_matches",
            sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        )
    if not _has_column(inspector, "user_job_matches", "next_followup_at"):
        op.add_column(
            "user_job_matches",
            sa.Column("next_followup_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _has_column(inspector, "hosted_resumes", "allow_download"):
        op.add_column(
            "hosted_resumes",
            sa.Column("allow_download", sa.Boolean(), nullable=False, server_default=sa.true()),
        )
    if not _has_column(inspector, "hosted_resumes", "last_viewed_at"):
        op.add_column(
            "hosted_resumes",
            sa.Column("last_viewed_at", sa.DateTime(timezone=True), nullable=True),
        )
    if not _has_column(inspector, "hosted_resumes", "analytics_json"):
        op.add_column(
            "hosted_resumes",
            sa.Column("analytics_json", JSONType, nullable=False, server_default="{}"),
        )

    if not _has_column(inspector, "inbound_emails", "draft_reply"):
        op.add_column(
            "inbound_emails",
            sa.Column("draft_reply", sa.Text(), nullable=False, server_default=""),
        )

    if not _has_table(inspector, "auth_tokens"):
        op.create_table(
            "auth_tokens",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column(
                "user_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("purpose", sa.String(32), nullable=False),
            sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
            sa.Column("label", sa.String(120), nullable=False, server_default=""),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_auth_tokens_user_id", "auth_tokens", ["user_id"])
        op.create_index("ix_auth_tokens_purpose", "auth_tokens", ["purpose"])
        op.create_index("ix_auth_tokens_token_hash", "auth_tokens", ["token_hash"], unique=True)

    if not _has_table(inspector, "saved_job_searches"):
        op.create_table(
            "saved_job_searches",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column(
                "user_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("query", sa.String(200), nullable=False),
            sa.Column("location", sa.String(120), nullable=False, server_default=""),
            sa.Column("remote_only", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("industry", sa.String(64), nullable=False, server_default="general"),
            sa.Column("notify_daily", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_saved_job_searches_user_id", "saved_job_searches", ["user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if _has_table(inspector, "saved_job_searches"):
        op.drop_table("saved_job_searches")
    if _has_table(inspector, "auth_tokens"):
        op.drop_table("auth_tokens")
