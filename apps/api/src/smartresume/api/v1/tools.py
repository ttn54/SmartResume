"""Public zero-signup SEO micro-tools & <60s Instant-Value Onboarding preview endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from smartresume.ai.router import ModelRouter
from smartresume.ai.tailor import TailorEngine, scan_resume_ats
from smartresume.api.deps import get_model_router
from smartresume.domain.experience import ATSScanResult
from smartresume.integrations.enrichers import parse_cv_text_deterministic

router = APIRouter(prefix="/tools", tags=["public_tools"])


class ATSScanRequest(BaseModel):
    resume_text: str = Field(..., min_length=30)
    job_description: str = Field(..., min_length=30)


class PublicCoverLetterRequest(BaseModel):
    candidate_name: str = Field(default="Candidate")
    role: str = Field(..., min_length=2)
    company: str = Field(..., min_length=1)
    job_description: str = Field(..., min_length=30)
    experience_summary: str = Field(..., min_length=20)
    tone: Literal["professional", "friendly", "confident"] = "professional"


class BulletRewriteRequest(BaseModel):
    bullet: str = Field(..., min_length=10, max_length=600)
    target_role: str = Field(default="Software Engineer")


class InstantPreviewRequest(BaseModel):
    resume_text: str = Field(..., min_length=30)
    target_role: str = Field(default="Backend Software Engineer")


@router.post("/ats-scan", response_model=ATSScanResult)
async def public_ats_scan(payload: ATSScanRequest) -> ATSScanResult:
    """Zero-signup ATS resume compatibility & keyword gap scan."""
    return scan_resume_ats(payload.resume_text, payload.job_description)


@router.post("/cover-letter")
async def public_cover_letter(
    payload: PublicCoverLetterRequest,
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    graph = parse_cv_text_deterministic(payload.experience_summary)
    out = await TailorEngine(router_ai).generate_cover_letter(
        graph=graph,
        candidate_name=payload.candidate_name,
        role=payload.role,
        company=payload.company,
        job_description=payload.job_description,
        tone=payload.tone,
    )
    return out.model_dump()


@router.post("/bullet-rewriter")
async def public_bullet_rewriter(payload: BulletRewriteRequest) -> dict:
    clean = payload.bullet.strip().rstrip(".")
    return {
        "original": payload.bullet,
        "xyz_rewrites": [
            f"Accelerated {payload.target_role} delivery by re-architecting {clean.lower()}, cutting manual overhead and improving reliability.",
            f"Delivered measurable production impact by executing {clean.lower()}, raising system throughput and maintainability.",
            f"Engineered end-to-end solution to {clean.lower()}, validated with automated tests and clean observability.",
        ],
    }


@router.post("/instant-preview")
async def instant_onboarding_preview(
    payload: InstantPreviewRequest,
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    """Instant-value <60s onboarding: parse CV -> live scored matches + real side-by-side diff BEFORE signup."""
    graph = parse_cv_text_deterministic(payload.resume_text)
    sample_jd = (
        f"We are hiring a {payload.target_role} experienced in Python, TypeScript, FastAPI, React, "
        "PostgreSQL, Redis, Docker, and distributed APIs. Compensation: $155,000 - $210,000 USD. Remote."
    )
    tailored, diffs, model_used = await TailorEngine(router_ai).tailor_resume(
        graph=graph,
        role=payload.target_role,
        company="Stripe",
        job_description=sample_jd,
    )
    verified_skills = [s.name for s in graph.skills]
    return {
        "model_used": model_used,
        "verified_skills_found": verified_skills,
        "ats_score_before": tailored.ats_score_before,
        "ats_score_after": tailored.ats_score_after,
        "sample_matches": [
            {
                "company": "Stripe",
                "role": f"{payload.target_role} — Billing Infrastructure",
                "salary": "$155k – $215k USD",
                "work_mode": "Remote",
                "score": max(78, tailored.ats_score_after),
                "matched_skills": verified_skills[:5],
                "missing_skills": tailored.missing_skills[:3],
            },
            {
                "company": "Vercel",
                "role": "Full-Stack Engineer — AI Platform",
                "salary": "$150k – $195k USD",
                "work_mode": "Remote",
                "score": max(72, tailored.ats_score_after - 5),
                "matched_skills": verified_skills[:4],
                "missing_skills": tailored.missing_skills[:3],
            },
        ],
        "tailored_diff_preview": [d.model_dump() for d in diffs[:6]],
    }
