"""Comprehensive end-to-end verification for all 5 SmartResume Pro features."""

from __future__ import annotations

import io
import zipfile

import pdfplumber
import pytest
from docx import Document
from httpx import AsyncClient

from smartresume.integrations.job_scraper import (
    UnsafeURLError,
    _extract_linkedin_job_id,
    _parse_linkedin_guest_html,
    parse_job_html,
    validate_public_http_url,
)


async def _register_pro_user(client: AsyncClient, email: str) -> str:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Alex Rivera"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    # Activate Pro plan (+50 monthly credits on top of 5 signup credits = 55)
    up = await client.post("/api/v1/billing/plan", json={"plan_code": "pro_monthly"})
    assert up.status_code == 200

    # Populate verified ExperienceGraph
    g = await client.put(
        "/api/v1/experience-graph",
        json={
            "summary": "Backend engineer with 3 years building Python FastAPI microservices and PostgreSQL pipelines.",
            "skills": [
                {"name": "Python", "category": "Languages", "source": "resume"},
                {"name": "FastAPI", "category": "Backend", "source": "resume"},
                {"name": "PostgreSQL", "category": "Databases", "source": "resume"},
                {"name": "Docker", "category": "Cloud & Tools", "source": "resume"},
            ],
            "work_experiences": [
                {
                    "id": "exp-1",
                    "title": "Software Engineer",
                    "company": "Northstar Labs",
                    "location": "Vancouver, BC",
                    "start_date": "Jan 2024",
                    "end_date": "Present",
                    "bullets": [
                        "Built FastAPI REST microservices serving 250k daily requests with 99.95% uptime.",
                        "Optimized PostgreSQL indexes and query plans, cutting p95 latency by 48%.",
                    ],
                }
            ],
            "projects": [
                {
                    "id": "proj-1",
                    "name": "CloudPulse Monitor",
                    "date": "2025",
                    "tech_stack": ["Python", "Docker", "PostgreSQL"],
                    "bullets": ["Engineered real-time telemetry ingestion pipeline processing 5k events/sec."],
                }
            ],
            "educations": [
                {
                    "institution": "Simon Fraser University",
                    "degree": "B.Sc. Computing Science",
                    "start_date": "2020",
                    "end_date": "2024",
                    "gpa": "3.85/4.33",
                }
            ],
        },
    )
    assert g.status_code == 200
    return user_id


@pytest.mark.asyncio
async def test_pro_1_inline_editor_ats_rescore_and_unsaved_bullet_rewrite(client: AsyncClient) -> None:
    await _register_pro_user(client, "pro-editor@smartresume.dev")

    jd = (
        "Hiring a Backend Software Engineer skilled in Python, FastAPI, PostgreSQL, Docker, and Redis "
        "to design low-latency REST APIs and distributed services."
    )
    res = await client.post(
        "/api/v1/kits/tailor",
        json={"role": "Backend Software Engineer", "company": "Acme Cloud", "job_description": jd},
    )
    assert res.status_code == 201
    kit = res.json()
    kit_id = kit["id"]

    # Inline edit: add Redis to skills, add a new bullet + blank bullet (should be stripped), update summary
    payload = kit["payload"]
    payload["tailored_summary"] = "Backend engineer specializing in Python, FastAPI, PostgreSQL, Docker, and Redis APIs."
    payload["skills_by_category"]["Databases"] = ["PostgreSQL", "Redis"]
    payload["experiences"][0]["bullets"].append(
        {"source_node_id": "exp-1", "original_text": "", "text": "   ", "added_keywords": []}
    )
    payload["experiences"][0]["bullets"].append(
        {
            "source_node_id": "exp-1",
            "original_text": "",
            "text": "Deployed Redis caching layer that reduced database read load by 35%.",
            "added_keywords": ["Redis"],
        }
    )

    patch = await client.patch(
        f"/api/v1/kits/{kit_id}/payload",
        json={"payload": payload, "style_options": {"show_summary": True, "accent_color": "#4F46E5"}},
    )
    assert patch.status_code == 200
    updated = patch.json()
    # Blank bullet stripped cleanly; Redis now reflected in matched skills & updated PDF/DOCX
    bullets_after = [b["text"] for b in updated["payload"]["experiences"][0]["bullets"]]
    assert all(b.strip() for b in bullets_after)
    assert any("Redis" in b for b in bullets_after)
    assert updated["payload"]["ats_score_after"] > 0

    # AI Bullet Rewrite works even for an unsaved new bullet draft (index beyond saved list)
    rw = await client.post(
        f"/api/v1/kits/{kit_id}/rewrite-bullet",
        json={
            "section": "experience",
            "item_index": 0,
            "bullet_index": 99,
            "instruction": "Make more concise with metrics",
            "bullet_text": "Built automated CI pipeline reducing deploy time from 30 minutes to 4 minutes.",
        },
    )
    assert rw.status_code == 200
    assert len(rw.json()["variants"]) >= 1

    # Switch templates cleanly + verify 1-page PDF & valid DOCX downloads
    for tpl in ("harvard", "modern", "classic", "latex_swe"):
        t_res = await client.patch(f"/api/v1/kits/{kit_id}/template", json={"template_name": tpl})
        assert t_res.status_code == 200

    pdf_r = await client.get(f"/api/v1/kits/{kit_id}/download?format=pdf")
    assert pdf_r.status_code == 200
    with pdfplumber.open(io.BytesIO(pdf_r.content)) as doc:
        assert len(doc.pages) == 1

    docx_r = await client.get(f"/api/v1/kits/{kit_id}/download?format=docx")
    assert docx_r.status_code == 200
    d = Document(io.BytesIO(docx_r.content))
    assert len(d.paragraphs) > 3


