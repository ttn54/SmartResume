"""AI Reply Assistant: recruiter email classification, Kanban auto-sync, and tailored reply drafting."""

from __future__ import annotations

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

logger = structlog.get_logger(__name__)


class EmailTriageOutput(BaseModel):
    classification: EmailClassification
    summary: str = ""


class DraftReplyOutput(BaseModel):
    draft_reply: str = ""


def _scrub_em_dash(text: str) -> str:
    if "\u2014" not in (text or ""):
        return text
    return re.sub(r"\s*\u2014\s*", " - ", text).strip()


def parse_pasted_email(raw_body: str, sender: str = "", subject: str = "") -> tuple[str, str, str]:
    """Extract optional From/Subject headers if the user pasted a full email into the body field."""
    cleaned_sender = (sender or "").strip()
    cleaned_subject = (subject or "").strip()
    lines = (raw_body or "").strip().splitlines()

    header_consumed = 0
    for idx, line in enumerate(lines[:6]):
        stripped = line.strip()
        if not stripped:
            header_consumed = idx + 1
            break
        m_from = re.match(r"^from\s*:\s*(.+)$", stripped, re.IGNORECASE)
        m_subj = re.match(r"^subject\s*:\s*(.+)$", stripped, re.IGNORECASE)
        m_meta = re.match(r"^(to|cc|date|sent)\s*:\s*(.+)$", stripped, re.IGNORECASE)
        if m_from:
            if not cleaned_sender:
                cleaned_sender = m_from.group(1).strip()
            header_consumed = idx + 1
        elif m_subj:
            if not cleaned_subject:
                cleaned_subject = m_subj.group(1).strip()
            header_consumed = idx + 1
        elif m_meta:
            header_consumed = idx + 1
        else:
            break

    body_lines = lines[header_consumed:] if header_consumed > 0 else lines
    cleaned_body = "\n".join(body_lines).strip() or (raw_body or "").strip()

    if not cleaned_subject:
        first_line = next((ln.strip() for ln in cleaned_body.splitlines() if ln.strip()), "")
        cleaned_subject = (first_line[:90].rstrip(" ,.;:-") + ("..." if len(first_line) > 90 else "")) or "Recruiter Message"

    if not cleaned_sender:
        cleaned_sender = "Recruiter"

    return cleaned_sender[:255], cleaned_subject[:500], cleaned_body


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
            f"I am available Tuesday to Thursday between 10:00 AM and 4:00 PM (local time), and happy to accommodate another window if needed. "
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
    if classification == EmailClassification.REJECTION:
        return (
            f"Hi there,\n\n"
            f"Thank you for letting me know and for taking the time to review my application for {comp}. I appreciate the update and would love to stay in touch for future roles that may be a strong fit.\n\n"
            f"Best regards,\n{signoff}"
        )
    return (
        f"Hi there,\n\n"
        f"Thank you for your note regarding {subject}. Please let me know if you need any additional information from my side.\n\n"
        f"Best regards,\n{signoff}"
    )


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

    def _has_live_llm(self) -> bool:
        if self.router is None:
            return False
        cfg = self.router.cfg
        if cfg.primary_llm_provider == "openrouter":
            return bool(cfg.openrouter_api_key)
        if cfg.primary_llm_provider == "openai":
            return bool(cfg.openai_api_key)
        return bool(cfg.all_gemini_api_keys)

    async def _classify(self, sender: str, subject: str, body: str) -> EmailClassification:
        if self._has_live_llm() and self.router is not None:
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

    async def _generate_draft_reply(
        self,
        classification: EmailClassification,
        *,
        candidate_name: str,
        sender: str,
        subject: str,
        body: str,
        company: str | None,
        tone: str = "professional",
        instruction: str = "",
    ) -> str:
        fallback = _build_draft_reply(
            classification,
            candidate_name=candidate_name,
            sender=sender,
            subject=subject,
            company=company,
        )
        if classification in {
            EmailClassification.VERIFICATION_CODE,
            EmailClassification.CONFIRMATION,
        } and not instruction.strip():
            return ""

        if self._has_live_llm() and self.router is not None:
            try:
                extra = f"\nCANDIDATE NOTE / INSTRUCTION: {instruction.strip()}" if instruction.strip() else ""
                out, _ = await self.router.generate_structured(
                    system_prompt=(
                        f"You are writing a concise, natural, {tone}-tone email reply from a job candidate to a recruiter. "
                        "RULES:\n"
                        "1. Keep it crisp (60-130 words), specific to the recruiter's actual message and scheduling/next-step details.\n"
                        "2. Never invent dates, experience, or promises not supported by the email or candidate note.\n"
                        "3. Plain text only (no markdown asterisks, no subject line header), signed with the candidate's name.\n"
                        "4. NEVER use em-dashes (U+2014); use commas, colons, or standard hyphens (-) instead."
                    ),
                    user_prompt=(
                        f"CANDIDATE NAME: {candidate_name or 'Candidate'}\n"
                        f"CLASSIFICATION: {classification.value}\n"
                        f"LINKED COMPANY: {company or 'Unknown'}\n"
                        f"FROM: {sender}\nSUBJECT: {subject}\nEMAIL BODY:\n{body[:2500]}{extra}"
                    ),
                    response_model=DraftReplyOutput,
                    tier="fast",
                    temperature=0.35,
                )
                cleaned = _scrub_em_dash(out.draft_reply)
                if len(cleaned) >= 20:
                    return cleaned
            except Exception as exc:
                logger.warning("inbox_draft_llm_fallback", error=str(exc))
        return _scrub_em_dash(fallback)

    async def triage_email(
        self,
        *,
        user: User,
        body: str,
        sender: str = "",
        subject: str = "",
        tone: str = "professional",
        instruction: str = "",
    ) -> dict:
        parsed_sender, parsed_subject, parsed_body = parse_pasted_email(body, sender=sender, subject=subject)
        classification = await self._classify(parsed_sender, parsed_subject, parsed_body)
        haystack = f"{parsed_sender} {parsed_subject} {parsed_body}".lower()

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

        draft_reply = await self._generate_draft_reply(
            classification,
            candidate_name=user.full_name,
            sender=parsed_sender,
            subject=parsed_subject,
            body=parsed_body,
            company=linked_company,
            tone=tone,
            instruction=instruction,
        )

        now = datetime.now(UTC)
        record = InboundEmail(
            user_id=user.id,
            match_id=linked_match.id if linked_match else None,
            sender=parsed_sender,
            subject=parsed_subject,
            body_snippet=parsed_body[:2000],
            classification=classification.value,
            draft_reply=draft_reply,
            forwarded_at=None,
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
                "received_at": e.received_at.isoformat(),
            }
            for e in res.scalars().all()
        ]

    async def regenerate_draft(
        self,
        *,
        user: User,
        email_id: uuid.UUID,
        tone: str = "professional",
        instruction: str = "",
    ) -> dict:
        res = await self.session.execute(
            select(InboundEmail).where(
                InboundEmail.id == email_id, InboundEmail.user_id == user.id
            )
        )
        record = res.scalar_one_or_none()
        if record is None:
            raise ValueError("Inbox message not found.")
        try:
            cls = EmailClassification(record.classification)
        except ValueError:
            cls = EmailClassification.OTHER
        linked_company: str | None = None
        if record.match_id is not None:
            comp_res = await self.session.execute(
                select(GlobalJob.company)
                .join(UserJobMatch, UserJobMatch.global_job_id == GlobalJob.id)
                .where(UserJobMatch.id == record.match_id)
            )
            linked_company = comp_res.scalar_one_or_none()
        draft = await self._generate_draft_reply(
            cls,
            candidate_name=user.full_name,
            sender=record.sender,
            subject=record.subject,
            body=record.body_snippet,
            company=linked_company,
            tone=tone,
            instruction=instruction,
        )
        record.draft_reply = draft
        await self.session.commit()
        return {"id": str(record.id), "draft_reply": record.draft_reply, "tone": tone}

    async def update_draft(
        self,
        *,
        user_id: uuid.UUID,
        email_id: uuid.UUID,
        draft_reply: str,
    ) -> dict:
        res = await self.session.execute(
            select(InboundEmail).where(
                InboundEmail.id == email_id, InboundEmail.user_id == user_id
            )
        )
        record = res.scalar_one_or_none()
        if record is None:
            raise ValueError("Inbox message not found.")
        record.draft_reply = _scrub_em_dash(draft_reply.strip())
        await self.session.commit()
        return {"id": str(record.id), "draft_reply": record.draft_reply}

    async def delete_message(self, *, user_id: uuid.UUID, email_id: uuid.UUID) -> bool:
        res = await self.session.execute(
            select(InboundEmail).where(
                InboundEmail.id == email_id, InboundEmail.user_id == user_id
            )
        )
        record = res.scalar_one_or_none()
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.commit()
        return True
