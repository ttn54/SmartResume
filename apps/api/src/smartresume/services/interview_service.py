"""Ledger-grounded AI Mock Interviewer with STAR rubric grading."""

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


class InterviewQuestionBank(BaseModel):
    questions: list[str] = Field(..., min_length=3, max_length=6)


class AnswerEvaluation(BaseModel):
    overall_score: int = Field(..., ge=0, le=100)
    star_breakdown: dict[str, int]
    strengths: list[str]
    improvements: list[str]
    suggested_upgrade: str
    next_question: str


def _deterministic_questions(role: str, company: str, graph: ExperienceGraphData) -> list[str]:
    top_project = graph.projects[0].name if graph.projects else "your most complex technical project"
    top_skill = graph.skills[0].name if graph.skills else "your primary stack"
    return [
        f"Walk me through the architecture of {top_project} and the hardest trade-off you had to make.",
        "Tell me about a time a production bug or tight deadline threatened delivery — how did you resolve it?",
        f"For the {role} role at {company}, how would you design a scalable system using {top_skill}?",
        "Describe a disagreement with a teammate or stakeholder and how you reached alignment.",
    ]


def _evaluate_deterministic(question: str, answer: str, next_q: str) -> AnswerEvaluation:
    words = answer.split()
    wc = len(words)
    low = answer.lower()

    has_situation = any(w in low for w in ("when", "at ", "during", "while", "context", "team"))
    has_action = any(w in low for w in ("built", "designed", "implemented", "led", "refactored", "migrated", "optimized", "created"))
    has_result = bool(re.search(r"\d+[%xX+]|\$\d+|reduced|improved|increased|saved|eliminated|shipped", low))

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
        improvements.append("Lead with explicit personal actions ('I architected...', 'I benchmarked...').")

    if has_result:
        strengths.append("Includes concrete measurable outcome/impact.")
    else:
        improvements.append("Add a quantified Result (latency %, error rate drop, revenue, or hours saved).")

    if wc < 40:
        improvements.append("Expand to ~80–140 words so the interviewer gets clear STAR structure.")
    else:
        strengths.append("Concise, well-paced answer length.")

    upgrade = (
        f"Situation: Set 1 sentence of context. Action: {answer.strip()[:140]}... "
        "Result: Close with a specific metric (e.g., cut p95 latency by 40% and eliminated manual toil)."
    )
    return AnswerEvaluation(
        overall_score=overall,
        star_breakdown={"situation": s_score, "task": t_score, "action": a_score, "result": r_score},
        strengths=strengths or ["Clear baseline response."],
        improvements=improvements,
        suggested_upgrade=upgrade,
        next_question=next_q,
    )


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
        jd_context = ""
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
                jd_context = str(kit.ai_json.get("job_description") or "")[:3000]
                if match_id is None and kit.match_id:
                    match_id = kit.match_id

        questions = _deterministic_questions(role, company, graph)
        model_used = "deterministic-offline"
        if self._has_live_llm():
            try:
                bank, meta = await self.router.generate_structured(
                    system_prompt=(
                        "You are a senior hiring manager conducting a realistic technical & behavioral interview. "
                        "Generate 4 sharp, specific interview questions tailored to the target company, role, job description, and "
                        "the candidate's actual projects/experience from their ExperienceGraph."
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
                    questions = bank.questions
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
        candidate_turns = [t["content"] for t in (sess.turns_json or []) if t.get("role") == "candidate"]
        highlight = (
            candidate_turns[-1][:180].rstrip(".")
            if candidate_turns
            else f"how my background aligns with the {role} role"
        )
        subject = f"Thank you — {role} interview at {company}"
        body = (
            f"Hi {interviewer_name},\n\n"
            f"Thank you for taking the time to speak with me about the {role} position at {company}. "
            f"I really enjoyed our conversation and learning more about the team's priorities.\n\n"
            f"Reflecting on our discussion — especially regarding {highlight} — made me even more excited about "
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

        last_q = next((t["content"] for t in reversed(turns) if t["role"] == "interviewer"), "Tell me about yourself.")
        next_idx = len(scores) + 1
        fallback_next_q = q_bank[next_idx] if next_idx < len(q_bank) else "Do you have any questions for our engineering team?"

        evaluation = _evaluate_deterministic(last_q, answer_text, fallback_next_q)
        if self._has_live_llm():
            try:
                evaluation, llm_meta = await self.router.generate_structured(
                    system_prompt=(
                        "You are an expert Staff Engineer & interview coach grading a candidate's response. "
                        "Score 0-100 across STAR (`situation`, `task`, `action`, `result`), list 2-3 specific strengths, "
                        "2-3 crisp improvements, rewrite a stronger grounded `suggested_upgrade` using ONLY facts the "
                        "candidate mentioned, and ask a sharp follow-up or next question."
                    ),
                    user_prompt=(
                        f"TARGET: {meta.get('target_role')} @ {meta.get('company')}\n"
                        f"QUESTION: {last_q}\n"
                        f"CANDIDATE ANSWER:\n{answer_text}\n\n"
                        f"SUGGESTED NEXT QUESTION IF TOPIC COMPLETE: {fallback_next_q}"
                    ),
                    response_model=AnswerEvaluation,
                    tier="fast",
                    temperature=0.3,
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
        sess.turns_json = turns
        sess.rubric_scores_json = meta
        await self.session.commit()
        await self.session.refresh(sess)
        return {"session": self._serialize(sess), "evaluation": evaluation.model_dump()}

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
        return {
            "id": str(sess.id),
            "mode": sess.mode,
            "target_role": meta.get("target_role", ""),
            "company": meta.get("company", ""),
            "average_score": meta.get("average_score", 0),
            "turns": sess.turns_json or [],
            "created_at": sess.created_at.isoformat(),
        }