@pytest.mark.asyncio
async def test_pro_2_cover_letters_and_3_application_packet_zip(client: AsyncClient) -> None:
    await _register_pro_user(client, "pro-packet@smartresume.dev")

    # Add a saved screening answer so Packet .zip includes it
    ans_res = await client.post(
        "/api/v1/answers",
        json={
            "question_text": "Are you authorized to work in Canada?",
            "answer_text": "Yes, authorized to work in Canada with no sponsorship needed.",
            "category": "work_auth",
        },
    )
    assert ans_res.status_code == 201

    res = await client.post(
        "/api/v1/kits/tailor",
        json={
            "role": "Platform Engineer",
            "company": "Helios Systems",
            "job_description": "Seeking a Platform Engineer experienced in Python, FastAPI, Docker, and PostgreSQL.",
        },
    )
    assert res.status_code == 201
    kit_id = res.json()["id"]

    # Download Packet .zip even before manually generating cover letter -> auto-generates & bundles all 5 files!
    zip_r = await client.get(f"/api/v1/kits/{kit_id}/packet.zip")
    assert zip_r.status_code == 200
    assert zip_r.headers["content-type"] == "application/zip"

    with zipfile.ZipFile(io.BytesIO(zip_r.content)) as zf:
        names = zf.namelist()
        assert any(n.endswith("_Resume.pdf") for n in names)
        assert any(n.endswith("_Resume.docx") for n in names)
        assert any(n.endswith("_Cover_Letter.pdf") for n in names)
        assert any(n.endswith("_Cover_Letter.docx") for n in names)
        assert "Screening_Answers.txt" in names

        # Verify both PDFs inside the packet are strict 1-page PDFs
        res_pdf_name = next(n for n in names if n.endswith("_Resume.pdf"))
        cl_pdf_name = next(n for n in names if n.endswith("_Cover_Letter.pdf"))
        with pdfplumber.open(io.BytesIO(zf.read(res_pdf_name))) as rdoc:
            assert len(rdoc.pages) == 1
        with pdfplumber.open(io.BytesIO(zf.read(cl_pdf_name))) as cdoc:
            assert len(cdoc.pages) == 1

        # Verify Cover Letter DOCX inside packet is a valid Word document
        cl_docx_name = next(n for n in names if n.endswith("_Cover_Letter.docx"))
        cl_doc = Document(io.BytesIO(zf.read(cl_docx_name)))
        assert any("Helios Systems" in p.text or "Platform Engineer" in p.text for p in cl_doc.paragraphs)

        answers_txt = zf.read("Screening_Answers.txt").decode("utf-8")
        assert "authorized to work in Canada" in answers_txt

    # Edit cover letter and confirm PDF & DOCX update cleanly
    new_body = (
        "November 29, 2026\n\n"
        "Hiring Manager\nHelios Systems\n\n"
        "Re: Application for Platform Engineer\n\n"
        "Dear Hiring Manager,\n\n"
        "I am excited to apply for the Platform Engineer role at Helios Systems with verified Python and FastAPI experience.\n\n"
        "Sincerely,\nAlex Rivera"
    )
    ep = await client.patch(f"/api/v1/kits/{kit_id}/cover-letter", json={"body": new_body})
    assert ep.status_code == 200
    cl_pdf = await client.get(f"/api/v1/kits/{kit_id}/cover-letter/download?format=pdf")
    assert cl_pdf.status_code == 200
    with pdfplumber.open(io.BytesIO(cl_pdf.content)) as cdoc:
        assert len(cdoc.pages) == 1
        assert "Helios Systems" in (cdoc.pages[0].extract_text() or "")


def test_pro_3_job_url_scraper_ssrf_and_parsers(monkeypatch: pytest.MonkeyPatch) -> None:
    # SSRF protection blocks private/loopback/non-HTTP URLs
    for bad in ("http://127.0.0.1/admin", "http://localhost:8000/secret", "file:///etc/passwd", "http://169.254.169.254/latest"):
        with pytest.raises(UnsafeURLError):
            validate_public_http_url(bad)

    # Public domain names MUST pass validation (regression test for IP-literal bug!)
    monkeypatch.setattr(
        "smartresume.integrations.job_scraper.socket.getaddrinfo",
        lambda host, port, type=0: [(2, 1, 6, "", ("93.184.216.34", 443))],
    )
    assert validate_public_http_url("https://boards.greenhouse.io/stripe/jobs/12345") == (
        "https://boards.greenhouse.io/stripe/jobs/12345"
    )

    # LinkedIn job ID extraction across all common LinkedIn URL formats
    assert _extract_linkedin_job_id("https://www.linkedin.com/jobs/view/software-engineer-4123456789/") == "4123456789"
    assert _extract_linkedin_job_id("https://www.linkedin.com/jobs/search/?currentJobId=4198765432") == "4198765432"

    # LinkedIn guest API HTML parser
    li_html = """
    <h2 class="top-card-layout__title">Backend Software Engineer</h2>
    <a class="topcard__org-name-link">Stripe</a>
    <span class="topcard__flavor topcard__flavor--bullet">Toronto, ON</span>
    <div class="show-more-less-html__markup">
      <p>Build reliable payment APIs using Python, Ruby, and distributed databases at global scale.</p>
    </div>
    """
    parsed_li = _parse_linkedin_guest_html(li_html, "https://www.linkedin.com/jobs/view/4123456789/")
    assert parsed_li is not None
    assert parsed_li.title == "Backend Software Engineer"
    assert parsed_li.company == "Stripe"
    assert parsed_li.location == "Toronto, ON"
    assert "payment APIs" in parsed_li.job_description

    # JSON-LD JobPosting extraction
    jsonld_html = """
    <html><head><script type="application/ld+json">
    {"@context":"https://schema.org","@type":"JobPosting","title":"Data Engineer",
     "hiringOrganization":{"@type":"Organization","name":"Shopify"},
     "jobLocationType":"TELECOMMUTE",
     "description":"<p>Design scalable data pipelines in Python and SQL for merchant analytics across Canada.</p>"}
    </script></head><body></body></html>
    """
    parsed_ld = parse_job_html(jsonld_html, "https://careers.shopify.com/jobs/123")
    assert parsed_ld.title == "Data Engineer"
    assert parsed_ld.company == "Shopify"
    assert parsed_ld.location == "Remote"
    assert parsed_ld.source == "json_ld"

    # Bot wall detection gives clean actionable guidance instead of dumping Cloudflare text
    cf_html = "<html><head><title>Just a moment...</title></head><body>Enable JavaScript and cookies to continue.</body></html>"
    with pytest.raises(ValueError, match="blocks automated page reads"):
        parse_job_html(cf_html, "https://example.com/jobs/999")


