"""Tests for Phase 5: public file-based 60s demo, cover letter PDF, ATS file scan, LLM bullet rewriter."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from smartresume.api import rate_limit as rl_mod


@pytest.mark.asyncio
async def test_phase5_public_demo_file_and_free_tools(client: AsyncClient) -> None:
    rl_mod.reset_in_memory_rate_limits()

    # 1. File-upload instant 60s preview (Retail Operations non-IT candidate!)
    retail_cv = (
        b"Jordan Lee\n"
        b"jordan@example.com | (555) 222-3333 | Burnaby, BC\n"
        b"SKILLS\n"
        b"Inventory Management, Order Fulfillment, Customer Service, POS Systems, Merchandising\n"
        b"EXPERIENCE\n"
        b"Sales Associate - Sporting Goods Co. | 2024 - Present\n"
        b"- Assisted 60+ athletes daily, maintained 99% inventory accuracy, and executed seasonal floor sets.\n"
    )
    preview = await client.post(
        "/api/v1/tools/instant-preview-file",
        files={"file": ("jordan_resume.txt", retail_cv, "text/plain")},
        data={
            "target_role": "Specialist - Off Field Operations",
            "company": "DICK'S Sporting Goods",
            "job_description": "Drive inventory accuracy, fulfillment, replenishment, merchandising, and athlete experience in our store.",
            "template_name": "classic",
        },
    )
    assert preview.status_code == 200
    body = preview.json()
    assert "<!DOCTYPE html>" in body["html_preview"]
    assert "Jordan Lee" in body["html_preview"]
    assert len(body["verified_skills_found"]) >= 3
    assert "ats_score_after" in body

    # 2. File-upload ATS scan
    ats = await client.post(
        "/api/v1/tools/ats-scan-file",
        files={"file": ("jordan_resume.txt", retail_cv, "text/plain")},
        data={
            "job_description": "Seeking Retail Operations Specialist with Inventory Management, Order Fulfillment, and Loss Prevention."
        },
    )
    assert ats.status_code == 200
    assert ats.json()["score"] > 0

    # 3. Public Cover Letter + formal 1-page PDF download
    cl = await client.post(
        "/api/v1/tools/cover-letter",
        json={
            "candidate_name": "Jordan Lee",
            "role": "Operations Specialist",
            "company": "Sporting Goods Co",
            "job_description": "Lead inventory management, replenishment, and fulfillment accuracy across store operations.",
            "experience_summary": "2 years retail operations, inventory accuracy, POS systems, and customer service.",
            "tone": "confident",
        },
    )
    assert cl.status_code == 200
    cl_body = cl.json()["body"]
    assert "Sporting Goods Co" in cl_body

    cl_pdf = await client.post("/api/v1/tools/cover-letter/pdf", json={"body": cl_body})
    assert cl_pdf.status_code == 200
    assert cl_pdf.content.startswith(b"%PDF")

    # 4. Multi-industry bullet rewriter
    br = await client.post(
        "/api/v1/tools/bullet-rewriter",
        json={
            "bullet": "Restocked store shelves and helped customers find running shoes",
            "target_role": "Retail Operations Specialist",
        },
    )
    assert br.status_code == 200
    assert len(br.json()["xyz_rewrites"]) == 3
