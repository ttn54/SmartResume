"""Ledger-grounded multi-industry AI Mock Interviewer with STAR rubric grading & completion scorecard."""

from __future__ import annotations

import re
import uuid

import structlog
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.db.models import ApplicationKit, ExperienceGraph, InterviewSession
from smartresume.domain.experience import ExperienceGraphData

logger = structlog.get_logger(__name__)


def _scrub_em_dash(text: str) -> str:
    if "\u2014" not in (text or ""):
        return text or ""
    return re.sub(r"\s*\u2014\s*", " - ", text).strip()


class InterviewQuestionBank(BaseModel):
    questions: list[str] = Field(..., min_length=3, max_length=6)


class AnswerEvaluation(BaseModel):
    overall_score: int = Field(..., ge=0, le=100)
    star_breakdown: dict[str, int]
    strengths: list[str]
    improvements: list[str]
    suggested_upgrade: str
    next_question: str


class ThankYouEmailOutput(BaseModel):
    subject: str = Field(..., min_length=5, max_length=180)
    body: str = Field(..., min_length=40, max_length=3000)


def _deterministic_questions(role: str, company: str, graph: ExperienceGraphData) -> list[str]:
    if graph.work_experiences:
        w = graph.work_experiences[0]
        anchor = f"your role as {w.title} at {w.company}"
    elif graph.projects:
        anchor = f"your project {graph.projects[0].name}"
    else:
        anchor = "your most impactful recent experience"
    top_skill = graph.skills[0].name if graph.skills else "your core expertise"
    return [
        f"Walk me through {anchor} and the hardest decision or trade-off you had to make.",
        "Tell me about a time an unexpected setback or tight deadline threatened a key goal - what did you do and what was the outcome?",
        f"For the {role} role at {company}, how would you apply {top_skill} in your first 90 days to create measurable impact?",
        "Describe a disagreement with a teammate, manager, or stakeholder and how you reached alignment.",
    ]


def _evaluate_deterministic(question: str, answer: str, next_q: str) -> AnswerEvaluation:
    words = answer.split()
    wc = len(words)
    low = answer.lower()

    has_situation = any(w in low for w in ("when", "at ", "during", "while", "context", "team", "project", "role"))
    has_action = any(
        w in low
        for w in (
            "built",
            "designed",
            "implemented",
            "led",
            "managed",
            "created",
            "improved",
            "coordinated",
            "analyzed",
            "resolved",
            "optimized",
            "delivered",
        )
    )
    has_result = bool(re.search(r"\d+[%xX+]|\$\d+|reduced|improved|increased|saved|eliminated|shipped|achieved", low))

    s_score = 85 if has_situation else 55
    t_score = 80 if wc >= 35 else 55
    a_score = 90 if has_action else 60
    r_score = 92 if has_result else 50
    overall = int((s_score + t_score + a_score + r_score) / 4)

    strengths: list[str] = []
    improvements: list[str] = []
    if has_action:
        strengths.append("Strong ownership verbs showing direct execution.")
    else:
        improvements.append("Lead with explicit personal actions ('I led...', 'I designed...', 'I resolved...').")

    if has_result:
        strengths.append("Includes concrete measurable outcome/impact.")
    else:
        improvements.append("Add a quantified Result (percentage improvement, time saved, volume handled, or outcome).")

    if wc < 40:
        improvements.append("Expand to ~80–140 words so the interviewer gets a complete STAR story.")
    else:
        strengths.append("Well-paced answer length.")

    upgrade = (
        f"Situation: Set 1 sentence of context. Action: {answer.strip()[:140]}... "
        "Result: Close with a concrete metric or outcome that proves your impact."
    )
    return AnswerEvaluation(
        overall_score=overall,
        star_breakdown={"situation": s_score, "task": t_score, "action": a_score, "result": r_score},
        strengths=strengths or ["Clear baseline response."],
        improvements=improvements,
        suggested_upgrade=upgrade,
        next_question=next_q,
    )