@pytest.mark.asyncio
async def test_pro_4_hosted_resume_links_and_recruiter_analytics(client: AsyncClient) -> None:
    await _register_pro_user(client, "pro-hosted@smartresume.dev")

    res = await client.post(
        "/api/v1/kits/tailor",
        json={
            "role": "Senior Python Developer",
            "company": "Cascadia Tech",
            "job_description": "Looking for a Senior Python Developer with FastAPI, PostgreSQL, and Docker.",
        },
    )
    assert res.status_code == 201
    kit_id = res.json()["id"]

    # Publish with custom slug
    pub = await client.patch(
        f"/api/v1/kits/{kit_id}/hosted",
        json={"is_public": True, "slug": "alex-cascadia-2026", "allow_download": True},
    )
    assert pub.status_code == 200
    assert pub.json()["slug"] == "alex-cascadia-2026"
    assert pub.json()["download_count"] == 0

    # Simulate recruiter opening hosted link from LinkedIn on mobile, then downloading PDF on desktop
    v1 = await client.get(
        "/api/v1/r/alex-cascadia-2026",
        headers={"Referer": "https://www.linkedin.com/in/hiring-manager", "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0)"},
    )
    assert v1.status_code == 200
    assert v1.json()["view_count"] == 1
    assert "Alex Rivera" in v1.json()["html"]

    dl = await client.get(
        "/api/v1/r/alex-cascadia-2026/pdf",
        headers={"Referer": "https://mail.google.com/", "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X)"},
    )
    assert dl.status_code == 200
    with pdfplumber.open(io.BytesIO(dl.content)) as pdoc:
        assert len(pdoc.pages) == 1

    # Verify full recruiter analytics payload returned to candidate
    meta = await client.get(f"/api/v1/kits/{kit_id}/hosted")
    assert meta.status_code == 200
    h = meta.json()["hosted"]
    assert h["view_count"] == 1
    assert h["download_count"] == 1
    assert h["analytics"]["referrers"]["LinkedIn"] == 1
    assert h["analytics"]["devices"]["Mobile"] == 1
    assert len(h["analytics"]["recent_events"]) == 2
    assert h["analytics"]["recent_events"][0]["type"] == "pdf_download"
    assert h["analytics"]["recent_events"][0]["source"] == "Gmail"

    # Disable PDF download -> returns 404
    await client.patch(f"/api/v1/kits/{kit_id}/hosted", json={"is_public": True, "allow_download": False})
    dl_blocked = await client.get("/api/v1/r/alex-cascadia-2026/pdf")
    assert dl_blocked.status_code == 404

    # Make private -> returns 404 on view
    await client.patch(f"/api/v1/kits/{kit_id}/hosted", json={"is_public": False})
    v_blocked = await client.get("/api/v1/r/alex-cascadia-2026")
    assert v_blocked.status_code == 404


@pytest.mark.asyncio
async def test_pro_5_unlimited_mock_interviews_scorecard_and_credits(client: AsyncClient) -> None:
    await _register_pro_user(client, "pro-interview@smartresume.dev")

    bal_before = (await client.get("/api/v1/billing/summary")).json()["credit_balance"]
    assert bal_before == 55  # 5 signup + 50 Pro monthly

    # Start 3 mock interviews (past Free's 2/month limit) -> unlimited on Pro with 0 credits spent!
    session_ids: list[str] = []
    for idx in range(3):
        st = await client.post(
            "/api/v1/interviews/start",
            json={
                "role": "Registered Nurse (NICU)" if idx == 0 else f"Operations Manager {idx}",
                "company": "BC Children's Hospital" if idx == 0 else "Metro Health",
                "job_description": "Deliver compassionate patient care and coordinate multidisciplinary clinical rounds.",
            },
        )
        assert st.status_code == 201
        session_ids.append(st.json()["id"])
        # Multi-industry sanity check: non-SWE roles should not get "scalable system" questions
        first_q = st.json()["turns"][0]["content"]
        assert "scalable system" not in first_q.lower()

    bal_after = (await client.get("/api/v1/billing/summary")).json()["credit_balance"]
    assert bal_after == 55

    # Complete all 4 STAR answers on session 0 -> triggers is_completed + Scorecard summary
    sid = session_ids[0]
    for q_idx in range(4):
        ans = await client.post(
            f"/api/v1/interviews/{sid}/answer",
            json={
                "answer_text": (
                    f"During shift {q_idx + 1} at the unit, I led the handoff triage workflow, "
                    "coordinated with three clinicians to resolve an escalation, and reduced response time by 30%."
                )
            },
        )
        assert ans.status_code == 200
    final_sess = ans.json()["session"]
    assert final_sess["is_completed"] is True
    assert final_sess["answered_count"] == 4
    assert final_sess["summary"]["verdict"] in {
        "Strong Hire",
        "Hire Ready",
        "Close - Polish Metrics",
        "Needs STAR Practice",
    }
    assert set(final_sess["summary"]["star_averages"].keys()) == {"situation", "task", "action", "result"}

    # Generate Thank-You email
    ty = await client.post(f"/api/v1/interviews/{sid}/thank-you", json={"interviewer_name": "Dr. Patel"})
    assert ty.status_code == 200
    assert "BC Children's Hospital" in ty.json()["subject"]
    assert "Dr. Patel" in ty.json()["body"]

    # Delete a session cleanly
    d_res = await client.delete(f"/api/v1/interviews/{session_ids[1]}")
    assert d_res.status_code == 204
    listed = await client.get("/api/v1/interviews")
    assert len(listed.json()) == 2


