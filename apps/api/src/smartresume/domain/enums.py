"""Canonical domain enumerations for SmartResume."""

from __future__ import annotations

from enum import StrEnum


class ApplicationStatus(StrEnum):
    DISCOVERED = "DISCOVERED"
    MATCHED = "MATCHED"
    TAILORING = "TAILORING"
    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED = "APPROVED"
    QUEUED = "QUEUED"
    SUBMITTING = "SUBMITTING"
    SUBMITTED = "SUBMITTED"
    NEEDS_USER_ACTION = "NEEDS_USER_ACTION"
    FAILED_REFUNDED = "FAILED_REFUNDED"
    ASSESSMENT = "ASSESSMENT"
    INTERVIEW = "INTERVIEW"
    OFFER = "OFFER"
    REJECTED = "REJECTED"
    SKIPPED = "SKIPPED"


class AutomationMode(StrEnum):
    MANUAL = "MANUAL"
    REVIEW = "REVIEW"
    HYBRID = "HYBRID"
    AUTO = "AUTO"


class ATSProvider(StrEnum):
    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHBY = "ashby"
    SMARTRECRUITERS = "smartrecruiters"
    WORKDAY = "workday"
    LINKEDIN_EASY = "linkedin_easy"
    INDEED = "indeed"
    DIRECT = "direct"
    UNKNOWN = "unknown"


class WorkMode(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class EmailClassification(StrEnum):
    INTERVIEW_INVITE = "INTERVIEW_INVITE"
    ASSESSMENT = "ASSESSMENT"
    FOLLOW_UP = "FOLLOW_UP"
    OFFER = "OFFER"
    REJECTION = "REJECTION"
    CONFIRMATION = "CONFIRMATION"
    VERIFICATION_CODE = "VERIFICATION_CODE"
    OTHER = "OTHER"


class CreditTxType(StrEnum):
    GRANT_SIGNUP_BONUS = "GRANT_SIGNUP_BONUS"
    GRANT_SUBSCRIPTION = "GRANT_SUBSCRIPTION"
    GRANT_PACK = "GRANT_PACK"
    RESERVE_APPLY = "RESERVE_APPLY"
    REFUND_FAILED_APPLY = "REFUND_FAILED_APPLY"
    REFUND_EXPIRED_JOB = "REFUND_EXPIRED_JOB"
    REFUND_USER_HANDOFF = "REFUND_USER_HANDOFF"
    ADMIN_ADJUSTMENT = "ADMIN_ADJUSTMENT"


class OrgRole(StrEnum):
    OWNER = "owner"
    COACH = "coach"
    CLIENT = "client"


class PlanCode(StrEnum):
    FREE = "free"
    PRO_MONTHLY = "pro_monthly"
    PRO_ANNUAL = "pro_annual"
    POWER_MONTHLY = "power_monthly"
    POWER_ANNUAL = "power_annual"
