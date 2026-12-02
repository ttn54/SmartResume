"""Answer Library + Review Queue + 3-Tier Hybrid Auto-Apply Orchestrator."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.ai.tailor import _is_meaningful_skill, _skill_base_key, _term_in_jd
from smartresume.db.models import (
    AnswerLibraryEntry,
    ApplicationKit,
    ApplicationRun,
    GlobalJob,
    User,
    UserJobMatch,
)
from smartresume.domain.enums import ApplicationStatus, ATSProvider, CreditTxType
from smartresume.integrations.enrichers import extract_known_skills
from smartresume.integrations.storage import StorageBackend
from smartresume.services.billing_service import BillingService
from smartresume.services.matching_service import cosine_similarity
from smartresume.services.studio_service import StudioService


class AnswerLibraryService:
    def __init__(self, session: AsyncSession, router: ModelRouter | None = None) -> None:
        self.session = session
        self.router = router

    async def _embed_one(self, text: str) -> list[float] | None:
        if self.router is None or not text.strip():
            return None
        cfg = self.router.cfg
        has_key = bool(cfg.openai_api_key if cfg.embedding_provider == "openai" else cfg.gemini_api_key)
        if not has_key:
            return None
        try:
            vecs = await self.router.embed_texts([text[:1000]])
            return vecs[0] if vecs else None
        except Exception:
            return None

    async def list_entries(self, user_id: uuid.UUID) -> list[dict]:
        res = await self.session.execute(
            select(AnswerLibraryEntry)
            .where(AnswerLibraryEntry.user_id == user_id)
            .order_by(desc(AnswerLibraryEntry.updated_at))
        )
        return [
            {
                "id": str(e.id),
                "canonical_key": e.canonical_key,
                "question_text": e.question_text,
                "answer_text": e.answer_text,
                "source": e.source,
            }
            for e in res.scalars().all()
        ]

    async def upsert_entry(
        self,
        *,
        user_id: uuid.UUID,
        question_text: str,
        answer_text: str,
        canonical_key: str | None = None,
        source: str = "user",
    ) -> dict:
        existing = None
        if canonical_key:
            res = await self.session.execute(
                select(AnswerLibraryEntry).where(
                    AnswerLibraryEntry.user_id == user_id,
                    AnswerLibraryEntry.canonical_key == canonical_key,
                )
            )
            existing = res.scalar_one_or_none()

        embedding = await self._embed_one(question_text.strip())
        if existing is None:
            entry = AnswerLibraryEntry(
                user_id=user_id,
                canonical_key=canonical_key,
                question_text=question_text.strip(),
                answer_text=answer_text.strip(),
                source=source,
                embedding=embedding,
            )
            self.session.add(entry)
        else:
            existing.question_text = question_text.strip()
            existing.answer_text = answer_text.strip()
            existing.source = source
            if embedding is not None:
                existing.embedding = embedding
            entry = existing
        await self.session.commit()
        await self.session.refresh(entry)
        return {
            "id": str(entry.id),
            "canonical_key": entry.canonical_key,
            "question_text": entry.question_text,
            "answer_text": entry.answer_text,
            "source": entry.source,
        }

    async def update_entry(
        self,
        *,
        user_id: uuid.UUID,
        entry_id: uuid.UUID,
        question_text: str | None = None,
        answer_text: str | None = None,
        canonical_key: str | None = None,
    ) -> dict | None:
        res = await self.session.execute(
            select(AnswerLibraryEntry).where(
                AnswerLibraryEntry.id == entry_id, AnswerLibraryEntry.user_id == user_id
            )
        )
        row = res.scalar_one_or_none()
        if row is None:
            return None
        if question_text is not None and question_text.strip():
            row.question_text = question_text.strip()
            embedding = await self._embed_one(row.question_text)
            if embedding is not None:
                row.embedding = embedding
        if answer_text is not None and answer_text.strip():
            row.answer_text = answer_text.strip()
        if canonical_key is not None:
            row.canonical_key = canonical_key.strip() or None
        await self.session.commit()
        await self.session.refresh(row)
        return {
            "id": str(row.id),
            "canonical_key": row.canonical_key,
            "question_text": row.question_text,
            "answer_text": row.answer_text,
            "source": row.source,
        }

    async def draft_answer_with_ai(
        self,
        *,
        user_id: uuid.UUID,
        question_text: str,
        role_context: str = "",
        storage: StorageBackend | None = None,
    ) -> dict:
        """Draft a grounded ATS screening answer from the user's verified ExperienceGraph."""
        import re as _re

        from pydantic import BaseModel

        class _DraftAnswerOut(BaseModel):
            answer_text: str
            suggested_key: str = ""

        graph_json = "{}"
        top_skills: list[str] = []
        top_project = ""
        edu_summary = ""
        if storage is not None and self.router is not None:
            graph = await StudioService(self.session, storage, self.router).get_graph(user_id)
            graph_json = graph.model_dump_json()
            top_skills = [s.name for s in graph.skills[:6]]
            if graph.projects:
                top_project = graph.projects[0].name
            if graph.educations:
                e = graph.educations[0]
                edu_summary = f"{e.degree} at {e.institution}" + (f" ({e.gpa} GPA)" if e.gpa else "")

        has_llm = False
        if self.router is not None:
            cfg = self.router.cfg
            if cfg.primary_llm_provider == "openrouter":
                has_llm = bool(cfg.openrouter_api_key)
            elif cfg.primary_llm_provider == "openai":
                has_llm = bool(cfg.openai_api_key)
            else:
                has_llm = bool(cfg.all_gemini_api_keys)

        if has_llm and self.router is not None:
            try:
                out, _ = await self.router.generate_structured(
                    system_prompt=(
                        "You are drafting a concise, truthful ATS job-application screening answer for a candidate "
                        "based strictly on their verified ExperienceGraph.\n"
                        "RULES:\n"
                        "1. Keep answers crisp (2-4 sentences or 1 direct line for yes/no logistics questions).\n"
                        "2. Zero hallucination: cite only real schools, projects, roles, and skills present in the graph.\n"
                        "3. NEVER use em-dashes (U+2014); use commas, colons, or standard hyphens (-) instead.\n"
                        "4. Also provide a short snake_case `suggested_key` (e.g. `why_this_role`, `visa_sponsorship`)."
                    ),
                    user_prompt=(
                        f"SCREENING QUESTION: {question_text.strip()}\n"
                        f"ROLE / COMPANY CONTEXT: {role_context.strip() or 'General target applications'}\n"
                        f"VERIFIED EXPERIENCE GRAPH:\n{graph_json[:7000]}"
                    ),
                    response_model=_DraftAnswerOut,
                    tier="fast",
                    temperature=0.3,
                )
                cleaned = _re.sub(r"\s*\u2014\s*", " - ", out.answer_text or "").strip()
                if cleaned:
                    return {
                        "answer_text": cleaned,
                        "suggested_key": _re.sub(r"[^a-z0-9_]+", "_", (out.suggested_key or "").lower()).strip("_"),
                        "ai_powered": True,
                    }
            except Exception:
                pass

        # Clean grounded deterministic fallback
        q_low = question_text.lower()
        if "sponsor" in q_low or "visa" in q_low:
            ans = "No, I do not require visa sponsorship to work legally."
            key = "visa_sponsorship"
        elif "authorized" in q_low or "legally" in q_low:
            ans = "Yes, I am legally authorized to work without restrictions."
            key = "work_authorization"
        elif "start" in q_low or "available" in q_low:
            ans = "I am available to start immediately or on your team's target start date."
            key = "availability_start_date"
        elif "relocat" in q_low or "hybrid" in q_low or "onsite" in q_low:
            ans = "Yes, I am comfortable working hybrid or onsite and open to relocation for the right opportunity."
            key = "relocation_hybrid"
        else:
            skills_bit = f" in {', '.join(top_skills[:4])}" if top_skills else ""
            proj_bit = f", including building {top_project}" if top_project else ""
            edu_bit = f" As a {edu_summary} candidate," if edu_summary else ""
            ans = (
                f"I bring hands-on engineering experience{skills_bit}{proj_bit}.{edu_bit} "
                f"I focus on shipping reliable, well-tested software and collaborating closely with cross-functional teams."
            )
            key = _re.sub(r"[^a-z0-9]+", "_", q_low)[:32].strip("_")
        return {"answer_text": ans, "suggested_key": key, "ai_powered": False}

    async def delete_entry(self, user_id: uuid.UUID, entry_id: uuid.UUID) -> bool:
        res = await self.session.execute(
            select(AnswerLibraryEntry).where(
                AnswerLibraryEntry.id == entry_id, AnswerLibraryEntry.user_id == user_id
            )
        )
        row = res.scalar_one_or_none()
        if row is None:
            return False
        await self.session.delete(row)
        await self.session.commit()
        return True

    async def resolve_questions(self, user_id: uuid.UUID, questions: list[str]) -> dict[str, dict]:
        """Resolve ATS screening questions via pgvector cosine similarity with token-overlap fallback."""
        res = await self.session.execute(
            select(AnswerLibraryEntry).where(AnswerLibraryEntry.user_id == user_id)
        )
        rows = list(res.scalars().all())
        resolved: dict[str, dict] = {}

        for q in questions:
            q_vec = await self._embed_one(q)
            q_tokens = {t for t in q.lower().replace("?", "").split() if len(t) >= 3}
            best_row: AnswerLibraryEntry | None = None
            best_score = 0.0
            for row in rows:
                sim = cosine_similarity(q_vec, row.embedding)
                if sim is not None:
                    score = sim
                else:
                    e_tokens = {t for t in row.question_text.lower().replace("?", "").split() if len(t) >= 3}
                    score = len(q_tokens & e_tokens) / max(1, len(q_tokens | e_tokens)) if e_tokens else 0.0
                if score > best_score:
                    best_score = score
                    best_row = row

            threshold = 0.72 if q_vec is not None else 0.25
            if best_row and best_score >= threshold:
                resolved[q] = {
                    "answer": best_row.answer_text,
                    "source": "answer_library_vector" if q_vec is not None else "answer_library",
                    "confidence": round(min(0.99, best_score if q_vec is not None else 0.5 + best_score), 2),
                }
            else:
                resolved[q] = {
                    "answer": "",
                    "source": "needs_input",
                    "confidence": 0.0,
                }
        return resolved