def test_github_readme_extractor_and_stale_placeholder_refresh() -> None:
    from smartresume.domain.experience import ProjectNode
    from smartresume.integrations.enrichers import _extract_readme_bullets, _humanize_repo_name
    from smartresume.services.studio_service import _merge_projects

    assert _humanize_repo_name("premier-league-forecast-engine") == "Premier League Forecast Engine"
    assert _humanize_repo_name("sfu-ai-api") == "SFU AI API"

    readme = """
    # Premier League Match Outcome Prediction

    End-to-end machine learning pipeline predicting Premier League match outcomes from strictly pre-match historical features across 7,600 matches.

    ## Environment Setup
    ```bash
    pip install -r requirements.txt
    ```

    ## Data & Modeling
    - Evaluates Logistic Regression, XGBoost, and PyTorch neural networks against Bet365 bookmaker odds.
    - Runs a Monte Carlo season simulator with reproducible Docker Compose containers and pytest validation.
    """
    bullets = _extract_readme_bullets(readme, "", "premier-league-forecast-engine", ["Python", "PyTorch", "Docker"], ["models.py"])
    assert len(bullets) == 3
    assert not any("pip install" in b.lower() for b in bullets)
    assert any("7,600 matches" in b for b in bullets)

    # Merging refreshed GitHub project replaces old 1-line placeholder bullets while preserving rich CV projects
    old_cv = ProjectNode(name="TitanSwarm", bullets=["Built custom RAG engine in Python."], source="resume")
    old_gh = ProjectNode(
        name="premier-league-forecast-engine",
        url="https://github.com/ttn54/premier-league-forecast-engine",
        bullets=["Built with Python (1 GitHub stars)."],
        source="github",
    )
    fresh_gh = ProjectNode(
        name="Premier League Forecast Engine",
        url="https://github.com/ttn54/premier-league-forecast-engine",
        tech_stack=["Python", "PyTorch", "scikit-learn", "XGBoost", "Docker"],
        github_verified_tech=["Python", "PyTorch", "scikit-learn", "XGBoost", "Docker"],
        bullets=bullets,
        source="github",
    )
    merged = _merge_projects([old_cv, old_gh], [fresh_gh])
    assert len(merged) == 2
    assert merged[0].bullets == ["Built custom RAG engine in Python."]
    assert merged[1].name == "Premier League Forecast Engine"
    assert len(merged[1].bullets) == 3
    assert "Built with Python" not in merged[1].bullets[0]


