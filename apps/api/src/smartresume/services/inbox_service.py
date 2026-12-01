"""Dedicated Smart Reply Inbox: classification, real pass-through forwarding, AI reply drafts & Kanban auto-sync."""

from __future__ import annotations

import hashlib
import hmac
import re
import uuid
from datetime import UTC, datetime

import structlog
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.config import Settings
from smartresume.db.models import GlobalJob, InboundEmail, User, UserJobMatch
from smartresume.domain.enums import ApplicationStatus, EmailClassification
from smartresume.integrations.mailer import send_email

logger = structlog.get_logger(__name__)


class EmailTriageOutput(BaseModel):
    classification: EmailClassification
    summary: str = ""


def verify_inbound_hmac(raw_body: bytes, header_sig: str, secret: str) -> bool:
    """Verify X-SmartResume-Webhook-Secret as HMAC-SHA256 hex digest (or sha256=<hex>)."""
    if not secret or not header_sig:
        return False
    cleaned = header_sig.strip()
    if cleaned.startswith("sha256="):
        cleaned = cleaned[7:]
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, cleaned)


def classify_email(subject: str, body: str) -> EmailClassification:
    text = f"{subject} {body}".lower()
    if any(k in text for k in ("verification code", "verify your email", "one-time passcode", "security code", "confirm your account")):
        return EmailClassification.VERIFICATION_CODE
    if any(k in text for k in ("offer letter", "pleased to offer", "formal offer", "compensation package")):
        return EmailClassification.OFFER
    if any(k in text for k in ("interview", "schedule a call", "availability to chat", "hiring manager would like to meet", "calendly")):
        return EmailClassification.INTERVIEW_INVITE
    if any(k in text for k in ("hackerrank", "codesignal", "codility", "online assessment", "take-home", "technical assessment")):
        return EmailClassification.ASSESSMENT
    if any(k in text for k in ("unfortunately", "not moving forward", "other candidates", "decided not to proceed", "position has been filled")):
        return EmailClassification.REJECTION
    if any(k in text for k in ("thank you for applying", "received your application", "application confirmation")):
        return EmailClassification.CONFIRMATION
    if any(k in text for k in ("follow up", "quick question", "additional information")):
        return EmailClassification.FOLLOW_UP
    return EmailClassification.OTHER


def _build_draft_reply(
    classification: EmailClassification,
    *,
    candidate_name: str,
    sender: str,
    subject: str,
    company: str | None,
) -> str:
    signoff = candidate_name or "Candidate"
    comp = company or "your team"
    if classification == EmailClassification.INTERVIEW_INVITE:
        return (
            f"Hi there,\n\n"
            f"Thank you so much for reaching out regarding {subject}! I am very excited to speak with {comp}.\n\n"
            f"I am available Tuesday–Thursday between 10:00 AM and 4:00 PM (local time), and happy to accommodate another window if needed. "
            f"Please let me know what works best.\n\nBest regards,\n{signoff}"
        )
    if classification == EmailClassification.ASSESSMENT:
        return (
            f"Hi there,\n\n"
            f"Thank you for sending over the assessment for {comp}. I have received the details and plan to complete it within the next 48 hours.\n\n"
            f"Best regards,\n{signoff}"
        )
    if classification == EmailClassification.OFFER:
        return (
            f"Hi there,\n\n"
            f"Thank you so much for extending the offer to join {comp}! I am thrilled about the opportunity and will review the package carefully over the next couple of days before following up with any questions.\n\n"
            f"Warm regards,\n{signoff}"
        )
    if classification == EmailClassification.FOLLOW_UP:
        return (
            f"Hi there,\n\n"
            f"Thanks for following up on {subject}. Happy to share any additional details you need - please let me know if a quick call would be helpful.\n\n"
            f"Best regards,\n{signoff}"
        )
    return ""


_CLASSIFICATION_TO_STATUS: dict[EmailClassification, ApplicationStatus] = {
    EmailClassification.INTERVIEW_INVITE: ApplicationStatus.INTERVIEW,
    EmailClassification.ASSESSMENT: ApplicationStatus.ASSESSMENT,
    EmailClassification.OFFER: ApplicationStatus.OFFER,
    EmailClassification.REJECTION: ApplicationStatus.REJECTED,
}


