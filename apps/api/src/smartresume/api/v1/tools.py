"""Public zero-signup SEO micro-tools & <60s Instant-Value Multi-Industry Preview endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field

from smartresume.ai.router import ModelRouter
from smartresume.ai.tailor import TailorEngine, scan_resume_ats
from smartresume.api.deps import get_model_router, read_upload_bounded
from smartresume.api.rate_limit import rate_limit
from smartresume.documents.renderer import render_cover_letter_pdf, render_resume_html
from smartresume.domain.experience import ATSScanResult
from smartresume.integrations.enrichers import (
    extract_text_from_cv_bytes,
    image_mime_type,
    is_image_resume,
    parse_cv_text_deterministic,
)

router = APIRouter(prefix="/tools", tags=["public_tools"])


def _public_free_router(router_ai: ModelRouter) -> ModelRouter:
    """Keep anonymous/no-login public tools on free Gemini keys so they never spend paid DeepSeek credits."""
    if router_ai.cfg.primary_llm_provider == "deepseek" and router_ai.cfg.all_gemini_api_keys:
        free_cfg = router_ai.cfg.model_copy(
            update={
                "primary_llm_provider": "gemini",
                "deepseek_api_key": "",
                "default_strong_model": router_ai.cfg.default_fast_model,
            }
        )
        return ModelRouter(free_cfg)
    return router_ai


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


class PublicCoverLetterPdfRequest(BaseModel):
    body: str = Field(..., min_length=20, max_length=20000)


class BulletRewriteRequest(BaseModel):
    bullet: str = Field(..., min_length=10, max_length=600)
    target_role: str = Field(default="Software Engineer")
    job_description: str = Field(default="")


class InstantPreviewRequest(BaseModel):
    resume_text: str = Field(..., min_length=30)
    target_role: str = Field(default="Backend Software Engineer")
    company: str = Field(default="Target Company")
    job_description: str = Field(default="")
    template_name: Literal["latex_swe", "harvard", "modern", "classic"] = "latex_swe"


def _default_jd_for_role(role: str) -> str:
    low = role.lower()
    if any(k in low for k in ("retail", "store", "operations", "sales associate", "merchandising")):
        return (
            f"We are hiring a {role} to drive inventory accuracy, order fulfillment, replenishment, "
            "floor set execution, merchandising presentation, POS operations, and exceptional customer service."
        )
    if any(k in low for k in ("nurse", "clinical", "healthcare", "medical")):
        return (
            f"We are hiring a {role} skilled in patient care, clinical documentation, EHR charting, "
            "medication administration, triage, and interdisciplinary care coordination."
        )
    if any(k in low for k in ("marketing", "growth", "sales", "account")):
        return (
            f"We are hiring a {role} experienced in campaign strategy, CRM pipeline management, "
            "analytics, customer acquisition, stakeholder communication, and revenue growth."
        )
    return (
        f"We are hiring a {role} experienced in Python, TypeScript, FastAPI, React, "
        "PostgreSQL, Redis, Docker, and distributed APIs. Remote."
    )


async def _build_instant_preview(
    *,
    resume_text: str,
    target_role: str,
    company: str,
    job_description: str,
    template_name: str,
    router_ai: ModelRouter,
) -> dict:
    engine = TailorEngine(router_ai)
    graph, _parse_model = await engine.parse_cv_to_graph(resume_text)
    effective_jd = job_description.strip() if len(job_description.strip()) >= 30 else _default_jd_for_role(target_role)
    effective_company = company.strip() or "Target Company"

    tailored, diffs, model_used = await engine.tailor_resume(
        graph=graph,
        role=target_role,
        company=effective_company,
        job_description=effective_jd,
    )
    contact = {
        "full_name": (graph.contact.full_name if graph.contact and graph.contact.full_name else "Candidate"),
        "email": graph.contact.email if graph.contact else "",
        "phone": graph.contact.phone if graph.contact else "",
        "location": graph.contact.location if graph.contact else "",
        "github_url": graph.contact.github_url if graph.contact else "",
        "linkedin_url": graph.contact.linkedin_url if graph.contact else "",
        "portfolio_url": graph.contact.portfolio_url if graph.contact else "",
    }
    html_preview = render_resume_html(contact, tailored, template_name=template_name)
    scan_after = scan_resume_ats(
        " ".join(
            [tailored.tailored_summary]
            + [s for sks in tailored.skills_by_category.values() for s in sks]
            + [b.text.replace("**", "") for e in tailored.experiences for b in e.bullets]
            + [b.text.replace("**", "") for p in tailored.projects for b in p.bullets]
        ),
        effective_jd,
    )
    verified_skills = [s.name for s in graph.skills]
    matched_skills = scan_after.matched_keywords[:12]
    matched_lower = {s.lower() for s in matched_skills}
    missing_skills = [m for m in tailored.missing_skills if m.lower() not in matched_lower][:10]
    return {
        "model_used": model_used,
        "extracted_resume_text": resume_text[:10000],
        "verified_skills_found": verified_skills,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "ats_score_before": tailored.ats_score_before,
        "ats_score_after": tailored.ats_score_after,
        "html_preview": html_preview,
        "tailored_diff_preview": [d.model_dump() for d in diffs[:8]],
        # Backwards-compatible summary list for existing API consumers
        "sample_matches": [
            {
                "company": effective_company,
                "role": target_role,
                "salary": "See posting",
                "work_mode": "Target Role",
                "score": max(tailored.ats_score_after, 60),
                "matched_skills": matched_skills[:6] or verified_skills[:5],
                "missing_skills": missing_skills[:4],
            },
            {
                "company": "Benchmark Role",
                "role": f"Senior {target_role}",
                "salary": "Market range",
                "work_mode": "Hybrid / Remote",
                "score": max(tailored.ats_score_after - 6, 54),
                "matched_skills": verified_skills[:4],
                "missing_skills": missing_skills[:4],
            },
        ],
    }


@router.post(
    "/ats-scan",
    response_model=ATSScanResult,
    dependencies=[Depends(rate_limit("tools_ats", limit=40, window_seconds=60))],
)
async def public_ats_scan(payload: ATSScanRequest) -> ATSScanResult:
    """Zero-signup ATS resume compatibility & keyword gap scan."""
    return scan_resume_ats(payload.resume_text, payload.job_description)


@router.post(
    "/ats-scan-file",
    response_model=ATSScanResult,
    dependencies=[Depends(rate_limit("tools_ats_file", limit=15, window_seconds=60))],
)
async def public_ats_scan_file(
    file: UploadFile = File(...),
    job_description: str = Form(..., min_length=30),
    router_ai: ModelRouter = Depends(get_model_router),
) -> ATSScanResult:
    data = await read_upload_bounded(file)
    fname = file.filename or "resume.txt"
    if is_image_resume(fname):
        try:
            text = await router_ai.extract_text_from_image(data, mime_type=image_mime_type(fname))
        except RuntimeError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    else:
        text = extract_text_from_cv_bytes(fname, data)
    if len(text.strip()) < 20:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Could not read text from uploaded file.")
    return scan_resume_ats(text, job_description)


@router.post(
    "/cover-letter",
    dependencies=[Depends(rate_limit("tools_cover", limit=6, window_seconds=60))],
)
async def public_cover_letter(
    payload: PublicCoverLetterRequest,
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    graph = parse_cv_text_deterministic(payload.experience_summary)
    out = await TailorEngine(_public_free_router(router_ai)).generate_cover_letter(
        graph=graph,
        candidate_name=payload.candidate_name,
        role=payload.role,
        company=payload.company,
        job_description=payload.job_description,
        tone=payload.tone,
    )
    return out.model_dump()


@router.post(
    "/cover-letter/pdf",
    dependencies=[Depends(rate_limit("tools_cover_pdf", limit=20, window_seconds=60))],
)
async def public_cover_letter_pdf(payload: PublicCoverLetterPdfRequest) -> Response:
    pdf_bytes = render_cover_letter_pdf(payload.body)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="smartresume_cover_letter.pdf"'},
    )


@router.post(
    "/bullet-rewriter",
    dependencies=[Depends(rate_limit("tools_bullet", limit=10, window_seconds=60))],
)
async def public_bullet_rewriter(
    payload: BulletRewriteRequest,
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    variants = await TailorEngine(_public_free_router(router_ai)).rewrite_single_bullet(
        bullet_text=payload.bullet,
        original_text=payload.bullet,
        role=payload.target_role,
        company="Target Company",
        job_description=payload.job_description or _default_jd_for_role(payload.target_role),
        instruction="Rewrite into 3 high-impact, truthful resume bullet variations.",
    )
    return {
        "original": payload.bullet,
        "xyz_rewrites": variants,
    }


@router.post(
    "/instant-preview",
    dependencies=[Depends(rate_limit("tools_preview", limit=6, window_seconds=60))],
)
async def instant_onboarding_preview(
    payload: InstantPreviewRequest,
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    """Instant-value <60s onboarding: parse CV -> live 1-page HTML preview + side-by-side diff BEFORE signup."""
    return await _build_instant_preview(
        resume_text=payload.resume_text,
        target_role=payload.target_role,
        company=payload.company,
        job_description=payload.job_description,
        template_name=payload.template_name,
        router_ai=_public_free_router(router_ai),
    )


@router.post(
    "/instant-preview-file",
    dependencies=[Depends(rate_limit("tools_preview_file", limit=5, window_seconds=60))],
)
async def instant_onboarding_preview_file(
    file: UploadFile = File(...),
    target_role: str = Form(default="Target Role"),
    company: str = Form(default="Target Company"),
    job_description: str = Form(default=""),
    template_name: Literal["latex_swe", "harvard", "modern", "classic"] = Form(default="latex_swe"),
    router_ai: ModelRouter = Depends(get_model_router),
) -> dict:
    data = await read_upload_bounded(file)
    fname = file.filename or "resume.txt"
    if is_image_resume(fname):
        try:
            text = await router_ai.extract_text_from_image(data, mime_type=image_mime_type(fname))
        except RuntimeError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    else:
        text = extract_text_from_cv_bytes(fname, data)
    if len(text.strip()) < 30:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not extract enough text from that file. Please upload a text-selectable PDF, DOCX, TXT, or clear resume image.",
        )
    return await _build_instant_preview(
        resume_text=text,
        target_role=target_role,
        company=company,
        job_description=job_description,
        template_name=template_name,
        router_ai=_public_free_router(router_ai),
    )