def test_setup_bullet_filter_brave_skills_and_contact_spacing() -> None:
    from smartresume.ai.tailor import _deterministic_tailor, validate_and_build_diff
    from smartresume.documents.renderer import _contact_items
    from smartresume.domain.experience import (
        EducationNode,
        ExperienceGraphData,
        ProjectNode,
        VerifiedSkill,
    )
    from smartresume.integrations.enrichers import (
        _extract_readme_bullets,
        is_setup_instruction_bullet,
    )
    from smartresume.services.studio_service import _merge_projects

    # 1. Contact location normalization ("Vancouver,BC" -> "Vancouver, BC")
    contact = _contact_items({"location": "Vancouver,BC", "email": "zen@sfu.ca"})
    assert contact[0][0] == "Vancouver, BC"

    # 2. Setup/CLI instruction detector catches broken README fragments & keeps real bullets
    assert is_setup_instruction_bullet(
        "Download the Premier League (E0.csv) files for seasons 2006/07–2025/26 from Football-Data.co.uk into data/ (data/ is gitignored)."
    )
    assert is_setup_instruction_bullet("Or run any single command directly inside the container:.")
    assert is_setup_instruction_bullet("To rebuild merged_premier_league_data.csv from scratch:.")
    assert not is_setup_instruction_bullet(
        "Engineered a PyTorch MatchNN and HistGradientBoosting match-outcome pipeline evaluated via 10,000-iteration Monte Carlo simulations."
    )

    # 3. Offline README extractor skips ## 1. Environment Setup and ## 2. Data Preparation completely
    tricky_readme = """
    # Premier League Forecast Engine

    ## 1. Environment Setup
    Or run any single command directly inside the container:
    ```bash
    docker compose run --rm forecast python models.py
    ```

    ## 2. Data Preparation
    Download the Premier League (E0.csv) files for seasons 2006/07-2025/26 from Football-Data.co.uk into data/ (data/ is gitignored).
    To rebuild merged_premier_league_data.csv from scratch:
    ```bash
    python clean_data.py
    ```

    ## 3. Core Pipeline
    - `elo.py` computes strictly pre-match Elo ratings with inter-season mean regression across 20 Premier League seasons.
    - `models.py` trains and tunes Random Forest, HistGradientBoosting, and PyTorch MatchNN classifiers evaluated against Bet365 odds.
    - `simulation.py` executes 10,000-iteration retrospective Monte Carlo season simulations with strict temporal cutoff leakage prevention and Brier score tracking.
    """
    extracted = _extract_readme_bullets(
        tricky_readme,
        "",
        "premier-league-forecast-engine",
        ["Python", "Docker", "PyTorch", "scikit-learn", "XGBoost"],
        ["elo.py", "models.py", "simulation.py"],
    )
    assert len(extracted) == 3
    assert all(not is_setup_instruction_bullet(b) for b in extracted)
    assert any("Monte Carlo" in b for b in extracted)
    assert any("PyTorch" in b or "HistGradientBoosting" in b for b in extracted)

    # 4. _merge_projects replaces stale setup-command bullets on re-verify
    stale_pl = ProjectNode(
        name="Premier League Forecast Engine",
        url="https://github.com/ttn54/premier-league-forecast-engine",
        tech_stack=["Python", "Docker", "PyTorch"],
        bullets=[
            "Download the Premier League (E0.csv) files for seasons 2006/07-2025/26 from Football-Data.co.uk into data/.",
            "Or run any single command directly inside the container:.",
            "To rebuild merged_premier_league_data.csv from scratch:.",
        ],
        source="github",
    )
    fresh_pl = ProjectNode(
        name="Premier League Forecast Engine",
        url="https://github.com/ttn54/premier-league-forecast-engine",
        tech_stack=["Python", "Docker", "pytest", "PyTorch", "scikit-learn", "XGBoost"],
        github_verified_tech=["Python", "Docker", "pytest", "PyTorch", "scikit-learn", "XGBoost"],
        bullets=extracted,
        source="github",
    )
    refreshed = _merge_projects([stale_pl], [fresh_pl])
    assert len(refreshed) == 1
    assert all(not is_setup_instruction_bullet(b) for b in refreshed[0].bullets)

    # 5. Brave JD tailoring: preserves AI & Data + Backend & Full-Stack skills AND scrubs stale setup bullets
    brave_jd = """
    Software Development Interns - Waterloo University (Remote)
    Build and maintain ETL pipelines for ingesting, transforming, and loading structured and unstructured data.
    Develop backend services and tooling in Python and TypeScript to support data processing workflows and API integrations.
    Integrate and optimize LLM inference pipelines, including prompt engineering, model serving, and evaluation.
    Deploy and manage containerized workloads on Kubernetes.
    Prototype privacy-enhancing features in C++ or Rust, HTML, CSS, JavaScript using Git and GitHub.
    """
    graph = ExperienceGraphData(
        full_name="Zen Nguyen",
        location="Vancouver,BC",
        educations=[EducationNode(institution="Simon Fraser University", degree="BSc Computing Science", gpa="3.79/4.33")],
        skills=[
            VerifiedSkill(name=n, category=c, source="resume")
            for n, c in [
                ("Python", "Languages"),
                ("TypeScript", "Languages"),
                ("JavaScript", "Languages"),
                ("C++", "Languages"),
                ("HTML/CSS", "Languages"),
                ("Java", "Languages"),
                ("SQL", "Languages"),
                ("Git", "Cloud, Databases & Tools"),
                ("Kubernetes", "Cloud, Databases & Tools"),
                ("AWS (EC2)", "Cloud, Databases & Tools"),
                ("Docker", "Cloud, Databases & Tools"),
                ("PostgreSQL", "Cloud, Databases & Tools"),
                ("Azure", "Cloud, Databases & Tools"),
                ("GitHub Actions", "Cloud, Databases & Tools"),
                ("CI/CD", "Cloud, Databases & Tools"),
                ("Nginx", "Cloud, Databases & Tools"),
                ("pytest", "Cloud, Databases & Tools"),
                ("Playwright", "Cloud, Databases & Tools"),
                ("RAG Architecture", "AI & Data"),
                ("LangChain", "AI & Data"),
                ("OpenAI API", "AI & Data"),
                ("PyTorch", "AI & Data"),
                ("scikit-learn", "AI & Data"),
                ("XGBoost", "AI & Data"),
                ("FastAPI", "Backend & Full-Stack"),
                ("Node.js", "Backend & Full-Stack"),
                ("React", "Backend & Full-Stack"),
                ("RESTful APIs", "Backend & Full-Stack"),
            ]
        ],
        projects=[
            ProjectNode(
                name="TitanSwarm",
                tech_stack=["Python", "Docker", "PostgreSQL", "GitHub Actions", "CI/CD", "Nginx"],
                github_verified_tech=["Python", "Docker", "PostgreSQL"],
                bullets=[
                    "Built a zero-hallucination RAG engine using LangChain, OpenAI API, and FAISS vector search.",
                    "Architected an autonomous Python data scraping and RESTful API workflow containerized with Docker.",
                ],
                source="resume",
            ),
            ProjectNode(
                name="SFU Course Tracker",
                tech_stack=["TypeScript", "Python", "JavaScript", "FastAPI", "Node.js", "React"],
                github_verified_tech=["TypeScript", "Python", "FastAPI", "Docker"],
                bullets=[
                    "Engineered an Asyncio scraping pipeline in Python and FastAPI increasing throughput by 10x.",
                    "Migrated full-stack platform from Azure to AWS (EC2) using Docker container orchestration.",
                ],
                source="resume",
            ),
            stale_pl,
            ProjectNode(
                name="Casino Run",
                tech_stack=["Java", "JUnit", "Maven"],
                bullets=["Architected a custom 2D grid-based arcade game engine in Java with 60-FPS rendering."],
                source="resume",
            ),
        ],
    )
    payload = _deterministic_tailor(graph, role="Software Development Intern", company="Brave", job_description=brave_jd)
    cleaned, _diffs = validate_and_build_diff(graph, payload, job_description=brave_jd, tailor_mode="grounded")

    assert len(cleaned.projects) == 3
    assert "AI & Data" in cleaned.skills_by_category
    assert "Backend & Full-Stack" in cleaned.skills_by_category
    assert "Languages" in cleaned.skills_by_category
    assert "Cloud, Databases & Tools" in cleaned.skills_by_category
    total_skills = sum(len(v) for v in cleaned.skills_by_category.values())
    assert total_skills <= 18
    for p in cleaned.projects:
        assert len(p.bullets) >= 1
        for b in p.bullets:
            assert not is_setup_instruction_bullet(b.text)
            assert "E0.csv" not in b.text
            assert "directly inside the container" not in b.text


