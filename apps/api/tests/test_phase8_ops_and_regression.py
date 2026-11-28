"""Tests for Phase 8: deep readiness probe, X-Request-ID, background worker jobs, multi-industry regression & kit delete."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from smartresume.ai.router import ModelRouter
from smartresume.ai.tailor import TailorEngine, detect_domain, extract_jd_keywords
from smartresume.config import Settings
from smartresume.db.models import AuthToken, GlobalJob, SavedJobSearch, User, UserJobMatch
from smartresume.db.session import DatabaseManager
from smartresume.domain.enums import ApplicationStatus
from smartresume.domain.experience import ExperienceGraphData, VerifiedSkill, WorkExperienceNode
from smartresume.services.worker_jobs import (
    cleanup_expired_auth_tokens,
    send_daily_job_digests,
    send_followup_reminders,
)


@pytest.mark.asyncio
async def test_phase8_readiness_probe_and_request_id_header(client: AsyncClient) -> None:
    res = await client.get("/api/v1/health/ready")
    assert res.status_code == 200
    assert res.headers.get("x-request-id")
    body = res.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"] == "ok"


@pytest.mark.asyncio
async def test_phase8_multi_industry_tailoring_and_kit_delete(
    client: AsyncClient, test_settings: Settings
) -> None:
    # Verify non-IT retail JD never leaks noisy stopwords like 'confident' or 'access'
    retail_jd = (
        "At DICK'S Sporting Goods we create confident athletes with easy access to gear. "
        "As Specialist - Off Field Operations, drive Inventory Management, Order Fulfillment, "
        "Replenishment, Merchandising, POS Systems, and Customer Service."
    )
    assert detect_domain("Specialist - Off Field Operations", retail_jd) == "retail_ops"
    kws = [k.lower() for k in extract_jd_keywords(retail_jd)]
    assert "confident" not in kws
    assert "access" not in kws

    graph = ExperienceGraphData(
        skills=[
            VerifiedSkill(name="Inventory Management", category="Operations & Retail", source="resume"),
            VerifiedSkill(name="Order Fulfillment", category="Operations & Retail", source="resume"),
            VerifiedSkill(name="Customer Service", category="Operations & Retail", source="resume"),
        ],
        work_experiences=[
            WorkExperienceNode(
                title="Sales Associate",
                company="Metro Sports",
                start_date="2024",
                end_date="Present",
                bullets=["Maintained 99% inventory accuracy and completed daily order fulfillment."],
                source="resume",
            )
        ],
    )
    payload, _diffs, _model = await TailorEngine(ModelRouter(test_settings)).tailor_resume(
        graph=graph,
        role="Specialist - Off Field Operations",
        company="DICK'S Sporting Goods",
        job_description=retail_jd,
    )
    assert "Backend & Full-Stack" not in payload.skills_by_category
    assert all(s.lower() not in {"confident", "access"} for s in payload.missing_skills)

    # Verify DELETE /api/v1/kits/{id} cleans up kit and hosted link
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "deletekit@smartresume.dev", "password": "Password123!", "full_name": "Del Tester"},
    )
    assert reg.status_code == 201
    kit = await client.post(
        "/api/v1/kits/tailor",
        json={
            "role": "Operations Specialist",
            "company": "RetailCo",
            "job_description": retail_jd,
        },
    )
    assert kit.status_code == 201
    kit_id = kit.json()["id"]
    h = await client.post(f"/api/v1/kits/{kit_id}/host", json={"is_public": True})
    slug = h.json()["slug"]
    assert (await client.delete(f"/api/v1/kits/{kit_id}")).status_code == 204
    assert (await client.get(f"/api/v1/kits/{kit_id}")).status_code == 404
    assert (await client.get(f"/api/v1/r/{slug}")).status_code == 404


@pytest.mark.asyncio
async def test_phase8_background_worker_jobs(
    db_manager: DatabaseManager, test_settings: Settings
) -> None:
    async with db_manager.session_factory() as session:
        user = User(
            email="worker@smartresume.dev",
            password_hash="x",
            full_name="Worker User",
            inbox_alias="worker-123@mail.smartresume.dev",
        )
        session.add(user)
        await session.flush()

        job = GlobalJob(
            url_hash="worker-job-hash-1",
            company="Northstar",
            role="Retail Operations Specialist",
            description="Inventory management and order fulfillment.",
            apply_url="https://example.com/jobs/1",
            location="Vancouver, BC",
            is_active=True,
        )
        session.add(job)
        await session.flush()

        session.add(
            SavedJobSearch(
                user_id=user.id,
                name="Retail Ops",
                query="Retail Operations",
                notify_daily=True,
            )
        )
        session.add(
            UserJobMatch(
                user_id=user.id,
                global_job_id=job.id,
                status=ApplicationStatus.SUBMITTED.value,
                next_followup_at=datetime.now(UTC) - timedelta(hours=1),
            )
        )
        session.add(
            AuthToken(
                user_id=user.id,
                purpose="password_reset",
                token_hash="expired_hash_123",
                expires_at=datetime.now(UTC) - timedelta(hours=2),
            )
        )
        await session.commit()

        digests = await send_daily_job_digests(session, test_settings)
        reminders = await send_followup_reminders(session, test_settings)
        cleaned = await cleanup_expired_auth_tokens(session)

        assert digests == 1
        assert reminders == 1
        assert cleaned == 1


def test_phase8_bulletless_canva_multi_role_and_highschool_parse() -> None:
    from smartresume.integrations.enrichers import parse_cv_text_deterministic

    raw = (
        "D A T T O\n"
        "CONTACT\n"
        "(306)-520 8263\n"
        "tothanhdat224@gmail.com\n"
        "2035 Wallace St, Regina, SK\n"
        "EDUCATION\n"
        "Balfour Collegiate, Regina, Saskatchewan (2021 - Present)\n"
        "Academic Average : 95%\n"
        "VOLUNTEER\n"
        "SWISS team - Peer Leader\n"
        "Help newcomers connect with the local community.\n"
        "PROFILE\n"
        "My legal name is Dat To, a dedicated student seeking professional growth.\n"
        "WORK EXPERIENCE\n"
        "Cook\n"
        "Banh Mi Oi - Vietnamese Restaurant 2021-2023\n"
        "Prepared hygienic foods according to guests taste and state standards.\n"
        "Documented waste and spoilage using forms that decreased wastage by 10%.\n"
        "Cashier\n"
        "Banh Mi Oi - Vietnamese Restaurant 2021-2023\n"
        "Operated point-of-sale system (POS) and handled shift-end cash out reconciliation.\n"
    )
    g = parse_cv_text_deterministic(raw)
    assert g.contact is not None and g.contact.full_name == "Dat To"
    assert len(g.work_experiences) == 2
    assert g.work_experiences[0].title == "Cook"
    assert g.work_experiences[1].title == "Cashier"
    assert len(g.projects) >= 1
    assert len(g.educations) == 1
    assert g.educations[0].gpa == "95%"
