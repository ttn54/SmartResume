"""Regression tests for Section 1 & 2 fixes: runtime crashes, S3 fallback, Unicode PDF/DOCX, certs, SSRF redirects, worker digests."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pdfplumber
import pytest
from botocore.exceptions import ClientError
from docx import Document
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from smartresume.ai.router import LLMCallMetadata, ModelRouter
from smartresume.api.deps import get_app_settings
from smartresume.config import Settings
from smartresume.db.models import ExperienceGraph, GlobalJob, SavedJobSearch, User
from smartresume.db.session import DatabaseManager, get_db_session
from smartresume.documents.renderer import (
    render_cover_letter_pdf,
    render_resume_docx,
    render_resume_html,
    render_resume_pdf,
    render_resume_txt,
)
from smartresume.domain.experience import (
    EducationNode,
    ProjectNode,
    TailoredBullet,
    TailoredExperienceOut,
    TailoredResumePayload,
)
from smartresume.integrations.job_scraper import UnsafeURLError, fetch_and_extract_job_url
from smartresume.integrations.storage import S3Storage
from smartresume.main import create_app
from smartresume.services.interview_service import (
    AnswerEvaluation,
    InterviewQuestionBank,
    InterviewService,
)
from smartresume.services.worker_jobs import send_daily_job_digests


def _sample_payload() -> TailoredResumePayload:
    return TailoredResumePayload(
        domain_detected="swe",
        tailored_summary="Backend engineer building **PostgreSQL** and **FastAPI** APIs for €120k+ impact.",
        skills_by_category={
            "Languages": ["Python", "TypeScript"],
            "Cloud & Tools": ["Docker", "PostgreSQL"],
        },
        experiences=[
            TailoredExperienceOut(
                source_node_id="exp_1",
                title="Software Engineer",
                company="Acme Systems",
                location="Vancouver, BC",
                start_date="May 2024",
                end_date="Present",
                bullets=[
                    TailoredBullet(
                        text="Engineered **FastAPI** billing pipelines cutting latency by **42%** → 18ms p95.",
                        source_node_id="exp_1",
                        original_text="Built FastAPI pipelines.",
                    )
                ],
            )
        ],
        educations=[
            EducationNode(
                institution="Simon Fraser University",
                degree="B.Sc. Computer Science",
                location="Burnaby, BC",
                start_date="2021",
                end_date="2025",
                gpa="3.8/4.0",
            )
        ],
        certifications=[
            "AWS Certified Solutions Architect - Associate",
            "CKAD: Certified Kubernetes Application Developer",
        ],
    )


def test_unicode_pdf_docx_accent_show_summary_certifications_and_contact_wrap() -> None:
    contact = {
        "full_name": "Nguyễn Văn Hùng",
        "location": "Vancouver, BC, Canada",
        "phone": "(604) 555-0199",
        "email": "hung.nguyen@smartresume.dev",
        "linkedin_url": "https://linkedin.com/in/hung-nguyen-swe-platform",
        "github_url": "https://github.com/hung-nguyen-distributed",
        "portfolio_url": "https://hungnguyen.engineering",
    }
    payload = _sample_payload()

    # 1. PDF preserves Vietnamese diacritics, Euro sign, arrow, certifications, custom accent, and fits 1 page
    pdf_bytes = render_resume_pdf(
        contact,
        payload,
        template_name="modern",
        style_options={"accent_color": "#047857", "show_summary": False},
    )
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as doc:
        assert len(doc.pages) == 1
        text = doc.pages[0].extract_text() or ""
    assert "Nguyễn Văn Hùng" in text
    assert "AWS Certified Solutions Architect" in text
    assert "SUMMARY" not in text.upper()
    assert "hungnguyen.engineering" in text
    assert "\u2014" not in text

    # 2. Cover letter PDF preserves Vietnamese names too
    cl_pdf = render_cover_letter_pdf(
        "Nguyễn Văn Hùng\n\nRe: Backend Engineer\n\nDear Hiring Team,\n\nI led €120k migrations → 99.9% uptime.\n\nSincerely,\nNguyễn Văn Hùng"
    )
    with pdfplumber.open(io.BytesIO(cl_pdf)) as doc:
        assert len(doc.pages) == 1
        cl_text = doc.pages[0].extract_text() or ""
    assert "Nguyễn Văn Hùng" in cl_text
    assert "€120k" in cl_text

    # 3. DOCX respects show_summary=False, renders bold runs, and includes Certifications
    docx_bytes = render_resume_docx(
        contact,
        payload,
        template_name="modern",
        style_options={"accent_color": "#047857", "show_summary": False},
    )
    wdoc = Document(io.BytesIO(docx_bytes))
    full_docx = "\n".join(p.text for p in wdoc.paragraphs)
    assert "Nguyễn Văn Hùng" in full_docx
    assert "CERTIFICATIONS" in full_docx
    assert "AWS Certified Solutions Architect" in full_docx
    assert "SUMMARY" not in full_docx
    assert any(r.bold and "FastAPI" in r.text for p in wdoc.paragraphs for r in p.runs)

    # 4. HTML & TXT include Certifications
    html_out = render_resume_html(contact, payload, template_name="latex_swe")
    txt_out = render_resume_txt(contact, payload).decode("utf-8")
    assert "Certifications" in html_out
    assert "AWS Certified Solutions Architect" in html_out
    assert "CERTIFICATIONS" in txt_out
    assert "AWS Certified Solutions Architect" in txt_out


@pytest.mark.asyncio
async def test_studio_mark_applied_with_kit_id_no_crash_and_private_isolation(
    client: AsyncClient,
    db_manager: DatabaseManager,
    test_settings: Settings,
) -> None:
    reg1 = await client.post(
        "/api/v1/auth/register",
        json={"email": "owner_app@smartresume.dev", "password": "Password123!", "full_name": "Owner One"},
    )
    assert reg1.status_code == 201

    # Save graph with certification, tailor standalone kit (kit.match_id is None)
    await client.put(
        "/api/v1/experience-graph",
        json={
            "skills": [{"name": "Python", "category": "Languages", "source": "user"}],
            "work_experiences": [
                {
                    "title": "Backend Engineer",
                    "company": "BetaCo",
                    "start_date": "2023",
                    "end_date": "Present",
                    "bullets": ["Built FastAPI services in Python with PostgreSQL."],
                }
            ],
            "certifications": ["AWS Certified Developer - Associate"],
        },
    )
    kit_res = await client.post(
        "/api/v1/kits/tailor",
        json={
            "role": "Platform Engineer",
            "company": "PrivateStealthInc",
            "job_description": "Seeking Platform Engineer with Python, FastAPI, PostgreSQL, and AWS.",
            "template_name": "latex_swe",
        },
    )
    assert kit_res.status_code == 201
    kit_data = kit_res.json()
    assert "AWS Certified Developer - Associate" in kit_data["payload"]["certifications"]

    # Clicking "Mark as Applied" in Resume Studio passes kit_id with no existing match_id
    applied = await client.post(
        "/api/v1/applications",
        json={
            "company": "PrivateStealthInc",
            "role": "Platform Engineer",
            "kit_id": kit_data["id"],
            "status": "SUBMITTED",
        },
    )
    assert applied.status_code == 201
    assert applied.json()["kit_id"] == kit_data["id"]

    # Register a SECOND user and verify User 1's private manual application does NOT leak into Job Search
    app2 = create_app(test_settings)
    app2.dependency_overrides[get_app_settings] = lambda: test_settings

    async def _override_session():
        async with db_manager.session_factory() as session:
            yield session

    app2.dependency_overrides[get_db_session] = _override_session
    async with AsyncClient(transport=ASGITransport(app=app2), base_url="http://testserver") as client2:
        reg2 = await client2.post(
            "/api/v1/auth/register",
            json={"email": "other_user@smartresume.dev", "password": "Password123!", "full_name": "Other Two"},
        )
        assert reg2.status_code == 201
        jobs_other = await client2.get("/api/v1/jobs")
        assert jobs_other.status_code == 200
        companies = {j["company"] for j in jobs_other.json()}
        assert "PrivateStealthInc" not in companies


@pytest.mark.asyncio
async def test_enrich_github_writes_summary_embedding_even_without_prior_row(
    client: AsyncClient,
    db_manager: DatabaseManager,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "gh_new@smartresume.dev", "password": "Password123!", "full_name": "GitHub Dev"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    # Delete bootstrapped ExperienceGraph row to simulate brand-new/reset graph creation path
    async with db_manager.session_factory() as session:
        row = (
            await session.execute(select(ExperienceGraph).where(ExperienceGraph.user_id == User.id).where(User.email == "gh_new@smartresume.dev"))
        ).scalar_one_or_none()
        if row is not None:
            await session.delete(row)
            await session.commit()

    fake_proj = ProjectNode(
        name="FastQueue",
        date="2026",
        url="https://github.com/demo/fastqueue",
        tech_stack=["Python", "Redis"],
        github_verified_tech=["Python", "Redis"],
        bullets=["Built distributed job queue in Python and Redis handling 5k tasks/sec."],
        source="github",
    )
    fake_vec = [0.1] * 768

    with (
        patch("smartresume.services.studio_service.fetch_github_projects", new=AsyncMock(return_value=[fake_proj])),
        patch("smartresume.services.studio_service.StudioService._compute_graph_embedding", new=AsyncMock(return_value=fake_vec)),
    ):
        res = await client.post(
            "/api/v1/experience-graph/enrich-github",
            json={"github_username": "demo"},
        )
    assert res.status_code == 200
    assert any(p["name"] == "FastQueue" for p in res.json()["projects"])

    async with db_manager.session_factory() as session:
        u = (await session.execute(select(User).where(User.email == "gh_new@smartresume.dev"))).scalar_one()
        assert str(u.id) == user_id
        eg = (await session.execute(select(ExperienceGraph).where(ExperienceGraph.user_id == u.id))).scalar_one()
        assert eg.summary_embedding is not None
        assert len(eg.summary_embedding) == 768


@pytest.mark.asyncio
async def test_s3_storage_maps_no_such_key_to_file_not_found(test_settings: Settings) -> None:
    s3 = S3Storage(test_settings)
    err = ClientError({"Error": {"Code": "NoSuchKey", "Message": "Not Found"}}, "GetObject")
    s3._client = MagicMock()
    s3._client.get_object.side_effect = err

    with pytest.raises(FileNotFoundError):
        await s3.get_bytes("users/missing/resume.pdf")


@pytest.mark.asyncio
async def test_job_scraper_blocks_redirect_ssrf_before_connecting() -> None:
    requested_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        if str(request.url) == "https://public.example.com/job":
            return httpx.Response(302, headers={"Location": "http://127.0.0.1:9000/internal-bucket"})
        return httpx.Response(200, text="SECRET INTERNAL DATA")

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def _patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)

    public_dns = [(2, 1, 6, "", ("93.184.216.34", 443))]
    with (
        patch("smartresume.integrations.job_scraper.socket.getaddrinfo", return_value=public_dns),
        patch("smartresume.integrations.job_scraper.httpx.AsyncClient", side_effect=_patched_client),
    ):
        with pytest.raises(UnsafeURLError):
            await fetch_and_extract_job_url("https://public.example.com/job")

    # Critical assertion: the redirect target 127.0.0.1 was NEVER requested!
    assert requested_urls == ["https://public.example.com/job"]


@pytest.mark.asyncio
async def test_interview_service_scrubs_em_dashes_from_llm_outputs(
    db_manager: DatabaseManager,
    test_settings: Settings,
) -> None:
    cfg = test_settings.model_copy(update={"gemini_api_key": "fake-key"})
    router = ModelRouter(cfg)
    fake_meta = LLMCallMetadata("gemini", "gemini-test", 10, 10, 5)

    async with db_manager.session_factory() as session:
        user = User(
            email="emdash_iv@smartresume.dev",
            password_hash="x",
            full_name="Test User",
            inbox_alias="emdash-iv@mail.smartresume.dev",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        svc = InterviewService(session, router)
        with patch.object(
            router,
            "generate_structured",
            new=AsyncMock(
                return_value=(
                    InterviewQuestionBank(
                        questions=[
                            "Tell me about a tough trade-off \u2014 what happened?",
                            "How did you handle scale \u2014 specifically latency?",
                            "Describe a team conflict \u2014 how did you align?",
                        ]
                    ),
                    fake_meta,
                )
            ),
        ):
            started = await svc.start_session(user_id=user.id, role="Backend Engineer", company="Stripe")
        assert "\u2014" not in started["turns"][0]["content"]

        with patch.object(
            router,
            "generate_structured",
            new=AsyncMock(
                return_value=(
                    AnswerEvaluation(
                        overall_score=88,
                        star_breakdown={"situation": 85, "task": 85, "action": 90, "result": 92},
                        strengths=["Clear ownership \u2014 strong metrics."],
                        improvements=["Explain trade-offs \u2014 especially cost."],
                        suggested_upgrade="I led the migration \u2014 cutting latency by 40%.",
                        next_question="Next question \u2014 tell me about caching.",
                    ),
                    fake_meta,
                )
            ),
        ):
            graded = await svc.submit_answer(
                user_id=user.id,
                session_id=started["id"] if not isinstance(started["id"], str) else __import__("uuid").UUID(started["id"]),
                answer_text="I migrated our queue to Redis and cut p95 latency by 40 percent.",
            )
        ev = graded["evaluation"]
        assert "\u2014" not in ev["suggested_upgrade"]
        assert "\u2014" not in ev["next_question"]
        assert all("\u2014" not in s for s in ev["strengths"])
        assert all("\u2014" not in s for s in ev["improvements"])


@pytest.mark.asyncio
async def test_daily_digest_filters_location_remote_freshness_and_escapes_html(
    db_manager: DatabaseManager,
    test_settings: Settings,
) -> None:
    sent_payloads: list[dict] = []

    async def _fake_send(_cfg, *, to_email: str, subject: str, html_body: str, text_body: str = ""):
        sent_payloads.append({"to": to_email, "subject": subject, "html": html_body})
        return {"delivered": True, "provider": "mock"}

    async with db_manager.session_factory() as session:
        user = User(
            email="digest_user@smartresume.dev",
            password_hash="x",
            full_name="<b>Alex</b>",
            inbox_alias="digest-user@mail.smartresume.dev",
        )
        session.add(user)
        await session.flush()

        now = datetime.now(UTC)
        session.add_all(
            [
                GlobalJob(
                    url_hash="digest_match_1",
                    ats_provider="greenhouse",
                    company="Acme <script>alert(1)</script>",
                    role="Backend Engineer",
                    description="Python FastAPI",
                    apply_url="https://example.com/1",
                    location="Vancouver, BC",
                    country_code="CA",
                    work_mode="remote",
                    is_active=True,
                    posted_at=now,
                ),
                GlobalJob(
                    url_hash="digest_wrong_mode",
                    ats_provider="greenhouse",
                    company="OnsiteCo",
                    role="Backend Engineer",
                    description="Python FastAPI",
                    apply_url="https://example.com/2",
                    location="Vancouver, BC",
                    country_code="CA",
                    work_mode="onsite",
                    is_active=True,
                    posted_at=now,
                ),
                GlobalJob(
                    url_hash="digest_wrong_loc",
                    ats_provider="greenhouse",
                    company="LondonCo",
                    role="Backend Engineer",
                    description="Python FastAPI",
                    apply_url="https://example.com/3",
                    location="London, UK",
                    country_code="GB",
                    work_mode="remote",
                    is_active=True,
                    posted_at=now,
                ),
                SavedJobSearch(
                    user_id=user.id,
                    name="<b>Remote BC</b>",
                    query="Backend",
                    location="Vancouver",
                    remote_only=True,
                    notify_daily=True,
                    last_run_at=now - timedelta(hours=1),
                ),
            ]
        )
        await session.commit()

        with patch("smartresume.services.worker_jobs.send_email", new=_fake_send):
            count1 = await send_daily_job_digests(session, test_settings)
            assert count1 == 1
            assert len(sent_payloads) == 1
            html_sent = sent_payloads[0]["html"]
            assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_sent
            assert "<script>" not in html_sent
            assert "OnsiteCo" not in html_sent
            assert "LondonCo" not in html_sent

            # Second run immediately after must NOT re-send the exact same jobs!
            count2 = await send_daily_job_digests(session, test_settings)
            assert count2 == 0


@pytest.mark.asyncio
async def test_retired_legacy_routes_return_410_in_production_and_verify_url_is_public(
    db_manager: DatabaseManager,
    test_settings: Settings,
) -> None:
    prod_cfg = test_settings.model_copy(
        update={
            "app_env": "production",
            "jwt_secret_key": "z" * 64,
            "resend_api_key": "re_dummy_key",
            "app_base_url": "https://smartresume.dev",
        }
    )
    app = create_app(prod_cfg)
    app.dependency_overrides[get_app_settings] = lambda: prod_cfg

    async def _override_session():
        async with db_manager.session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_session

    captured_links: list[str] = []

    async def _capture_email(_cfg, *, to_email: str, subject: str, html_body: str, text_body: str = ""):
        captured_links.append(text_body)
        return {"delivered": True, "provider": "resend"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "prod_legacy@smartresume.dev", "password": "Password123!", "full_name": "Prod User"},
        )
        assert reg.status_code == 201

        ext = await client.post("/api/v1/auth/extension-token", json={"label": "Legacy"})
        assert ext.status_code == 410

        cred = await client.post("/api/v1/billing/checkout/credits", json={"pack_code": "pack_100"})
        assert cred.status_code == 410

        with patch("smartresume.services.auth_service.send_email", new=_capture_email):
            v = await client.post("/api/v1/auth/send-verification")
        assert v.status_code == 200
        assert captured_links and "https://smartresume.dev/verify-email?token=" in captured_links[0]


@pytest.mark.asyncio
async def test_pro_feature_gating_blocks_free_and_allows_pro_and_unpublish(
    client: AsyncClient,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "gate_user@smartresume.dev", "password": "Password123!", "full_name": "Jordan Park"},
    )
    assert reg.status_code == 201

    await client.put(
        "/api/v1/experience-graph",
        json={
            "skills": [{"name": "Python", "category": "Languages", "source": "user"}],
            "work_experiences": [
                {
                    "title": "Software Engineer",
                    "company": "Northstar",
                    "start_date": "2024",
                    "end_date": "Present",
                    "bullets": ["Built FastAPI services backed by PostgreSQL."],
                }
            ],
        },
    )
    kit_res = await client.post(
        "/api/v1/kits/tailor",
        json={
            "role": "Backend Engineer",
            "company": "Stripe",
            "job_description": "Seeking Backend Engineer skilled in Python, FastAPI, and PostgreSQL.",
        },
    )
    assert kit_res.status_code == 201
    kit = kit_res.json()
    kit_id = kit["id"]

    # Free users CAN manually edit payload and download PDF
    manual_edit = await client.patch(
        f"/api/v1/kits/{kit_id}/payload",
        json={"payload": kit["payload"], "style_options": {"show_summary": True}},
    )
    assert manual_edit.status_code == 200
    assert (await client.get(f"/api/v1/kits/{kit_id}/download?format=pdf")).status_code == 200

    # Free users receive 402 PRO_REQUIRED on the 4 Pro-only workflow accelerators
    for resp in [
        await client.post("/api/v1/jobs/extract-url", json={"url": "https://example.com/job"}),
        await client.post(
            f"/api/v1/kits/{kit_id}/rewrite-bullet",
            json={"section": "experience", "item_index": 0, "bullet_index": 0},
        ),
        await client.get(f"/api/v1/kits/{kit_id}/packet.zip"),
        await client.post(f"/api/v1/kits/{kit_id}/host", json={"is_public": True}),
    ]:
        assert resp.status_code == 402
        assert resp.json()["detail"]["code"] == "PRO_REQUIRED"

    # Upgrade to Pro -> all Pro features succeed + /r/{slug} exposes candidate_name
    assert (await client.post("/api/v1/billing/plan", json={"plan_code": "pro_monthly"})).status_code == 200
    assert (await client.get(f"/api/v1/kits/{kit_id}/packet.zip")).status_code == 200
    rw = await client.post(
        f"/api/v1/kits/{kit_id}/rewrite-bullet",
        json={"section": "experience", "item_index": 0, "bullet_index": 0},
    )
    assert rw.status_code == 200
    host = await client.post(f"/api/v1/kits/{kit_id}/host", json={"is_public": True})
    assert host.status_code == 200
    slug = host.json()["slug"]
    pub = await client.get(f"/api/v1/r/{slug}")
    assert pub.status_code == 200
    assert pub.json()["candidate_name"] == "Jordan Park"

    # Downgrade back to Free -> user can STILL disable their previously published link (no dark patterns)
    assert (await client.post("/api/v1/billing/plan", json={"plan_code": "free"})).status_code == 200
    unpub = await client.patch(f"/api/v1/kits/{kit_id}/hosted", json={"is_public": False})
    assert unpub.status_code == 200
    assert unpub.json()["is_public"] is False