def test_project_ranking_word_boundary_and_capability_clusters() -> None:
    from smartresume.ai.tailor import _rank_projects_for_jd, detect_domain
    from smartresume.domain.experience import ProjectNode

    projects = [
        ProjectNode(
            name="Casino Run (2D Arcade Engine)",
            tech_stack=["Java", "JUnit", "Maven"],
            bullets=[
                "Managed project build automation using Apache Maven and validated core engine logic with JUnit testing.",
                "Architected a custom 2D grid-based arcade game engine in Java with 60-FPS rendering and MVC architecture.",
            ],
        ),
        ProjectNode(
            name="TitanSwarm (Autonomous AI Co-Pilot)",
            url="https://smartresume.dev",
            tech_stack=["Python", "Docker", "GitHub Actions", "CI/CD", "Nginx", "PostgreSQL"],
            bullets=[
                "Architected an autonomous AI Co-Pilot in Python with PostgreSQL and automated pytest testing.",
                "Containerized with Docker Compose and deployed with Nginx reverse proxy and GitHub Actions CI/CD.",
            ],
        ),
        ProjectNode(
            name="SFU Course Tracker",
            url="https://sfucourseplanner.me",
            tech_stack=["TypeScript", "Python", "JavaScript", "FastAPI", "Node.js", "Docker"],
            bullets=[
                "Migrated full-stack web platform from Azure to AWS (EC2) using Docker container orchestration.",
                "Designed a normalized database schema using SQLModel for fast relational queries.",
            ],
        ),
        ProjectNode(
            name="Premier League Forecast Engine",
            url="https://github.com/ttn54/premier-league-forecast-engine",
            tech_stack=["Python", "Docker", "pytest", "PyTorch", "scikit-learn", "XGBoost"],
            bullets=[
                "Engineered an end-to-end Python machine learning pipeline using PyTorch, scikit-learn, and XGBoost.",
                "Ran 10,000-iteration Monte Carlo simulations with automated pytest leakage tests in Docker.",
            ],
        ),
    ]

    enterprise_jd = """
    Intern Software Engineering Developer
    Contribute to software applications, services, automated test cases, deployments, and DevOps practices.
    Good knowledge of Java and Python. Basic knowledge of Database Management System (DBMS), Spring Boot,
    Continuous Integration Principles (DevOps), production support, Python Notebooks, and front-end web development.
    """
    ranked_ent = _rank_projects_for_jd(projects, enterprise_jd, detect_domain("Intern SWE", enterprise_jd))
    assert ranked_ent[0].name.startswith("TitanSwarm")
    assert ranked_ent[1].name == "SFU Course Tracker"
    assert not ranked_ent[0].name.startswith("Casino Run")

    game_jd = """
    Gameplay Software Engineer Intern
    Build 2D and 3D game engine systems in Java or C++, rendering loops, pathfinding, and JUnit tests.
    """
    ranked_game = _rank_projects_for_jd(projects, game_jd, detect_domain("Gameplay Intern", game_jd))
    assert ranked_game[0].name.startswith("Casino Run")