class InboxService:
    def __init__(
        self,
        session: AsyncSession,
        router: ModelRouter | None = None,
        cfg: Settings | None = None,
    ) -> None:
        self.session = session
        self.router = router
        self.cfg = cfg or (router.cfg if router else None)

    async def _classify(self, sender: str, subject: str, body: str) -> EmailClassification:
        if self.router is not None:
            cfg = self.router.cfg
            if cfg.primary_llm_provider == "openrouter":
                has_key = bool(cfg.openrouter_api_key)
            else:
                has_key = bool(cfg.openai_api_key if cfg.primary_llm_provider == "openai" else cfg.gemini_api_key)
            if has_key:
                try:
                    out, _ = await self.router.generate_structured(
                        system_prompt=(
                            "Classify this employer email into exactly one EmailClassification enum value: "
                            "INTERVIEW_INVITE, ASSESSMENT, FOLLOW_UP, OFFER, REJECTION, CONFIRMATION, VERIFICATION_CODE, or OTHER."
                        ),
                        user_prompt=f"FROM: {sender}\nSUBJECT: {subject}\nBODY:\n{body[:2500]}",
                        response_model=EmailTriageOutput,
                        tier="fast",
                        temperature=0.0,
                    )
                    return out.classification
                except Exception as exc:
                    logger.warning("inbox_llm_fallback", error=str(exc))
        return classify_email(subject, body)

    async def ingest_inbound_email(
        self,
        *,
        to_alias: str,
        sender: str,
        subject: str,
        body: str,
    ) -> dict:
        user_res = await self.session.execute(
            select(User).where(User.inbox_alias == to_alias.strip().lower())
        )
        user = user_res.scalar_one_or_none()
        if user is None:
            raise ValueError(f"Unknown inbox alias: {to_alias}")

        classification = await self._classify(sender, subject, body)
        haystack = f"{sender} {subject} {body}".lower()

        matches_res = await self.session.execute(
            select(UserJobMatch, GlobalJob)
            .join(GlobalJob, UserJobMatch.global_job_id == GlobalJob.id)
            .where(UserJobMatch.user_id == user.id)
        )
        linked_match: UserJobMatch | None = None
        linked_company: str | None = None
        for match, job in matches_res.all():
            comp_token = re.sub(r"[^a-z0-9]", "", job.company.lower())
            if comp_token and len(comp_token) >= 3 and (
                job.company.lower() in haystack or comp_token in haystack
            ):
                linked_match = match
                linked_company = job.company
                break

        kanban_updated_to: str | None = None
        if linked_match is not None and classification in _CLASSIFICATION_TO_STATUS:
            new_status = _CLASSIFICATION_TO_STATUS[classification].value
            linked_match.status = new_status
            kanban_updated_to = new_status

        draft_reply = _build_draft_reply(
            classification,
            candidate_name=user.full_name,
            sender=sender,
            subject=subject,
            company=linked_company,
        )

        # Forward original employer email to the candidate's personal email via configured mailer
        if self.cfg is not None:
            try:
                await send_email(
                    self.cfg,
                    to_email=user.email,
                    subject=f"[SmartResume · {classification.value}] {subject}",
                    html_body=(
                        f"<p><strong>From:</strong> {sender}</p>"
                        f"<p><strong>Tag:</strong> {classification.value}</p>"
                        f"<hr /><pre style='font-family:sans-serif;white-space:pre-wrap'>{body[:4000]}</pre>"
                    ),
                    text_body=f"From: {sender}\nTag: {classification.value}\n\n{body[:4000]}",
                )
            except Exception as exc:
                logger.warning("inbox_forward_failed", error=str(exc))

        now = datetime.now(UTC)
        record = InboundEmail(
            user_id=user.id,
            match_id=linked_match.id if linked_match else None,
            sender=sender.strip(),
            subject=subject.strip()[:500],
            body_snippet=body.strip()[:2000],
            classification=classification.value,
            draft_reply=draft_reply,
            forwarded_at=now,
            received_at=now,
        )
        self.session.add(record)
        await self.session.commit()
        await self.session.refresh(record)

        return {
            "id": str(record.id),
            "sender": record.sender,
            "subject": record.subject,
            "body_snippet": record.body_snippet,
            "classification": record.classification,
            "draft_reply": record.draft_reply,
            "linked_company": linked_company,
            "match_id": str(record.match_id) if record.match_id else None,
            "kanban_updated_to": kanban_updated_to,
            "forwarded_to": user.email,
            "received_at": record.received_at.isoformat(),
        }

    async def list_inbox(self, user_id: uuid.UUID) -> list[dict]:
        res = await self.session.execute(
            select(InboundEmail)
            .where(InboundEmail.user_id == user_id)
            .order_by(desc(InboundEmail.received_at))
            .limit(50)
        )
        return [
            {
                "id": str(e.id),
                "match_id": str(e.match_id) if e.match_id else None,
                "sender": e.sender,
                "subject": e.subject,
                "body_snippet": e.body_snippet,
                "classification": e.classification,
                "draft_reply": e.draft_reply or "",
                "forwarded_at": e.forwarded_at.isoformat() if e.forwarded_at else None,
                "received_at": e.received_at.isoformat(),
            }
            for e in res.scalars().all()
        ]
