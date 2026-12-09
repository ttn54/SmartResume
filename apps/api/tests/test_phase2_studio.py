"""Tests for Phase 2: inline payload edit + ATS rescore, bullet rewriter, SSRF-safe URL scraper, packet ZIP, hosted analytics."""

from __future__ import annotations

import io
import zipfile

import pytest
from httpx import AsyncClient

from smartresume.integrations.job_scraper import (
    UnsafeURLError,
    parse_job_html,
    validate_public_http_url,
)


def test_job_scraper_jsonld_and_ssrf_guard() -> None:
    html = """
    <html><head>
    <script type="application/ld+json">
    {"@context":"https://schema.org","@type":"JobPosting","title":"Backend Engineer",
     "hiringOrganization":{"@type":"Organization","name":"Acme Cloud"},
     "jobLocation":{"@type":"Place","address":{"addressLocality":"Toronto","addressRegion":"ON","addressCountry":"CA"}},
     "description":"<p>We are hiring a Backend Engineer skilled in Python, FastAPI, PostgreSQL, and Docker.</p>"}
    </script></head><body></body></html>
    """
    extracted = parse_job_html(html, "https://jobs.acme.example/backend")
    assert extracted.title == "Backend Engineer"
    assert extracted.company == "Acme Cloud"
    assert "Toronto" in extracted.location
    assert "FastAPI" in extracted.job_description

    for bad_url in [
        "http://127.0.0.1:8000/secret",
        "http://169.254.169.254/latest/meta-data/",
        "file:///etc/passwd",
        "http://localhost:5432/",
    ]:
        with pytest.raises(UnsafeURLError):
            validate_public_http_url(bad_url)


@pytest.mark.asyncio
async def test_phase2_inline_edit_rewrite_packet_zip_and_hosted_analytics(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "phase2@smartresume.dev", "password": "Password123!", "full_name": "Taylor Chen"},
    )
    assert reg.status_code == 201
    assert (await client.post("/api/v1/billing/plan", json={"plan_code": "pro_monthly"})).status_code == 200

    # Seed ExperienceGraph
    await client.put(
        "/api/v1/experience-graph",
        json={
            "summary": "Backend engineer experienced with Python and PostgreSQL.",
            "skills": [
                {"name": "Python", "category": "Languages", "source": "resume"},
                {"name": "FastAPI", "category": "Frameworks", "source": "resume"},
                {"name": "PostgreSQL", "category": "Databases", "source": "resume"},
            ],
            "work_experiences": [
                {
                    "node_id": "exp_1",
                    "title": "Software Engineer",
                    "company": "Northstar",
                    "start_date": "2024",
                    "end_date": "Present",
                    "bullets": ["Built Python FastAPI microservices backed by PostgreSQL serving 20k users."],
                    "skills": ["Python", "FastAPI", "PostgreSQL"],
                    "source": "resume",
                }
            ],
            "projects": [],
            "educations": [{"institution": "UBC", "degree": "B.Sc. CS", "start_date": "2020", "end_date": "2024"}],
        },
    )

    # SSRF rejected via API with HTTP 400
    ssrf = await client.post("/api/v1/jobs/extract-url", json={"url": "http://127.0.0.1:8000/api/v1/health"})
    assert ssrf.status_code == 400

    # Create tailored kit
    kit_res = await client.post(
        "/api/v1/kits/tailor",
        json={
            "role": "Backend Software Engineer",
            "company": "Stripe",
            "job_description": "Seeking Backend Engineer with Python, FastAPI, PostgreSQL, Redis, and Docker experience.",
            "template_name": "modern",
        },
    )
    assert kit_res.status_code == 201
    kit = kit_res.json()
    kit_id = kit["id"]

    # Rewrite single bullet -> 3 grounded variants
    rw = await client.post(
        f"/api/v1/kits/{kit_id}/rewrite-bullet",
        json={"section": "experience", "item_index": 0, "bullet_index": 0, "instruction": "Highlight scale"},
    )
    assert rw.status_code == 200
    assert len(rw.json()["variants"]) == 3

    # Inline edit payload + style options + live ATS re-score
    payload = kit["payload"]
    payload["tailored_summary"] = "Python, FastAPI, PostgreSQL, and Docker backend engineer."
    patched = await client.patch(
        f"/api/v1/kits/{kit_id}/payload",
        json={"payload": payload, "style_options": {"accent_color": "#047857", "show_summary": True}},
    )
    assert patched.status_code == 200
    assert patched.json()["style_options"]["accent_color"] == "#047857"
    assert patched.json()["payload"]["ats_score_after"] >= 0

    # 1-Click Application Packet ZIP contains all 5 non-empty files (Resume + Cover Letter PDF/DOCX + Screening Answers)
    pkt = await client.get(f"/api/v1/kits/{kit_id}/packet.zip")
    assert pkt.status_code == 200
    with zipfile.ZipFile(io.BytesIO(pkt.content)) as zf:
        names = zf.namelist()
        assert len(names) == 5
        assert any(n.endswith("_Resume.pdf") for n in names)
        assert any(n.endswith("_Resume.docx") for n in names)
        assert any(n.endswith("_Cover_Letter.pdf") for n in names)
        assert any(n.endswith("_Cover_Letter.docx") for n in names)
        assert "Screening_Answers.txt" in names
        for n in names:
            assert len(zf.read(n)) > 50

    # Hosted resume custom slug, analytics, PDF download, and private toggle
    h = await client.patch(
        f"/api/v1/kits/{kit_id}/hosted",
        json={"is_public": True, "slug": "taylor-stripe-2026", "allow_download": True},
    )
    assert h.status_code == 200
    assert h.json()["slug"] == "taylor-stripe-2026"

    view = await client.get("/api/v1/r/taylor-stripe-2026", headers={"referer": "https://linkedin.com/jobs"})
    assert view.status_code == 200
    assert view.json()["view_count"] == 1
    assert view.json()["last_viewed_at"] is not None

    pdf = await client.get("/api/v1/r/taylor-stripe-2026/pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    priv = await client.patch(
        f"/api/v1/kits/{kit_id}/hosted",
        json={"is_public": False},
    )
    assert priv.status_code == 200
    missing = await client.get("/api/v1/r/taylor-stripe-2026")
    assert missing.status_code == 404