@pytest.mark.asyncio
async def test_retailor_stretch_in_place_and_delete_all_kits(client) -> None:
    await _register_pro_user(client, "stretch_bulk@example.com")
    cv_txt = (
        "Zen Nguyen\nVancouver, BC | zen@sfu.ca\n\n"
        "EDUCATION\nSimon Fraser University — BSc Computing Science\n\n"
        "SKILLS\nLanguages: Python, Java, SQL\nCloud & Tools: Docker, PostgreSQL, Git, GitHub Actions, JUnit, Maven\n\n"
        "PROJECTS\nTitanSwarm | Python, Docker, PostgreSQL\n"
        "- Built an autonomous workflow engine in Python with PostgreSQL and Docker Compose.\n"
    ).encode()
    up = await client.post(
        "/api/v1/experience-graph/upload-cv",
        files={"file": ("cv.txt", cv_txt, "text/plain")},
    )
    assert up.status_code == 200

    jd = (
        "Software Engineer Intern: Build backend services in Java and Spring Boot with Python, PostgreSQL, "
        "Redis, Kubernetes, Docker, and CI/CD pipelines."
    )
    k1 = await client.post(
        "/api/v1/kits/tailor",
        json={
            "role": "Software Engineer Intern",
            "company": "Acme Corp",
            "job_description": jd,
            "tailor_mode": "grounded",
        },
    )
    assert k1.status_code == 201
    kit1 = k1.json()
    assert kit1["payload"]["tailor_mode"] == "grounded"
    assert kit1["payload"]["study_checklist"] == []

    # Re-tailor the existing kit in place to stretch mode (should NOT create a duplicate kit)
    rt = await client.post(
        f"/api/v1/kits/{kit1['id']}/retailor",
        json={"tailor_mode": "stretch"},
    )
    assert rt.status_code == 200
    rt_kit = rt.json()
    assert rt_kit["id"] == kit1["id"]
    assert rt_kit["payload"]["tailor_mode"] == "stretch"
    assert len(rt_kit["payload"]["study_checklist"]) >= 1
    assert any(it["included_on_resume"] for it in rt_kit["payload"]["study_checklist"])

    # Create a second kit and verify DELETE /api/v1/kits removes all kits cleanly
    k2 = await client.post(
        "/api/v1/kits/tailor",
        json={
            "role": "Backend Intern",
            "company": "Beta Inc",
            "job_description": jd,
            "tailor_mode": "grounded",
        },
    )
    assert k2.status_code == 201

    listed_before = await client.get("/api/v1/kits")
    assert len(listed_before.json()) == 2

    del_all = await client.delete("/api/v1/kits")
    assert del_all.status_code == 200
    assert del_all.json()["deleted"] == 2

    listed_after = await client.get("/api/v1/kits")
    assert listed_after.json() == []


def test_zero_em_dashes_across_app_and_renderers() -> None:
    from pathlib import Path

    from smartresume.ai.tailor import _polish_bullet, _scrub_em_dash
    from smartresume.documents.renderer import (
        render_cover_letter_html,
        render_resume_html,
        render_resume_txt,
    )
    from smartresume.domain.experience import (
        TailoredBullet,
        TailoredProjectOut,
        TailoredResumePayload,
    )

    repo_root = Path(__file__).resolve().parents[3]
    for sub in ("apps/api/src", "apps/web/src"):
        base = repo_root / sub
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.is_file() and p.suffix in {".py", ".ts", ".tsx", ".css", ".html"} and "__pycache__" not in p.parts:
                assert "\u2014" not in p.read_text(encoding="utf-8", errors="ignore"), f"Em-dash found in {p}"

    assert "\u2014" not in _scrub_em_dash("Built platform \u2014 zero errors")
    assert "\u2014" not in _polish_bullet("Engineered RAG pipeline \u2014 fast and grounded.")

    payload = TailoredResumePayload(
        domain_detected="swe",
        tailored_summary="CS student \u2014 Python developer.",
        skills_by_category={"Languages": ["Python"]},
        projects=[
            TailoredProjectOut(
                source_node_id="p1",
                name="TitanSwarm \u2014 AI",
                date="2026",
                url="https://smartresume.dev",
                tech_stack=["Python"],
                bullets=[TailoredBullet(text="Built API \u2014 10x faster.", source_node_id="p1", original_text="Built API")],
            )
        ],
    )
    contact = {"full_name": "Zen Nguyen", "location": "Vancouver, BC", "email": "zen@sfu.ca"}
    html = render_resume_html(contact, payload)
    txt = render_resume_txt(contact, payload).decode("utf-8")
    cl_html = render_cover_letter_html("Dear Hiring Team,\n\nExcited about this role \u2014 thank you.", "SWE", "Acme")
    assert "\u2014" not in html
    assert "\u2014" not in txt
    assert "\u2014" not in cl_html