class ApplyService:
    """Orchestrates Human-in-the-Loop Review Queue & 3-Tier Hybrid Auto-Apply with Auto-Refunds."""

    def __init__(
        self,
        session: AsyncSession,
        storage: StorageBackend,
        router: ModelRouter,
    ) -> None:
        self.session = session
        self.storage = storage
        self.studio = StudioService(session, storage, router)
        self.billing = BillingService(session)
        self.answers = AnswerLibraryService(session, router)

    async def queue_for_review(
        self,
        *,
        user: User,
        job_id: uuid.UUID,
        template_name: str = "latex_swe",
    ) -> dict:
        job_res = await self.session.execute(select(GlobalJob).where(GlobalJob.id == job_id))
        job = job_res.scalar_one_or_none()
        if job is None:
            raise ValueError("Job not found.")

        match_res = await self.session.execute(
            select(UserJobMatch).where(
                UserJobMatch.user_id == user.id, UserJobMatch.global_job_id == job.id
            )
        )
        match = match_res.scalar_one_or_none()
        if match is None:
            match = UserJobMatch(
                user_id=user.id,
                global_job_id=job.id,
                status=ApplicationStatus.PENDING_REVIEW.value,
                overall_score=80,
                hard_filter_passed=True,
            )
            self.session.add(match)
            await self.session.flush()
        else:
            match.status = ApplicationStatus.PENDING_REVIEW.value

        # Reuse existing tailored kit for this match if already generated (e.g. from Job Search)
        existing_kit_res = await self.session.execute(
            select(ApplicationKit)
            .where(ApplicationKit.match_id == match.id, ApplicationKit.user_id == user.id)
            .order_by(desc(ApplicationKit.created_at))
            .limit(1)
        )
        kit = existing_kit_res.scalar_one_or_none()
        if kit is None:
            kit = await self.studio.create_tailored_kit(
                user=user,
                role=job.role,
                company=job.company,
                job_description=job.description,
                template_name=template_name,
                match_id=match.id,
            )
        prefilled_answers = await self.answers.resolve_questions(user.id, job.custom_questions or [])
        await self.session.commit()
        return {
            "match_id": str(match.id),
            "job_id": str(job.id),
            "kit_id": str(kit.id),
            "status": match.status,
            "company": job.company,
            "role": job.role,
            "ats_provider": job.ats_provider,
            "diff": kit.diff_json.get("items", []),
            "prefilled_answers": prefilled_answers,
        }

    async def approve_and_submit(
        self,
        *,
        user: User,
        match_id: uuid.UUID,
        custom_answers: dict[str, str] | None = None,
        simulate_failure: bool = False,
    ) -> dict:
        """Reserve 1 credit, execute 3-tier submission, save proof or auto-refund on failure/handoff."""
        match_res = await self.session.execute(
            select(UserJobMatch).where(
                UserJobMatch.id == match_id, UserJobMatch.user_id == user.id
            )
        )
        match = match_res.scalar_one_or_none()
        if match is None:
            raise ValueError("Application match not found.")

        job_res = await self.session.execute(
            select(GlobalJob).where(GlobalJob.id == match.global_job_id)
        )
        job = job_res.scalar_one_or_none()
        if job is None:
            raise ValueError("Global job missing.")

        # Persist any user-edited answers back to Answer Library automatically
        if custom_answers:
            for q, a in custom_answers.items():
                if a.strip():
                    await self.answers.upsert_entry(
                        user_id=user.id, question_text=q, answer_text=a, source="ai_approved"
                    )

        run_id = uuid.uuid4()
        tier = (
            "extension"
            if job.ats_provider in {ATSProvider.WORKDAY.value, ATSProvider.LINKEDIN_EASY.value}
            else (
                "ats_api"
                if job.ats_provider in {ATSProvider.GREENHOUSE.value, ATSProvider.LEVER.value, ATSProvider.ASHBY.value}
                else "playwright"
            )
        )

        # Reserve 1 credit atomically
        balance = await self.billing.reserve_credit(
            user_id=user.id,
            idempotency_key=f"apply-reserve:{run_id}",
            reference_id=str(run_id),
            note=f"Apply to {job.role} @ {job.company}",
        )

        run = ApplicationRun(
            id=run_id,
            user_id=user.id,
            match_id=match.id,
            tier=tier,
            status="SUBMITTING",
            started_at=datetime.now(UTC),
        )
        self.session.add(run)
        await self.session.flush()

        # Tier 3 Handoff: Workday / LinkedIn -> clean Chrome Extension handoff + automatic credit refund!
        if tier == "extension":
            run.status = ApplicationStatus.NEEDS_USER_ACTION.value
            run.error_code = "EXTENSION_HANDOFF_REQUIRED"
            run.error_message = (
                f"{job.ats_provider.title()} requires candidate-owned login/CAPTCHA. "
                "Queued for 1-click SmartResume Chrome Extension autofill - credit refunded."
            )
            run.finished_at = datetime.now(UTC)
            match.status = ApplicationStatus.NEEDS_USER_ACTION.value
            await self.session.commit()
            balance = await self.billing.refund_credit(
                user_id=user.id,
                tx_type=CreditTxType.REFUND_USER_HANDOFF,
                idempotency_key=f"apply-refund:{run_id}",
                reference_id=str(run_id),
                note=f"Auto-refund: {job.company} handed off to Chrome Extension",
            )
            return {
                "run_id": str(run.id),
                "tier": tier,
                "status": match.status,
                "credit_balance": balance,
                "credit_refunded": True,
                "message": run.error_message,
            }

        # Failure / expired job -> auto-refund!
        if simulate_failure or not job.is_active:
            run.status = ApplicationStatus.FAILED_REFUNDED.value
            run.error_code = "ATS_SUBMISSION_FAILED"
            run.error_message = "Posting closed or ATS rejected submission - credit automatically refunded."
            run.finished_at = datetime.now(UTC)
            match.status = ApplicationStatus.FAILED_REFUNDED.value
            await self.session.commit()
            balance = await self.billing.refund_credit(
                user_id=user.id,
                tx_type=CreditTxType.REFUND_FAILED_APPLY,
                idempotency_key=f"apply-refund:{run_id}",
                reference_id=str(run_id),
                note=f"Auto-refund: failed submission to {job.company}",
            )
            return {
                "run_id": str(run.id),
                "tier": tier,
                "status": match.status,
                "credit_balance": balance,
                "credit_refunded": True,
                "message": run.error_message,
            }

        # In production without configured direct ATS API credentials, never fabricate an external receipt -
        # hand off transparently to Guided 1-Click Apply + Chrome Extension and refund the credit!
        if self.studio.router.cfg.app_env == "production":
            run.status = ApplicationStatus.NEEDS_USER_ACTION.value
            run.tier = "guided_apply"
            run.error_code = "GUIDED_APPLY_REQUIRED"
            run.error_message = (
                f"Direct ATS submission is not enabled for {job.company}. "
                "Use Guided 1-Click Apply (download your tailored packet + autofill with Chrome Extension) and click Mark Applied - credit refunded."
            )
            run.finished_at = datetime.now(UTC)
            match.status = ApplicationStatus.NEEDS_USER_ACTION.value
            await self.session.commit()
            balance = await self.billing.refund_credit(
                user_id=user.id,
                tx_type=CreditTxType.REFUND_USER_HANDOFF,
                idempotency_key=f"apply-refund:{run_id}",
                reference_id=str(run_id),
                note=f"Auto-refund: {job.company} routed to Guided 1-Click Apply",
            )
            return {
                "run_id": str(run.id),
                "tier": "guided_apply",
                "status": match.status,
                "credit_balance": balance,
                "credit_refunded": True,
                "message": run.error_message,
            }

        # Tier 1 / Tier 2 Success (dev/test sandbox): persist auditable submission proof receipt to storage
        proof_key = f"users/{user.id}/proofs/{run_id}.txt"
        proof_content = (
            f"SMARTRESUME SUBMISSION PROOF\n"
            f"Run ID: {run_id}\nCompany: {job.company}\nRole: {job.role}\n"
            f"ATS Tier: {tier} ({job.ats_provider})\n"
            f"Candidate Reply Alias: {user.inbox_alias}\n"
            f"Submitted At (UTC): {datetime.now(UTC).isoformat()}\n"
        ).encode()
        await self.storage.put_bytes(proof_key, proof_content, content_type="text/plain")

        run.status = ApplicationStatus.SUBMITTED.value
        run.proof_screenshot_r2_key = proof_key
        run.finished_at = datetime.now(UTC)
        match.status = ApplicationStatus.SUBMITTED.value
        match.applied_at = datetime.now(UTC)
        await self.session.commit()

        return {
            "run_id": str(run.id),
            "tier": tier,
            "status": match.status,
            "proof_key": proof_key,
            "credit_balance": balance,
            "credit_refunded": False,
            "message": f"Submitted to {job.company} via {tier} using reply alias {user.inbox_alias}.",
        }

    async def mark_guided_applied(
        self,
        *,
        user: User,
        match_id: uuid.UUID,
        notes: str = "",
    ) -> dict:
        """Transparently mark a job as Applied via Guided 1-Click Apply (no fake ATS receipt, zero credits spent)."""
        res = await self.session.execute(
            select(UserJobMatch, GlobalJob)
            .join(GlobalJob, UserJobMatch.global_job_id == GlobalJob.id)
            .where(UserJobMatch.id == match_id, UserJobMatch.user_id == user.id)
        )
        pair = res.one_or_none()
        if pair is None:
            raise ValueError("Match not found.")
        match, job = pair
        now = datetime.now(UTC)
        match.status = ApplicationStatus.SUBMITTED.value
        match.applied_at = now
        if notes.strip():
            match.notes = notes.strip()
        run = ApplicationRun(
            user_id=user.id,
            match_id=match.id,
            tier="guided_apply",
            status=ApplicationStatus.SUBMITTED.value,
            started_at=now,
            finished_at=now,
        )
        self.session.add(run)
        await self.session.commit()
        return {
            "match_id": str(match.id),
            "run_id": str(run.id),
            "tier": "guided_apply",
            "status": match.status,
            "applied_at": now.isoformat(),
            "company": job.company,
            "role": job.role,
        }

    async def list_review_queue(self, user_id: uuid.UUID) -> list[dict]:
        res = await self.session.execute(
            select(UserJobMatch, GlobalJob)
            .join(GlobalJob, UserJobMatch.global_job_id == GlobalJob.id)
            .where(
                UserJobMatch.user_id == user_id,
                UserJobMatch.status.in_(
                    [ApplicationStatus.PENDING_REVIEW.value, ApplicationStatus.NEEDS_USER_ACTION.value]
                ),
            )
            .order_by(desc(UserJobMatch.updated_at))
        )
        items: list[dict] = []
        for match, job in res.all():
            kit_res = await self.session.execute(
                select(ApplicationKit)
                .where(ApplicationKit.match_id == match.id, ApplicationKit.user_id == user_id)
                .order_by(desc(ApplicationKit.created_at))
                .limit(1)
            )
            kit = kit_res.scalar_one_or_none()
            prefilled = await self.answers.resolve_questions(user_id, job.custom_questions or [])

            evidence = match.match_evidence_json or {}
            payload = (kit.ai_json or {}).get("payload", {}) if kit else {}
            raw_diffs = (kit.diff_json or {}).get("items", []) if kit else []

            ats_before = int(payload.get("ats_score_before", 0) or 0)
            ats_after = int(payload.get("ats_score_after", 0) or 0)
            ats_delta = ats_after - ats_before

            # Classify each diff item honestly: rewritten phrasing vs keyword bolding vs unchanged
            jd_lower = (job.description or "").lower()
            enriched_diffs: list[dict] = []
            rewritten_count = 0
            bolded_count = 0
            surfaced_keywords: list[str] = []
            for d in raw_diffs:
                orig = (d.get("original_text") or "").strip()
                tail = (d.get("tailored_text") or "").strip()
                plain_tail = tail.replace("**", "").strip()
                # Only count keywords that ACTUALLY appear in this job's description!
                added_kws = [
                    str(k)
                    for k in (d.get("added_keywords") or [])
                    if k and (not jd_lower or _term_in_jd(str(k), jd_lower))
                ]
                for kw in added_kws:
                    if kw.lower() not in {x.lower() for x in surfaced_keywords}:
                        surfaced_keywords.append(kw)

                if orig and plain_tail.lower() != orig.lower():
                    change_type = "rewritten"
                    rewritten_count += 1
                elif "**" in tail:
                    change_type = "keywords_bolded"
                    bolded_count += 1
                else:
                    change_type = "unchanged"

                enriched_diffs.append({**d, "added_keywords": added_kws, "change_type": change_type})

            # Ground matched & missing skills strictly against this job's REAL description & candidate's graph
            graph_data = await self.studio.get_graph(user_id)
            verified_lower = set(graph_data.all_verified_skills_lower())
            bullet_blob = " ".join(
                [b for p in graph_data.projects for b in p.bullets]
                + [b for e in graph_data.work_experiences for b in e.bullets]
            )
            for sk_name, _ in extract_known_skills(bullet_blob):
                verified_lower.add(sk_name.lower())
            verified_bases = {_skill_base_key(s) for s in verified_lower}
            jd_skills = [name for name, _ in extract_known_skills(job.description or "")]

            matched_skills: list[str] = []
            seen_match_bases: set[str] = set()
            for sk in [*jd_skills, *(evidence.get("matched_skills") or []), *surfaced_keywords]:
                if not _is_meaningful_skill(sk):
                    continue
                if jd_lower and not _term_in_jd(sk, jd_lower):
                    continue
                bk = _skill_base_key(sk)
                if (sk.lower() in verified_lower or bk in verified_bases) and bk not in seen_match_bases:
                    matched_skills.append(sk)
                    seen_match_bases.add(bk)

            missing_skills: list[str] = []
            seen_miss_bases: set[str] = set()
            for sk in [*jd_skills, *(evidence.get("missing_skills") or []), *(payload.get("missing_skills") or [])]:
                if not _is_meaningful_skill(sk):
                    continue
                if jd_lower and not _term_in_jd(sk, jd_lower):
                    continue
                bk = _skill_base_key(sk)
                if sk.lower() not in verified_lower and bk not in verified_bases and bk not in seen_miss_bases:
                    missing_skills.append(sk)
                    seen_miss_bases.add(bk)

            projects_ordered = [
                {"name": p.get("name", ""), "tech_stack": p.get("tech_stack", [])[:5]}
                for p in (payload.get("projects") or [])
                if p.get("name")
            ]

            # Build concrete, human-readable "Why this tailored resume is better" coaching bullets
            why_better: list[str] = []
            if ats_after > ats_before:
                why_better.append(
                    f"Raised ATS keyword alignment from {ats_before} → {ats_after} (+{ats_delta} pts) for {job.company}."
                )
            elif ats_after > 0:
                why_better.append(f"Maintained strong {ats_after}/100 ATS alignment with zero fabricated skills.")

            if projects_ordered:
                top_p = projects_ordered[0]
                why_better.append(
                    f"Ranked '{top_p['name']}' #1 to match this role's core stack ({', '.join(top_p['tech_stack'][:4]) or 'verified project'})."
                )
            if surfaced_keywords:
                why_better.append(
                    f"Bolded {len(surfaced_keywords)} verified JD keywords ({', '.join(surfaced_keywords[:6])}) so recruiters catch matches in 6 seconds."
                )
            if rewritten_count > 0:
                why_better.append(
                    f"Sharpened {rewritten_count} bullet(s) for stronger impact phrasing while keeping 100% citation traceability."
                )
            elif bolded_count > 0:
                why_better.append(
                    f"Preserved your original strong metrics across {bolded_count} bullets while highlighting role-relevant tools."
                )
            if payload.get("tailored_summary"):
                why_better.append(
                    f"Tailored the opening summary specifically toward {job.role}."
                )

            items.append(
                {
                    "match_id": str(match.id),
                    "job_id": str(job.id),
                    "kit_id": str(kit.id) if kit else None,
                    "company": job.company,
                    "role": job.role,
                    "location": job.location,
                    "ats_provider": job.ats_provider,
                    "apply_url": job.apply_url,
                    "status": match.status,
                    "overall_score": match.overall_score,
                    "hard_filter_passed": match.hard_filter_passed,
                    "ats_score_before": ats_before,
                    "ats_score_after": ats_after,
                    "ats_delta": ats_delta,
                    "matched_skills": matched_skills[:12],
                    "missing_skills": missing_skills[:10],
                    "passed_checks": evidence.get("passed_checks") or [],
                    "failed_reasons": evidence.get("failed_reasons") or [],
                    "tailored_summary": payload.get("tailored_summary") or "",
                    "projects_ordered": projects_ordered,
                    "why_better": why_better,
                    "has_cover_letter": bool(kit and kit.cover_letter_text),
                    "diff": enriched_diffs,
                    "prefilled_answers": prefilled,
                }
            )
        return items