def _compute_session_summary(turns: list[dict], scores: list[int], total_questions: int) -> dict | None:
    if not scores:
        return None
    avg = int(sum(scores) / len(scores))
    star_totals: dict[str, list[int]] = {"situation": [], "task": [], "action": [], "result": []}
    for t in turns:
        ev = t.get("evaluation")
        if isinstance(ev, dict) and isinstance(ev.get("star_breakdown"), dict):
            for k in star_totals:
                v = ev["star_breakdown"].get(k)
                if isinstance(v, (int, float)):
                    star_totals[k].append(int(v))
    star_avg = {k: int(sum(vals) / len(vals)) for k, vals in star_totals.items() if vals}
    if avg >= 85:
        verdict = "Strong Hire"
    elif avg >= 75:
        verdict = "Hire Ready"
    elif avg >= 62:
        verdict = "Close - Polish Metrics"
    else:
        verdict = "Needs STAR Practice"
    return {
        "verdict": verdict,
        "average_score": avg,
        "answered": len(scores),
        "total_questions": total_questions,
        "star_averages": star_avg,
    }


class InterviewService:
    def __init__(self, session: AsyncSession, router: ModelRouter) -> None:
        self.session = session
        self.router = router

    def _has_live_llm(self) -> bool:
        cfg = self.router.cfg
        if cfg.primary_llm_provider == "openrouter":
            return bool(cfg.openrouter_api_key)
        return bool(cfg.openai_api_key if cfg.primary_llm_provider == "openai" else cfg.gemini_api_key)

    async def start_session(
        self,
        *,
        user_id: uuid.UUID,
        role: str,
        company: str,
        mode: str = "mock",
        match_id: uuid.UUID | None = None,
        kit_id: uuid.UUID | None = None,
        job_description: str = "",
    ) -> dict:
        graph_res = await self.session.execute(
            select(ExperienceGraph).where(ExperienceGraph.user_id == user_id)
        )
        grow = graph_res.scalar_one_or_none()
        graph = (
            ExperienceGraphData.model_validate(grow.graph_json)
            if grow and grow.graph_json
            else ExperienceGraphData()
        )
        jd_context = (job_description or "").strip()[:3000]
        if kit_id is not None:
            k_res = await self.session.execute(
                select(ApplicationKit).where(
                    ApplicationKit.id == kit_id, ApplicationKit.user_id == user_id
                )
            )
            kit = k_res.scalar_one_or_none()
            if kit and kit.ai_json:
                role = kit.ai_json.get("role") or role
                company = kit.ai_json.get("company") or company
                if not jd_context:
                    jd_context = str(kit.ai_json.get("job_description") or "")[:3000]
                if match_id is None and kit.match_id:
                    match_id = kit.match_id

        questions = _deterministic_questions(role, company, graph)
        model_used = "deterministic-offline"
        if self._has_live_llm():
            try:
                bank, meta = await self.router.generate_structured(
                    system_prompt=(
                        f"You are an experienced hiring manager for the {role} role at {company}. "
                        "Generate 4 sharp, realistic domain-specific and behavioral interview questions tailored to the "
                        "target industry, job description, and the candidate's actual experience from their profile. "
                        "Never assume software engineering unless the role is in software/tech. "
                        "NEVER use em-dashes (U+2014); use commas, colons, or standard hyphens (-) instead."
                    ),
                    user_prompt=(
                        f"COMPANY: {company}\nROLE: {role}\n"
                        + (f"JOB DESCRIPTION:\n{jd_context}\n" if jd_context else "")
                        + f"CANDIDATE GRAPH:\n{graph.model_dump_json()[:6000]}"
                    ),
                    response_model=InterviewQuestionBank,
                    tier="fast",
                    temperature=0.4,
                )
                if bank.questions:
                    questions = [_scrub_em_dash(q) for q in bank.questions if (q or "").strip()]
                    model_used = meta.model_name
            except Exception as exc:
                logger.warning("interview_questions_llm_fallback", error=str(exc))

        first_q = questions[0]

        sess = InterviewSession(
            user_id=user_id,
            match_id=match_id,
            mode=mode,
            turns_json=[{"role": "interviewer", "content": first_q}],
            rubric_scores_json={
                "target_role": role,
                "company": company,
                "kit_id": str(kit_id) if kit_id else None,
                "model_used": model_used,
                "question_bank": questions,
                "scores": [],
                "is_completed": False,
            },
        )
        self.session.add(sess)
        await self.session.commit()
        await self.session.refresh(sess)
        return self._serialize(sess)

    async def generate_thank_you_email(
        self,
        *,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        candidate_name: str,
        interviewer_name: str = "Hiring Team",
    ) -> dict:
        res = await self.session.execute(
            select(InterviewSession).where(
                InterviewSession.id == session_id, InterviewSession.user_id == user_id
            )
        )
        sess = res.scalar_one_or_none()
        if sess is None:
            raise ValueError("Interview session not found.")
        meta = sess.rubric_scores_json or {}
        role = meta.get("target_role") or "the role"
        company = meta.get("company") or "your team"
        turns = list(sess.turns_json or [])
        candidate_turns = [t["content"] for t in turns if t.get("role") == "candidate"]

        if self._has_live_llm() and candidate_turns:
            try:
                transcript = "\n".join(
                    f"{t.get('role', '').upper()}: {str(t.get('content', ''))[:320]}"
                    for t in turns
                    if t.get("role") in {"interviewer", "candidate"}
                )[:3500]
                out, _ = await self.router.generate_structured(
                    system_prompt=(
                        "Write a concise, genuine post-interview thank-you email (120-180 words) grounded strictly in "
                        "the interview transcript. Never invent facts not stated by the candidate, and never use em-dashes (U+2014)."
                    ),
                    user_prompt=(
                        f"CANDIDATE: {candidate_name or 'Candidate'}\n"
                        f"INTERVIEWER: {interviewer_name}\n"
                        f"ROLE: {role} at {company}\n"
                        f"TRANSCRIPT:\n{transcript}"
                    ),
                    response_model=ThankYouEmailOutput,
                    tier="fast",
                    temperature=0.35,
                )
                return {
                    "subject": re.sub(r"\s*\u2014\s*", " - ", out.subject),
                    "body": re.sub(r"\s*\u2014\s*", " - ", out.body),
                }
            except Exception as exc:
                logger.warning("thank_you_llm_fallback", error=str(exc))

        highlight = (
            candidate_turns[-1][:180].rstrip(".")
            if candidate_turns
            else f"how my background aligns with the {role} role"
        )
        subject = f"Thank you - {role} interview at {company}"
        body = (
            f"Hi {interviewer_name},\n\n"
            f"Thank you for taking the time to speak with me about the {role} position at {company}. "
            f"I really enjoyed our conversation and learning more about the team's priorities.\n\n"
            f"Reflecting on our discussion - especially regarding {highlight} - made me even more excited about "
            f"contributing directly to {company}.\n\n"
            f"Please let me know if I can share any additional details or work samples. I look forward to next steps!\n\n"
            f"Warm regards,\n{candidate_name or 'Candidate'}"
        )
        return {"subject": subject, "body": body}

    async def submit_answer(
        self,
        *,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        answer_text: str,
    ) -> dict:
        res = await self.session.execute(
            select(InterviewSession).where(
                InterviewSession.id == session_id, InterviewSession.user_id == user_id
            )
        )
        sess = res.scalar_one_or_none()
        if sess is None:
            raise ValueError("Interview session not found.")

        turns = list(sess.turns_json or [])
        meta = dict(sess.rubric_scores_json or {})
        q_bank: list[str] = list(meta.get("question_bank") or [])
        scores: list[int] = list(meta.get("scores") or [])
        target_role = str(meta.get("target_role") or "Target Role")
        company = str(meta.get("company") or "the company")

        last_q = next((t["content"] for t in reversed(turns) if t["role"] == "interviewer"), "Tell me about yourself.")
        next_idx = len(scores) + 1
        completing_now = next_idx >= max(1, len(q_bank))
        fallback_next_q = (
            q_bank[next_idx]
            if next_idx < len(q_bank)
            else f"Great job completing all {len(q_bank)} questions for {target_role} at {company}! Review your STAR Scorecard above, or ask/practice any follow-up question below."
        )

        evaluation = _evaluate_deterministic(last_q, answer_text, fallback_next_q)
        if self._has_live_llm():
            try:
                evaluation, llm_meta = await self.router.generate_structured(
                    system_prompt=(
                        f"You are an expert hiring manager & interview coach for a {target_role} role at {company}. "
                        "Score 0-100 across STAR (`situation`, `task`, `action`, `result`), list 2-3 specific strengths, "
                        "2-3 crisp improvements, rewrite a stronger grounded `suggested_upgrade` using ONLY facts the "
                        "candidate mentioned, and provide the `next_question`. "
                        "NEVER use em-dashes (U+2014) anywhere; use commas, colons, or standard hyphens (-) instead."
                    ),
                    user_prompt=(
                        f"TARGET: {target_role} @ {company}\n"
                        f"QUESTION: {last_q}\n"
                        f"CANDIDATE ANSWER:\n{answer_text}\n\n"
                        + (
                            f"THIS WAS THE FINAL QUESTION. Set next_question to a brief encouraging wrap-up: {fallback_next_q}"
                            if completing_now
                            else f"NEXT QUESTION TO ASK: {fallback_next_q}"
                        )
                    ),
                    response_model=AnswerEvaluation,
                    tier="fast",
                    temperature=0.3,
                )
                evaluation = evaluation.model_copy(
                    update={
                        "strengths": [_scrub_em_dash(s) for s in evaluation.strengths],
                        "improvements": [_scrub_em_dash(s) for s in evaluation.improvements],
                        "suggested_upgrade": _scrub_em_dash(evaluation.suggested_upgrade),
                        "next_question": _scrub_em_dash(evaluation.next_question),
                    }
                )
                meta["model_used"] = llm_meta.model_name
            except Exception as exc:
                logger.warning("interview_grade_llm_fallback", error=str(exc))

        scores.append(evaluation.overall_score)

        turns.append({"role": "candidate", "content": answer_text})
        turns.append(
            {
                "role": "feedback",
                "content": evaluation.suggested_upgrade,
                "evaluation": evaluation.model_dump(),
            }
        )
        turns.append({"role": "interviewer", "content": evaluation.next_question})

        meta["scores"] = scores
        meta["average_score"] = int(sum(scores) / len(scores))
        meta["is_completed"] = len(scores) >= max(1, len(q_bank))
        sess.turns_json = turns
        sess.rubric_scores_json = meta
        await self.session.commit()
        await self.session.refresh(sess)
        return {"session": self._serialize(sess), "evaluation": evaluation.model_dump()}

    async def delete_session(self, *, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
        res = await self.session.execute(
            select(InterviewSession).where(
                InterviewSession.id == session_id, InterviewSession.user_id == user_id
            )
        )
        sess = res.scalar_one_or_none()
        if sess is None:
            raise ValueError("Interview session not found.")
        await self.session.delete(sess)
        await self.session.commit()

    async def list_sessions(self, user_id: uuid.UUID) -> list[dict]:
        res = await self.session.execute(
            select(InterviewSession)
            .where(InterviewSession.user_id == user_id)
            .order_by(desc(InterviewSession.created_at))
            .limit(20)
        )
        return [self._serialize(s) for s in res.scalars().all()]

    @staticmethod
    def _serialize(sess: InterviewSession) -> dict:
        meta = sess.rubric_scores_json or {}
        turns = list(sess.turns_json or [])
        scores = list(meta.get("scores") or [])
        q_bank = list(meta.get("question_bank") or [])
        total_q = max(len(q_bank), 4)
        is_completed = bool(meta.get("is_completed")) or len(scores) >= total_q
        return {
            "id": str(sess.id),
            "mode": sess.mode,
            "target_role": meta.get("target_role", ""),
            "company": meta.get("company", ""),
            "average_score": meta.get("average_score", 0),
            "answered_count": len(scores),
            "total_questions": total_q,
            "is_completed": is_completed,
            "summary": _compute_session_summary(turns, scores, total_q),
            "turns": turns,
            "created_at": sess.created_at.isoformat(),
        }