@pytest.mark.asyncio
async def test_ultra_mcp_inbox_answers_and_invoices_e2e(client) -> None:
    await _register_pro_user(client, "ultra_audit@example.com")

    # Upload CV so ExperienceGraph is populated for MCP & AI Answer drafting
    cv_txt = (
        b"Zen Nguyen\nVancouver, BC | zen@sfu.ca\n\n"
        b"EDUCATION\nSimon Fraser University - BSc Computing Science (3.79/4.33 GPA)\n\n"
        b"SKILLS\nLanguages: Python, TypeScript, SQL\nCloud & Tools: Docker, PostgreSQL, AWS, Git\n\n"
        b"PROJECTS\nTitanSwarm | Python, Docker, PostgreSQL\n"
        b"- Built an autonomous workflow engine in Python with PostgreSQL and Docker Compose.\n"
    )
    up = await client.post(
        "/api/v1/experience-graph/upload-cv",
        files={"file": ("cv.txt", cv_txt, "text/plain")},
    )
    assert up.status_code == 200

    # Generate personal Bearer token (sr_ext_...) for MCP client auth
    tok_res = await client.post("/api/v1/auth/extension-token", json={"label": "MCP Client"})
    assert tok_res.status_code == 201
    mcp_token = tok_res.json()["token"]
    assert mcp_token.startswith("sr_ext_")
    mcp_headers = {"Authorization": f"Bearer {mcp_token}"}

    # 1. MCP discovery + Streamable HTTP handshake (initialize, notifications/initialized, ping, tools/list)
    disc = await client.get("/mcp")
    assert disc.status_code == 200
    assert disc.json()["tools_count"] == 13

    init = await client.post("/mcp", json={"id": 1, "method": "initialize"})
    assert init.status_code == 200
    assert init.json()["result"]["protocolVersion"] == "2025-03-26"

    notif = await client.post("/mcp", json={"method": "notifications/initialized"})
    assert notif.status_code == 202

    ping = await client.post("/mcp", json={"id": 2, "method": "ping"})
    assert ping.status_code == 200

    # Pro user can call Read MCP tools, but Write MCP tools return JSON-RPC -32003 requiring Ultra
    read_graph = await client.post(
        "/mcp",
        headers=mcp_headers,
        json={"id": 3, "method": "tools/call", "params": {"name": "get_experience_graph", "arguments": {}}},
    )
    assert read_graph.status_code == 200
    assert read_graph.json()["result"]["content"][0]["type"] == "text"
    assert len(read_graph.json()["result"]["structuredContent"]["projects"]) >= 1

    write_blocked = await client.post(
        "/mcp",
        headers=mcp_headers,
        json={
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "upsert_answer",
                "arguments": {"question_text": "Need sponsorship?", "answer_text": "No"},
            },
        },
    )
    assert write_blocked.status_code == 200
    assert write_blocked.json()["error"]["code"] == -32003

    # Upgrade to Ultra (power_monthly): +250 credits & MCP write tools unlocked
    up_ultra = await client.post("/api/v1/billing/plan", json={"plan_code": "power_monthly"})
    assert up_ultra.status_code == 200
    assert up_ultra.json()["plan_code"] == "power_monthly"

    # Ultra MCP Write: tailor_resume -> generate_cover_letter -> list_tailored_resumes -> upsert_answer
    mcp_tailor = await client.post(
        "/mcp",
        headers=mcp_headers,
        json={
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "tailor_resume",
                "arguments": {
                    "role": "Backend Software Engineer Intern",
                    "company": "Stripe",
                    "job_description": "Build Python and PostgreSQL APIs in Docker with Kubernetes and Redis.",
                    "tailor_mode": "stretch",
                },
            },
        },
    )
    assert mcp_tailor.status_code == 200
    tailored_data = mcp_tailor.json()["result"]["structuredContent"]
    kit_id = tailored_data["kit_id"]
    assert tailored_data["payload"]["tailor_mode"] == "stretch"

    mcp_cl = await client.post(
        "/mcp",
        headers=mcp_headers,
        json={
            "id": 6,
            "method": "tools/call",
            "params": {"name": "generate_cover_letter", "arguments": {"kit_id": kit_id, "tone": "confident"}},
        },
    )
    assert mcp_cl.status_code == 200
    assert "Stripe" in mcp_cl.json()["result"]["structuredContent"]["body"]
    assert "\u2014" not in mcp_cl.json()["result"]["structuredContent"]["body"]

    mcp_list = await client.post(
        "/mcp",
        headers=mcp_headers,
        json={"id": 7, "method": "tools/call", "params": {"name": "list_tailored_resumes", "arguments": {}}},
    )
    assert mcp_list.status_code == 200
    assert len(mcp_list.json()["result"]["structuredContent"]["items"]) == 1

    # 2. Smart Reply Inbox workspace: paste real email -> regenerate draft -> edit draft -> delete
    triaged = await client.post(
        "/api/v1/inbox/triage",
        json={
            "sender": "hiring@brave.com",
            "subject": "Technical Interview - Software Engineer Intern at Brave",
            "body": "Hi Zen, we would love to schedule a 45-minute technical interview next Thursday.",
        },
    )
    assert triaged.status_code == 201
    msg = triaged.json()
    assert msg["classification"] == "INTERVIEW_INVITE"
    assert msg["draft_reply"]
    assert "\u2014" not in msg["draft_reply"]

    regen = await client.post(
        f"/api/v1/inbox/{msg['id']}/regenerate-draft",
        json={"tone": "concise", "instruction": "Confirm Thursday 2pm PT"},
    )
    assert regen.status_code == 200
    assert regen.json()["draft_reply"]

    edited = await client.patch(
        f"/api/v1/inbox/{msg['id']}/draft",
        json={"draft_reply": "Hi Brave Team, Thursday at 2pm PT works great! Best, Zen"},
    )
    assert edited.status_code == 200
    assert "2pm PT" in edited.json()["draft_reply"]

    del_msg = await client.delete(f"/api/v1/inbox/{msg['id']}")
    assert del_msg.status_code == 204

    # 3. Answer Library workspace: AI draft -> save -> inline edit -> delete
    draft = await client.post(
        "/api/v1/answers/draft-ai",
        json={"question_text": "Why are you interested in this backend engineering role?", "role_context": "Stripe SWE"},
    )
    assert draft.status_code == 200
    assert draft.json()["answer_text"]
    assert "\u2014" not in draft.json()["answer_text"]

    created_ans = await client.post(
        "/api/v1/answers",
        json={
            "question_text": "Will you require visa sponsorship?",
            "answer_text": "No, I do not require sponsorship.",
            "canonical_key": "visa_sponsorship",
        },
    )
    assert created_ans.status_code == 201
    ans_id = created_ans.json()["id"]

    patched_ans = await client.patch(
        f"/api/v1/answers/{ans_id}",
        json={"answer_text": "No, I am legally authorized to work in Canada without sponsorship."},
    )
    assert patched_ans.status_code == 200
    assert "Canada" in patched_ans.json()["answer_text"]

    del_ans = await client.delete(f"/api/v1/answers/{ans_id}")
    assert del_ans.status_code == 204

    # 4. Billing formal invoices endpoint
    inv = await client.get("/api/v1/billing/invoices")
    assert inv.status_code == 200
    assert "invoices" in inv.json() and isinstance(inv.json()["invoices"], list)
