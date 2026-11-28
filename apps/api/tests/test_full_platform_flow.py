"""End-to-end integration tests across Studio, Matching, Auto-Apply, Inbox, Billing, Interview & MCP."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


async def _register_and_seed_graph(client: AsyncClient, email: str = "zen@smartresume.dev") -> dict:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SuperSecurePassword1!", "full_name": "John Doe"},
    )
    assert reg.status_code == 201
    graph_payload = {
        "summary": "Backend & AI engineer experienced in Python, FastAPI, PostgreSQL, Redis, React, and Docker.",
        "skills": [
            {"name": "Python", "category": "Languages", "source": "github"},
            {"name": "FastAPI", "category": "Backend & Systems", "source": "github"},
            {"name": "PostgreSQL", "category": "Databases", "source": "github"},
            {"name": "Redis", "category": "Databases", "source": "resume"},
            {"name": "React", "category": "Frontend", "source": "github"},
            {"name": "TypeScript", "category": "Languages", "source": "github"},
            {"name": "Docker", "category": "Cloud & DevOps", "source": "github"},
        ],
        "work_experiences": [
            {
                "node_id": "exp_1",
                "title": "Software Engineer Intern",
                "company": "Acme Cloud",
                "location": "Vancouver, BC",
                "start_date": "May 2025",
                "end_date": "Aug 2025",
                "bullets": [
                    "Cut API p95 latency by 42% by migrating synchronous Python endpoints to async FastAPI + PostgreSQL."
                ],
                "skills": ["Python", "FastAPI", "PostgreSQL"],
                "source": "resume",
            }
        ],
        "projects": [
            {
                "node_id": "proj_1",
                "name": "SmartResume Core",
                "date": "2026",
                "tech_stack": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"],
                "github_verified_tech": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"],
                "bullets": [
                    "Engineered an idempotent double-entry credit ledger with PostgreSQL row locks and zero double-spend."
                ],
                "source": "github",
            }
        ],
        "educations": [
            {
                "node_id": "edu_1",
                "institution": "Simon Fraser University",
                "degree": "B.Sc. Computer Science",
                "location": "Burnaby, BC",
                "start_date": "Sep 2022",
                "end_date": "Present",
            }
        ],
    }
    put = await client.put("/api/v1/experience-graph", json=graph_payload)
    assert put.status_code == 200
    return reg.json()


@pytest.mark.asyncio
async def test_studio_tailor_diff_export_and_hosted_link(client: AsyncClient) -> None:
    await _register_and_seed_graph(client, "studio@smartresume.dev")

    # Upload a plain-text CV with keep_github=true and verify GitHub projects are preserved
    up = await client.post(
        "/api/v1/experience-graph/upload-cv?keep_github=true",
        files={"file": ("resume.txt", b"Senior Python & PostgreSQL engineer.\n- Built GraphQL APIs for 100k users.", "text/plain")},
    )
    assert up.status_code == 200
    assert any(p["name"] == "SmartResume Core" for p in up.json()["projects"])

    # Tailor a kit and verify diff citations + multi-format downloads
    kit_resp = await client.post(
        "/api/v1/kits/tailor",
        json={
            "role": "Backend Software Engineer",
            "company": "Stripe",
            "job_description": "Hiring a Backend Engineer skilled in Python, FastAPI, PostgreSQL, Redis, Docker, and Kubernetes.",
            "template_name": "modern",
        },
    )
    assert kit_resp.status_code == 201
    kit = kit_resp.json()
    assert kit["payload"]["missing_skills"]  # Kubernetes should be flagged as missing, never hallucinated
    assert any(d["verified"] for d in kit["diff"])

    kit_id = kit["id"]
    for fmt, magic in [("pdf", b"%PDF"), ("docx", b"PK"), ("txt", b"JOHN DOE"), ("html", b"<!DOCTYPE html>")]:
        dl = await client.get(f"/api/v1/kits/{kit_id}/download?format={fmt}")
        assert dl.status_code == 200
        assert dl.content.startswith(magic)

    # Cover letter attached cleanly
    cl = await client.post(
        f"/api/v1/kits/{kit_id}/cover-letter",
        json={"job_description": "Stripe billing backend role in Python and PostgreSQL.", "tone": "confident"},
    )
    assert cl.status_code == 200
    assert "Stripe" in cl.json()["body"]

    # Hosted shareable link increments public view count
    host = await client.post(f"/api/v1/kits/{kit_id}/host", json={"is_public": True})
    assert host.status_code == 200
    slug = host.json()["slug"]

    view1 = await client.get(f"/api/v1/r/{slug}")
    assert view1.status_code == 200
    assert view1.json()["view_count"] == 1
    view2 = await client.get(f"/api/v1/r/{slug}")
    assert view2.json()["view_count"] == 2


@pytest.mark.asyncio
async def test_hard_filters_review_queue_auto_apply_refund_and_inbox(client: AsyncClient) -> None:
    auth_data = await _register_and_seed_graph(client, "flow@smartresume.dev")
    inbox_alias = auth_data["user"]["inbox_alias"]

    # Configure deterministic hard-filters (requires US sponsorship -> DefenseCorp must fail!)
    pref_resp = await client.put(
        "/api/v1/preferences",
        json={
            "target_roles": ["Backend Software Engineer", "Full-Stack Engineer"],
            "excluded_title_keywords": ["Embedded"],
            "company_blocklist": [],
            "min_salary": 100000,
            "salary_currency": "USD",
            "include_unlisted_salary": True,
            "work_modes": ["remote", "hybrid"],
            "allowed_countries": ["US", "CA"],
            "work_auth_matrix": {"US": "REQUIRES_SPONSORSHIP", "CA": "CA_CITIZEN"},
            "max_job_age_days": 30,
            "automation_mode": "REVIEW",
            "auto_apply_min_score": 80,
            "daily_apply_cap": 20,
        },
    )
    assert pref_resp.status_code == 200

    # Seed realistic demo jobs & evaluate matches
    seed = await client.post("/api/v1/jobs/seed-demo")
    assert seed.status_code == 200
    assert seed.json()["seeded_jobs"] >= 5

    jobs_resp = await client.get("/api/v1/jobs")
    assert jobs_resp.status_code == 200
    jobs = jobs_resp.json()
    stripe = next(j for j in jobs if j["company"] == "Stripe")
    defense = next(j for j in jobs if j["company"] == "DefenseCorp Systems")
    assert stripe["hard_filter_passed"] is True
    assert defense["hard_filter_passed"] is False
    assert len(defense["evidence"]["failed_reasons"]) >= 2

    # Save an Answer Library entry
    ans = await client.post(
        "/api/v1/answers",
        json={
            "canonical_key": "visa_sponsorship",
            "question_text": "Will you now or in the future require visa sponsorship?",
            "answer_text": "No sponsorship required in Canada; TN/H-1B eligible for US roles.",
        },
    )
    assert ans.status_code == 201

    # Queue Stripe (Greenhouse -> Tier 1) and DefenseCorp (Workday -> Tier 3 Extension Handoff)
    q_stripe = await client.post(f"/api/v1/jobs/{stripe['job_id']}/queue", json={})
    assert q_stripe.status_code == 200
    assert q_stripe.json()["prefilled_answers"]

    q_workday = await client.post(f"/api/v1/jobs/{defense['job_id']}/queue", json={})
    assert q_workday.status_code == 200

    # Approve Stripe -> SUBMITTED, consumes 1 credit (5 -> 4), saves proof receipt
    sub_ok = await client.post(
        f"/api/v1/review-queue/{q_stripe.json()['match_id']}/approve", json={}
    )
    assert sub_ok.status_code == 200
    assert sub_ok.json()["status"] == "SUBMITTED"
    assert sub_ok.json()["credit_balance"] == 4
    assert sub_ok.json()["proof_key"]

    # Approve Workday -> NEEDS_USER_ACTION (Chrome Extension handoff) + auto-refund (4 -> 3 -> 4!)
    sub_wd = await client.post(
        f"/api/v1/review-queue/{q_workday.json()['match_id']}/approve", json={}
    )
    assert sub_wd.status_code == 200
    assert sub_wd.json()["status"] == "NEEDS_USER_ACTION"
    assert sub_wd.json()["credit_refunded"] is True
    assert sub_wd.json()["credit_balance"] == 4

    # Simulate inbound Stripe interview invite -> automatically moves Stripe Kanban status to INTERVIEW!
    inbound = await client.post(
        "/api/v1/webhooks/inbound-email",
        json={
            "to_alias": inbox_alias,
            "sender": "recruiting@stripe.com",
            "subject": "Interview Invitation — Backend Software Engineer at Stripe",
            "body": "We loved your application and would like to schedule a technical interview.",
        },
    )
    assert inbound.status_code == 200
    assert inbound.json()["classification"] == "INTERVIEW_INVITE"
    assert inbound.json()["kanban_updated_to"] == "INTERVIEW"

    # Verify Stripe webhook idempotency & double-entry billing audit trail
    wh1 = await client.post(
        "/api/v1/webhooks/stripe",
        json={"id": "evt_12345", "type": "checkout.session.completed", "user_id": auth_data["user"]["id"], "credits": 100},
    )
    assert wh1.json()["status"] == "processed"
    wh2 = await client.post(
        "/api/v1/webhooks/stripe",
        json={"id": "evt_12345", "type": "checkout.session.completed", "user_id": auth_data["user"]["id"], "credits": 100},
    )
    assert wh2.json()["status"] == "duplicate_ignored"

    billing = await client.get("/api/v1/billing/summary")
    assert billing.status_code == 200
    assert billing.json()["credit_balance"] == 104  # 5 - 1 (Stripe) - 1 + 1 (Workday refund) + 100 (pack)


@pytest.mark.asyncio
async def test_public_tools_interview_and_mcp_server(client: AsyncClient) -> None:
    # Public transparent pricing & llms.txt work with zero authentication
    pricing = await client.get("/api/v1/pricing")
    assert pricing.status_code == 200
    assert len(pricing.json()["plans"]) == 3

    llms = await client.get("/llms.txt")
    assert llms.status_code == 200
    assert "SmartResume" in llms.text

    # Public instant <60s preview works with zero authentication
    preview = await client.post(
        "/api/v1/tools/instant-preview",
        json={
            "resume_text": "Python, FastAPI, PostgreSQL, React, Docker engineer.\n- Built distributed APIs cutting latency by 45%.",
            "target_role": "Backend Engineer",
        },
    )
    assert preview.status_code == 200
    assert "Python" in preview.json()["verified_skills_found"]
    assert len(preview.json()["sample_matches"]) >= 2

    # Mock interviewer flow
    auth_data = await _register_and_seed_graph(client, "mcp@smartresume.dev")
    token = auth_data["access_token"]

    iv_start = await client.post(
        "/api/v1/interviews/start",
        json={"role": "Backend Software Engineer", "company": "Stripe"},
    )
    assert iv_start.status_code == 201
    sid = iv_start.json()["id"]

    iv_ans = await client.post(
        f"/api/v1/interviews/{sid}/answer",
        json={
            "answer_text": "During my internship at Acme Cloud, I redesigned our synchronous Python API into async FastAPI with PostgreSQL connection pooling, cutting p95 latency by 42%."
        },
    )
    assert iv_ans.status_code == 200
    assert iv_ans.json()["evaluation"]["overall_score"] >= 70

    # Remote MCP server: initialize, tools/list, and authenticated tools/call
    mcp_init = await client.post("/mcp", json={"id": 1, "method": "initialize"})
    assert mcp_init.status_code == 200
    assert mcp_init.json()["result"]["serverInfo"]["name"] == "smartresume-mcp"

    mcp_list = await client.post("/mcp", json={"id": 2, "method": "tools/list"})
    assert len(mcp_list.json()["result"]["tools"]) >= 9

    mcp_credits = await client.post(
        "/mcp",
        headers={"Authorization": f"Bearer {token}"},
        json={"id": 3, "method": "tools/call", "params": {"name": "get_credit_balance", "arguments": {}}},
    )
    assert mcp_credits.status_code == 200
    assert mcp_credits.json()["result"]["content"][0]["json"]["credit_balance"] == 5
