"""Clean-slate SQLAlchemy 2.0 ORM schema for SmartResume."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smartresume.db.base import (
    Base,
    JSONType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    VectorType,
    utcnow,
)
from smartresume.domain.enums import (
    ApplicationStatus,
    ATSProvider,
    AutomationMode,
    CreditTxType,
    EmailClassification,
    OrgRole,
    PlanCode,
    WorkMode,
)

EMBEDDING_DIM = 768


# ── 1. Auth, Identity & Multi-Tenant Organizations ───────────────────────────


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    inbox_alias: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    profile: Mapped[UserProfile | None] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    credit_wallet: Mapped[UserCreditWallet | None] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    subscription: Mapped[Subscription | None] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class OAuthAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "oauth_accounts"
    __table_args__ = (UniqueConstraint("provider", "provider_account_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_account_id: Mapped[str] = mapped_column(String(255), nullable=False)
    access_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)


class RefreshToken(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class AuthToken(UUIDPrimaryKeyMixin, Base):
    """Hashed single-use or revocable tokens: password_reset, email_verify, extension_api."""

    __tablename__ = "auth_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class SavedJobSearch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User-saved multi-industry job search presets with optional daily email digest."""

    __tablename__ = "saved_job_searches"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    query: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    remote_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    industry: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    notify_daily: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    custom_domain: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    branding_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class OrgMembership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "org_memberships"
    __table_args__ = (UniqueConstraint("org_id", "user_id"),)

    org_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(24), default=OrgRole.CLIENT.value, nullable=False)


# ── 2. Candidate Truth: Profile, ExperienceGraph, Preferences & Answers ──────


class UserProfile(TimestampMixin, Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    github_url: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    linkedin_url: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    portfolio_url: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    headline: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    domain_profile: Mapped[str] = mapped_column(String(50), default="general", nullable=False)
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped[User] = relationship(back_populates="profile")


class ExperienceGraph(TimestampMixin, Base):
    __tablename__ = "experience_graphs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    graph_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    raw_cv_r2_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    github_snapshot_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    website_snapshot_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    summary_embedding: Mapped[list[float] | None] = mapped_column(
        VectorType(EMBEDDING_DIM), nullable=True
    )


class UserSearchPreferences(TimestampMixin, Base):
    __tablename__ = "user_search_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    target_roles: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    excluded_title_keywords: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    company_blocklist: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    min_salary: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    include_unlisted_salary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    work_modes: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    allowed_countries: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    allowed_cities: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    work_auth_matrix: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    max_job_age_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    automation_mode: Mapped[str] = mapped_column(
        String(24), default=AutomationMode.REVIEW.value, nullable=False
    )
    auto_apply_min_score: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    daily_apply_cap: Mapped[int] = mapped_column(Integer, default=20, nullable=False)


class AnswerLibraryEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "answer_library"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    canonical_key: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="user", nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(VectorType(EMBEDDING_DIM), nullable=True)


# ── 3. Global Shared Job Catalog & Per-User Matches ──────────────────────────


class TrackedCompany(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tracked_companies"
    __table_args__ = (UniqueConstraint("ats_provider", "board_slug"),)

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    ats_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    board_slug: Mapped[str] = mapped_column(String(150), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_scraped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GlobalJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "global_jobs"
    __table_args__ = (Index("ix_global_jobs_active_posted", "is_active", "posted_at"),)

    url_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    ats_provider: Mapped[str] = mapped_column(
        String(32), default=ATSProvider.UNKNOWN.value, nullable=False, index=True
    )
    ats_external_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    company: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(220), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    apply_url: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    country_code: Mapped[str] = mapped_column(String(8), default="", nullable=False, index=True)
    work_mode: Mapped[str] = mapped_column(
        String(16), default=WorkMode.UNKNOWN.value, nullable=False, index=True
    )
    required_skills: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    custom_questions: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    salary_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    salary_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    salary_currency: Mapped[str] = mapped_column(String(8), default="", nullable=False)
    salary_interval: Mapped[str] = mapped_column(String(16), default="", nullable=False)
    normalized_annual_usd_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requires_citizenship_or_clearance: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    embedding: Mapped[list[float] | None] = mapped_column(VectorType(EMBEDDING_DIM), nullable=True)


class UserJobMatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "user_job_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "global_job_id"),
        Index("ix_user_job_matches_user_status", "user_id", "status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    global_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("global_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), default=ApplicationStatus.MATCHED.value, nullable=False
    )
    overall_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hard_filter_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    match_evidence_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_bookmarked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    next_followup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ── 4. Tailored Kits, Hosted Resumes, Apply Runs & Smart Inbox ───────────────


class ApplicationKit(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_kits"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_job_matches.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    template_name: Mapped[str] = mapped_column(String(40), default="latex_swe", nullable=False)
    ai_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    diff_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    resume_pdf_r2_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    resume_docx_r2_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    cover_letter_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    cover_letter_pdf_r2_key: Mapped[str | None] = mapped_column(String(512), nullable=True)


class HostedResume(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "hosted_resumes"

    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("application_kits.id", ondelete="CASCADE"), nullable=False
    )
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_download: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_viewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    analytics_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ApplicationRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_runs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_job_matches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tier: Mapped[str] = mapped_column(String(24), default="ats_api", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", nullable=False)
    proof_screenshot_r2_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class InboundEmail(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "inbound_emails"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_job_matches.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sender: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    body_snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    classification: Mapped[str] = mapped_column(
        String(32), default=EmailClassification.OTHER.value, nullable=False
    )
    draft_reply: Mapped[str] = mapped_column(Text, default="", nullable=False)
    forwarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


# ── 5. Billing, Double-Entry Credit Ledger, Interviews & LLM Telemetry ───────


class Subscription(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "subscriptions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    stripe_customer_id: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True
    )
    stripe_subscription_id: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True
    )
    plan_code: Mapped[str] = mapped_column(String(32), default=PlanCode.FREE.value, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    current_period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped[User] = relationship(back_populates="subscription")


class UserCreditWallet(TimestampMixin, Base):
    __tablename__ = "user_credit_wallets"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    balance: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user: Mapped[User] = relationship(back_populates="credit_wallet")


class CreditLedgerEntry(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "credit_ledger"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    tx_type: Mapped[str] = mapped_column(
        String(32), default=CreditTxType.GRANT_SIGNUP_BONUS.value, nullable=False
    )
    reference_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    note: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class StripeEvent(Base):
    __tablename__ = "stripe_events"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class InterviewSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "interview_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_job_matches.id", ondelete="SET NULL"),
        nullable=True,
    )
    mode: Mapped[str] = mapped_column(String(16), default="mock", nullable=False)
    turns_json: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    rubric_scores_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class LLMUsageLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "llm_usage_logs"

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    task_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
