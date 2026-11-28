"""Dedicated Smart Reply Inbox: classification, instant pass-through forwarding & Kanban auto-sync."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

import structlog
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.db.models import GlobalJob, InboundEmail, User, UserJobMatch
from smartresume.domain.enums import ApplicationStatus, EmailClassification

logger = structlog.get_logger(__name__)


class EmailTriageOutput(BaseModel):
    classification: EmailClassification
    summary: str = ""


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


_CLASSIFICATION_TO_STATUS: dict[EmailClassification, ApplicationStatus] = {
    EmailClassification.INTERVIEW_INVITE: ApplicationStatus.INTERVIEW,
    EmailClassification.ASSESSMENT: ApplicationStatus.ASSESSMENT,
    EmailClassification.OFFER: ApplicationStatus.OFFER,
    EmailClassification.REJECTION: ApplicationStatus.REJECTED,
}


class InboxService:
    def __init__(self, session: AsyncSession, router: ModelRouter | None = None) -> None:
        self.session = session
        self.router = router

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

        # Match against user's applications by company name or domain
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

        now = datetime.now(UTC)
        record = InboundEmail(
            user_id=user.id,
            match_id=linked_match.id if linked_match else None,
            sender=sender.strip(),
            subject=subject.strip()[:500],
            body_snippet=body.strip()[:2000],
            classification=classification.value,
            forwarded_at=now,  # Instant pass-through forward to candidate's real email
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
                "forwarded_at": e.forwarded_at.isoformat() if e.forwarded_at else None,
                "received_at": e.received_at.isoformat(),
            }
            for e in res.scalars().all()
        ]
