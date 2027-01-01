"""Multi-industry resume parsing, tailoring, domain detection, and 1-page PDF quality regression suite."""

from __future__ import annotations

import io

import pdfplumber
import pytest
from httpx import AsyncClient

from smartresume.ai.tailor import _deterministic_tailor, detect_domain, validate_and_build_diff
from smartresume.documents.renderer import render_resume_html, render_resume_pdf, render_resume_txt
from smartresume.integrations.enrichers import (
    image_mime_type,
    is_image_resume,
    parse_cv_text_deterministic,
)


def test_domain_detection_weights_role_title_over_company_boilerplate() -> None:
    lightspeed_jd = (
        "We're looking for a Senior Financial Analyst to join our Financial Planning & Analysis (FP&A) team. "
        "Develop complex Excel models, budgeting, forecasting, month-end variance reporting, and P&L analysis. "
        "Lightspeed's cloud commerce software platform powers retail and hospitality merchants globally."
    )
    assert detect_domain("Senior Financial Analyst", lightspeed_jd) == "finance"
    assert detect_domain("Associate Management Consultant", "Market sizing, due diligence, client strategy.") == "consulting"
    assert detect_domain("Clinical Research Associate", "PCR, ELISA, Flow Cytometry, wet lab bench research.") == "research"
    assert detect_domain("Registered Nurse - NICU", "Bedside patient care, pediatric nursing, EHR charting.") == "healthcare"
    assert detect_domain("Embedded Computer Engineer", "C++, firmware, Arduino, hardware-software co-design.") == "hardware_ce"
    assert detect_domain("Growth Marketing Specialist", "Content marketing, SEO, digital campaigns, brand strategy.") == "marketing"
    assert detect_domain("Retail Operations Specialist", "Inventory replenishment, merchandising, POS, floor sets.") == "retail_ops"
    assert detect_domain("Backend Software Engineer", "Python, FastAPI, PostgreSQL, Docker, distributed APIs.") == "swe"


def test_cid_and_wingdings_cleanup_and_explicit_skill_parsing() -> None:
    raw = (
        "LEE BIO\n"
        "biostudent@sas.upenn.edu | (988) 555-5555 | Philadelphia, PA\n"
        "EDUCATION\n"
        "University of Pennsylvania, Philadelphia, PA May 20xx\n"
        "Candidate for Bachelor of Arts in Biological Basis of Behavior, GPA: 3.20/4.00\n"
        "RESEARCH EXPERIENCE\n"
        "Department of Otorhinolaryngology, University of Pennsylvania School of Medicine\n"
        "Laboratory Assistant Philadelphia, PA Spring 20xx (cid:882) Fall 20xx\n"
        "\uf0b7Performed(cid:3)image capturing of Purkinje neurons in postmortem tissue of Alzheimer patients.\n"
        "\uf0b7Assisted in intramuscular immunizations and tissue harvest for animal research.\n"
        "SKILLS\n"
        "Laboratory: Primer Design, PCR, ELISA, Flow Cytometry, Agarose Gel Electrophoresis\n"
        "Computer: Microsoft Office (Word, Excel, PowerPoint, Access), Peoplesoft\n"
    )
    graph = parse_cv_text_deterministic(raw)
    assert graph.contact is not None
    assert graph.contact.full_name == "LEE BIO"
    assert graph.contact.location == "Philadelphia, PA"
    assert len(graph.work_experiences) == 1
    assert graph.work_experiences[0].title == "Laboratory Assistant"
    assert len(graph.work_experiences[0].bullets) == 2
    assert "(cid:" not in graph.work_experiences[0].bullets[0]
    assert "\uf0b7" not in graph.work_experiences[0].bullets[0]
    skill_names = {s.name for s in graph.skills}
    assert {"PCR", "ELISA", "Flow Cytometry", "Primer Design"}.issubset(skill_names)
    assert "Microsoft Office (Word, Excel, PowerPoint, Access)" in skill_names


@pytest.mark.parametrize(
    ("role", "company", "jd", "expected_domain", "expected_heading", "raw_cv"),
    [
        (
            "Senior Financial Analyst",
            "Lightspeed Commerce",
            "Financial Planning & Analysis (FP&A), Excel modeling, budgeting, forecasting, variance analysis, P&L, VBA, Pigment.",
            "finance",
            "Financial & Technical Skills",
            (
                "ELLEN WASHINGTON\n"
                "(729) 555-1212 | student@wharton.upenn.edu | Vienna, VA\n"
                "EDUCATION\n"
                "UNIVERSITY OF PENNSYLVANIA - WHARTON SCHOOL, Philadelphia, PA December 20xx\n"
                "Bachelor of Science in Economics, Concentrations in Finance and Marketing | GPA: 3.74/4.00\n"
                "EXPERIENCE\n"
                "DEUTSCHE BANK, New York, NY\n"
                "Investment Banking Summer Analyst June 20xx - August 20xx\n"
                "• Built DCF, LBO, and accretion/dilution valuation models for $450mm equity offering.\n"
                "• Prepared client presentations analyzing capital structures and 2.0x leverage scenarios.\n"
                "CITI CORPORATE AND INVESTMENT BANKING, New York, NY\n"
                "Intern - Commodity Trading June 20xx - August 20xx\n"
                "• Streamlined weekly commodity market reporting with VBA, cutting prep time by 7.5%.\n"
                "ADDITIONAL\n"
                "Languages: Fluent Mandarin Chinese (spoken), business proficiency in French\n"
                "Computer: Microsoft Office (VBA, Solver, Crystal Ball), JMP\n"
            ),
        ),
        (
            "Registered Nurse - NICU & Pediatrics",
            "Children's Hospital of Philadelphia",
            "Registered Nurse (BSN/RN) for NICU & Pediatric unit: bedside patient care, lactation & breastfeeding support, EHR charting, family education.",
            "healthcare",
            "Clinical Skills & Competencies",
            (
                "Sandra Student-Nurse\n"
                "(215) 567-8910 | sandyvstudent@nursing.upenn.edu | Philadelphia, PA\n"
                "EDUCATION\n"
                "University of Pennsylvania, Philadelphia, PA December 20xx\n"
                "Bachelor of Science in Nursing (Accelerated Second Degree), GPA: 3.88/4.00\n"
                "SELECTED HEALTH-RELATED EXPERIENCE\n"
                "Children's Hospital of Philadelphia, Philadelphia, PA\n"
                "Student Nurse, Senior Leadership Clinical, NICU Fall 20xx - Present\n"
                "• Delivered bedside infant & neonatal care and breastfeeding support in the NICU.\n"
                "• Collected clinical survey data on hospital-wide breast milk management.\n"
                "Healthy Families Evaluation, Medford, MA\n"
                "Research Assistant Intern Summer 20xx - Present\n"
                "• Coded longitudinal interview data evaluating family education outcomes.\n"
            ),
        ),
        (
            "Retail Operations Specialist",
            "DICK'S Sporting Goods",
            "Inventory management, replenishment, order fulfillment, merchandising presentation, POS systems, cash handling, customer service.",
            "retail_ops",
            "Skills & Competencies",
            (
                "D A T  T O\n"
                "PROFILE\n"
                "My legal name is Dat To, I prefer to call by Peter. Dedicated student with strong math skills.\n"
                "CONTACT\n"
                "(306)-520 8263 | tat.tung1305@gmail.com | Regina, Saskatchewan\n"
                "EDUCATION\n"
                "Winston Knoll Collegiate 2022 - 2025\n"
                "High School Diploma\n"
                "Academic Average: 95%\n"
                "WORK EXPERIENCE\n"
                "Cook, Cashier, Barista\n"
                "Noodle & Rice Restaurant\n"
                "2024 - 2026\n"
                "Prepared kitchen orders during rush hours, raising prep efficiency by 50% with strict sanitation.\n"
                "Managed POS cash register and end-of-night cash out reconciliation with zero errors.\n"
                "Monitored perishable inventory daily, achieving 10% waste reduction.\n"
                "VOLUNTEER\n"
                "Community Food Bank Volunteer\n"
                "2024 - 2025\n"
                "Packed weekly food hampers for 120+ families and trained 8 student volunteers.\n"
            ),
        ),
    ],
)
def test_multi_industry_tailoring_html_txt_and_strict_1page_pdf(
    role: str,
    company: str,
    jd: str,
    expected_domain: str,
    expected_heading: str,
    raw_cv: str,
) -> None:
    graph = parse_cv_text_deterministic(raw_cv)
    payload = _deterministic_tailor(graph, role=role, company=company, job_description=jd)
    cleaned, _diffs = validate_and_build_diff(graph, payload, job_description=jd)

    assert cleaned.domain_detected == expected_domain
    assert cleaned.skills_by_category
    assert "Backend & Full-Stack" not in cleaned.skills_by_category
    assert "AI & Data" not in cleaned.skills_by_category
    assert "my legal name" not in cleaned.tailored_summary.lower()
    assert "i prefer to call" not in cleaned.tailored_summary.lower()

    contact = {
        "full_name": graph.contact.full_name,
        "email": graph.contact.email,
        "phone": graph.contact.phone,
        "location": graph.contact.location,
    }
    html = render_resume_html(contact, cleaned, template_name="harvard")
    txt = render_resume_txt(contact, cleaned).decode("utf-8")
    assert expected_heading.replace("&", "&amp;") in html
    assert expected_heading.upper() in txt
    assert "**" not in html
    assert "**" not in txt
    assert "GPA: 95%" not in html
    if expected_domain == "retail_ops":
        assert "Academic Average: 95%" in html
        assert any("Community Food Bank Volunteer" in p.name for p in cleaned.projects)

    for tpl in ("latex_swe", "harvard", "modern", "classic"):
        pdf_bytes = render_resume_pdf(contact, cleaned, template_name=tpl)
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            assert len(pdf.pages) == 1, f"{expected_domain} ({tpl}) overflowed 1 page"
            extracted = pdf.pages[0].extract_text() or ""
            assert "**" not in extracted
            assert len(extracted.split()) >= 120


@pytest.mark.asyncio
async def test_image_resume_helpers_and_graceful_no_key_error(client: AsyncClient) -> None:
    assert is_image_resume("SampleFinanceResume.jpg")
    assert is_image_resume("nursing.PNG")
    assert not is_image_resume("resume.pdf")
    assert image_mime_type("a.png") == "image/png"
    assert image_mime_type("a.webp") == "image/webp"
    assert image_mime_type("a.jpg") == "image/jpeg"

    # Without an API key configured in test_settings, uploading an image returns a clean 400 error
    resp = await client.post(
        "/api/v1/tools/ats-scan-file",
        files={"file": ("resume.jpg", b"\xff\xd8\xff\xe0fakejpeg", "image/jpeg")},
        data={"job_description": "We are hiring a Senior Financial Analyst experienced in Excel, FP&A, budgeting, and forecasting."},
    )
    assert resp.status_code == 400
    assert "vision" in resp.json()["detail"].lower() or "api key" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_jpmorgan_regression_coursework_dedup_cover_letter_and_stretch_study_list(
    test_settings,
) -> None:
    from smartresume.ai.router import ModelRouter
    from smartresume.ai.tailor import TailorEngine
    from smartresume.db.models import GlobalJob
    from smartresume.services.matching_service import evaluate_match

    raw_cv = (
        "Zen Nguyen\n"
        "(672) 673-2613 | ttn54@sfu.ca | https://github.com/ttn54 | https://linkedin.com/in/zennguyen1305\n"
        "EDUCATION\n"
        "Bachelor of Science, Computing Science May 2025 - Present\n"
        "Simon Fraser University CGPA: 3.79 / 4.33\n"
        "• Relevant Coursework: Discrete Math (A+), Computer Systems (A), Numerical Analysis (A+), Linear\n"
        "Algebra (A-).\n"
        "• Langara College | Associate of Science, Computer Science Jan 2024 - Apr 2025\n"
        "TECHNICAL SKILLS\n"
        "Languages: Python, Java, C++, TypeScript, JavaScript, SQL, HTML/CSS\n"
        "AI & Data: RAG Architecture, Vector Databases (FAISS/ChromaDB), LangChain, OpenAI API, Pandas\n"
        "Backend & Systems: FastAPI, Node.js, Express, RESTful APIs, gRPC, TCP Sockets\n"
        "Infrastructure & DB: AWS (EC2), Docker, PostgreSQL, MongoDB, Git, Linux (WSL)\n"
        "TECHNICAL PROJECTS\n"
        "TitanSwarm (Autonomous AI Co-Pilot) (smartresume.dev) Jan 2026 - Present\n"
        "Personal Project Python, LangChain, FAISS\n"
        "• Built a RAG engine with LangChain and FAISS, deployed via Docker and GitHub Actions CI/CD.\n"
        "Casino Run (2D Arcade Engine) Feb 2026 - Apr 2026\n"
        "Collaborative Project Java, Swing, Maven, JUnit\n"
        "• Synchronized a 6- developer team using Apache Maven and validated logic with JUnit.\n"
    )
    jpmc_jd = (
        "Software Engineer III at JPMorganChase Payments Technology. Minimum 5 years of Software development hands on experience. "
        "Advanced knowledge in Java on Spring Boot, distributed systems, application resiliency, CI/CD, SDLC, relational and NoSQL databases, AWS, and AI-assisted development."
    )

    graph = parse_cv_text_deterministic(raw_cv)
    # 1. Wrapped coursework must NOT truncate at "Linear"
    assert any("Linear Algebra (A-)" in c for c in graph.educations[0].coursework)
    # 2. Hyphen-wrap space fixed ("6- developer" -> "6-developer")
    assert any("6-developer" in b for p in graph.projects for b in p.bullets)

    # 3. Seniority hard-filter flags 5+ yrs SWE III for a student with 0 work roles
    job = GlobalJob(
        url_hash="jpmc-test-1",
        company="JPMorganChase",
        role="Software Engineer III - Java, Database, AWS",
        description=jpmc_jd,
        apply_url="https://jpmc.example.com/1",
        location="Singapore",
        is_active=True,
    )
    ev = evaluate_match(job, None, graph)
    assert not ev.hard_filter_passed
    assert any("seniority gap" in r.lower() for r in ev.failed_reasons)

    # 4. Grounded mode: zero subsumed duplicates, unbacked dead-weight skills (like gRPC/Pandas) pruned, zero double parens
    engine = TailorEngine(ModelRouter(test_settings))
    grounded, _, _ = await engine.tailor_resume(
        graph=graph, role="Software Engineer III - Java, Database, AWS", company="JPMorganChase", job_description=jpmc_jd, tailor_mode="grounded"
    )
    all_skills = [s for sks in grounded.skills_by_category.values() for s in sks]
    assert "FAISS" not in all_skills  # subsumed by Vector Databases (FAISS/ChromaDB)
    assert "ChromaDB" not in all_skills
    assert "GRPC" not in all_skills
    assert "gRPC" not in all_skills  # pruned because unbacked by bullets & not in JPMorgan JD!
    assert "Pandas" not in all_skills  # pruned dead-weight!
    # Verify gRPC canonical casing when JD actually asks for gRPC:
    grpc_res, _, _ = await engine.tailor_resume(
        graph=graph, role="Backend Engineer", company="Stripe", job_description="Python, Java, gRPC, Docker, AWS.", tailor_mode="grounded"
    )
    grpc_skills = [s for sks in grpc_res.skills_by_category.values() for s in sks]
    assert "gRPC" in grpc_skills
    assert "GRPC" not in grpc_skills
    assert grounded.study_checklist == []
    assert "targeting Software Engineer III" not in grounded.tailored_summary
    html = render_resume_html({"full_name": "Zen Nguyen", "email": "ttn54@sfu.ca"}, grounded)
    assert "(Autonomous AI Co-Pilot) (smartresume.dev)" not in html

    # 5. Stretch mode: caps auto-added skills at <= 2 short-hop adjacent skills in their normal categories (no awkward 'Familiar With' section!)
    stretched, _, _ = await engine.tailor_resume(
        graph=graph, role="Software Engineer III - Java, Database, AWS", company="JPMorganChase", job_description=jpmc_jd, tailor_mode="stretch"
    )
    assert len(stretched.study_checklist) >= 1
    included = [it for it in stretched.study_checklist if it.included_on_resume]
    assert 1 <= len(included) <= 2
    assert "Familiar With" not in stretched.skills_by_category
    assert "Spring Boot" in {it.skill for it in stretched.study_checklist}
    assert all(it.study_focus for it in stretched.study_checklist)

    # 6. Cover letter is NEVER a 1-sentence stub (even offline / on fallback)
    cl = await engine.generate_cover_letter(
        graph=graph,
        candidate_name="Zen Nguyen",
        role="Software Engineer III - Java, Database, AWS",
        company="JPMorganChase",
        job_description=jpmc_jd,
        tailored_resume=stretched,
        job_location="Singapore",
    )
    assert len(cl.body.split()) >= 120
    assert "Dear Hiring Manager," in cl.body
    assert "Sincerely," in cl.body


@pytest.mark.asyncio
async def test_wellstar_healthtech_swe_blocks_patient_care_and_express_false_positives(
    test_settings,
) -> None:
    from smartresume.ai.router import ModelRouter
    from smartresume.ai.tailor import TailorEngine, extract_jd_keywords

    wellstar_jd = (
        "At WELLSTAR, we are reshaping Canadian healthcare to address administrative burdens that pull physicians away from patient care. "
        "We are hiring a Junior Software Developer to build features in C#/.NET and SQL Server, plus Python, TypeScript, Angular, AWS or Azure, "
        "and AI-assisted development tools such as Claude Code and GitHub Copilot. Express your interest here."
    )
    assert detect_domain("Junior Software Developer", wellstar_jd) == "swe"
    kws = extract_jd_keywords(wellstar_jd, domain="swe")
    assert "Patient Care" not in kws
    assert "Express" not in kws
    assert "Express.js" not in kws
    assert "C#" in kws
    assert ".NET" in kws
    assert "SQL Server" in kws

    raw_cv = (
        "Zen Nguyen\n"
        "(672) 673-2613 | ttn54@sfu.ca | https://github.com/ttn54\n"
        "EDUCATION\n"
        "Bachelor of Science, Computing Science May 2025 - Present\n"
        "Simon Fraser University CGPA: 3.79 / 4.33\n"
        "• Relevant Coursework: Discrete Math (A+), Computer Systems (A), Numerical Analysis (A+), Linear\n"
        "Algebra (A-).\n"
        "TECHNICAL SKILLS\n"
        "Languages: Python, TypeScript, Java, SQL, HTML/CSS\n"
        "Backend & Systems: FastAPI, Node.js, Express, RESTful APIs\n"
        "Infrastructure & DB: AWS (EC2), Docker, PostgreSQL, Git\n"
        "TECHNICAL PROJECTS\n"
        "SFU Course Tracker (sfucourseplanner.me) Nov 2025 - Jan 2026\n"
        "Personal Project Python, Docker, AWS, FastAPI\n"
        "• Migrated full-stack Python and PostgreSQL platform from Azure to AWS (EC2) using Docker.\n"
        "Casino Run (2D Arcade Engine) Feb 2026 - Apr 2026\n"
        "Collaborative Project Java, Maven, JUnit\n"
        "• Synchronized a 6- developer team with Maven and JUnit automated testing.\n"
    )
    graph = parse_cv_text_deterministic(raw_cv)
    engine = TailorEngine(ModelRouter(test_settings))

    # Grounded mode: zero Angular, zero Patient Care, Express NOT highlighted in summary
    grounded, _, _ = await engine.tailor_resume(
        graph=graph, role="Junior Software Developer", company="WELLSTAR", job_description=wellstar_jd, tailor_mode="grounded"
    )
    g_skills = {s for sks in grounded.skills_by_category.values() for s in sks}
    assert "Patient Care" not in g_skills
    assert "Angular" not in g_skills
    assert "Patient Care" not in grounded.missing_skills
    assert "Express" not in grounded.tailored_summary

    # Stretch mode: NEVER leaks 'Patient Care' AND NEVER stuffs an unrelated 5-framework C#/.NET ecosystem into core skills!
    stretched, _, _ = await engine.tailor_resume(
        graph=graph, role="Junior Software Developer", company="WELLSTAR", job_description=wellstar_jd, tailor_mode="stretch"
    )
    s_skills = {s for sks in stretched.skills_by_category.values() for s in sks}
    assert "Patient Care" not in s_skills
    assert all(it.skill != "Patient Care" for it in stretched.study_checklist)
    # C# and .NET are NOT short-hops from Python/FastAPI, so they stay Study Only (OFF the PDF)!
    assert "C#" not in s_skills
    assert ".NET" not in s_skills
    assert "Angular" not in s_skills
    assert "Familiar With" not in stretched.skills_by_category
    assert len([it for it in stretched.study_checklist if it.included_on_resume]) <= 2
    assert any(it.skill == "C#" and not it.included_on_resume for it in stretched.study_checklist)
    assert any("6-developer" in b.text for p in stretched.projects for b in p.bullets)


@pytest.mark.asyncio
async def test_ciena_devtools_and_ea_gameplay_conceptual_ranking_and_skill_pruning(
    test_settings,
) -> None:
    from smartresume.ai.router import ModelRouter
    from smartresume.ai.tailor import TailorEngine

    raw_cv = (
        "Zen Nguyen\n"
        "(672) 673-2613 | ttn54@sfu.ca | https://github.com/ttn54\n"
        "EDUCATION\n"
        "Bachelor of Science, Computing Science May 2025 - Present\n"
        "Simon Fraser University CGPA: 3.79 / 4.33\n"
        "TECHNICAL SKILLS\n"
        "Languages: Python, Java, C++, TypeScript, JavaScript, SQL, HTML/CSS\n"
        "AI & Data: RAG Architecture, Vector Databases (FAISS/ChromaDB), LangChain, OpenAI API, Pandas\n"
        "Backend & Systems: FastAPI, Node.js, Express, RESTful APIs, gRPC, TCP Sockets\n"
        "Infrastructure & DB: AWS (EC2), Docker, PostgreSQL, MongoDB, Git, Linux (WSL), JobSpy\n"
        "TECHNICAL PROJECTS\n"
        "TitanSwarm (Autonomous AI Co-Pilot) (smartresume.dev) Jan 2026 - Present\n"
        "Personal Project Python, LangChain, FAISS\n"
        "• Architected an autonomous AI Co-Pilot in Python with anti-bot evasion via concurrent JobSpy scrapers.\n"
        "• Built a zero-hallucination RAG engine using LangChain, OpenAI APIs, and FAISS for agent evaluation and validation.\n"
        "• Containerized with Docker Compose and automated CI/CD via GitHub Actions on Linux.\n"
        "Casino Run (2D Arcade Engine) Feb 2026 - Apr 2026\n"
        "Collaborative Project Java, Swing, Maven, JUnit\n"
        "• Architected a 2D arcade game engine in Java with 60-FPS rendering, BFS pathfinding, and hitscan vector math.\n"
        "• Synchronized a 6-developer team using Apache Maven and validated logic with JUnit.\n"
        "SFU Course Tracker (sfucourseplanner.me) Nov 2025 - Jan 2026\n"
        "Personal Project Python, Docker, AWS, FastAPI\n"
        "• Designed a custom tokenizer and Abstract Syntax Tree (AST) parser to evaluate nested prerequisite logic.\n"
        "• Migrated full-stack platform from Azure to AWS (EC2) with Docker and automated Python pipelines.\n"
    )
    graph = parse_cv_text_deterministic(raw_cv)
    engine = TailorEngine(ModelRouter(test_settings))

    # 1. Ciena AI / Engineering Intelligence: AST parser project must rank above 2D Java game; zero dead-weight/noisy skills; anti-bot reframed!
    ciena_jd = (
        "Engineering Intelligence team building agentic SDLC workflows, LLMs, RAG, vector search, Python, REST APIs, "
        "Docker, CI/CD, Linux, developer tooling, AST/code intelligence, and automated testing."
    )
    ciena_res, _, _ = await engine.tailor_resume(
        graph=graph, role="Software Developer – Engineering Intelligence", company="Ciena", job_description=ciena_jd
    )
    names = [p.name for p in ciena_res.projects]
    assert names.index(next(n for n in names if "SFU Course Tracker" in n)) < names.index(next(n for n in names if "Casino Run" in n))
    ciena_skills = {s for sks in ciena_res.skills_by_category.values() for s in sks}
    assert len(ciena_skills) <= 18
    for dead in ("JobSpy", "SDLC", "TCP Sockets", "gRPC", "HTML/CSS", "MongoDB", "Pandas"):
        assert dead not in ciena_skills
    assert "git" not in ciena_res.tailored_summary.lower()
    all_ciena_bullets = " ".join(b.text.lower() for p in ciena_res.projects for b in p.bullets)
    assert "anti-bot evasion" not in all_ciena_bullets

    # 2. EA Gameplay SWE: Casino Run ranks #1 AND non-AI gameplay JD drops AI/RAG skills from Skills bar!
    ea_jd = (
        "Develop 2D/3D game engines, 60-FPS rendering loops, BFS pathfinding, collision detection vector math, "
        "MVC architecture, Java or C++, JUnit testing, and Maven build automation."
    )
    ea_res, _, _ = await engine.tailor_resume(
        graph=graph, role="Junior Gameplay Software Engineer", company="Electronic Arts", job_description=ea_jd
    )
    assert ea_res.projects[0].name.startswith("Casino Run")
    ea_skills = {s for sks in ea_res.skills_by_category.values() for s in sks}
    assert "RAG Architecture" not in ea_skills
    assert "LangChain" not in ea_skills
    assert "Java" in ea_skills and "JUnit" in ea_skills


def test_canada_candidate_flags_us_only_no_sponsorship_posting() -> None:
    from smartresume.db.models import GlobalJob
    from smartresume.services.matching_service import evaluate_match

    raw_cv = (
        "Zen Nguyen\n"
        "ttn54@sfu.ca | (672) 673-2613 | Vancouver, BC\n"
        "EDUCATION\n"
        "Simon Fraser University — Bachelor of Science, Computing Science\n"
        "SKILLS\n"
        "Python, Java, SQL, Docker\n"
    )
    graph = parse_cv_text_deterministic(raw_cv)
    us_only_job = GlobalJob(
        url_hash="us-ins-1",
        company="US Insurance Corp",
        role="Junior Software Engineer",
        description="Remote (US). Must be authorized to work in the United States. We are unable to sponsor visas.",
        apply_url="https://example.com/us-job",
        location="Remote (US)",
        is_active=True,
    )
    ev = evaluate_match(us_only_job, None, graph)
    assert not ev.hard_filter_passed
    assert any("us-only" in r.lower() or "canada" in r.lower() for r in ev.failed_reasons)

    ca_job = GlobalJob(
        url_hash="ca-job-1",
        company="WELLSTAR",
        role="Junior Software Developer",
        description="Fully remote anywhere in Canada. Python, TypeScript, SQL.",
        apply_url="https://example.com/ca-job",
        location="Remote, Canada",
        is_active=True,
    )
    ev_ca = evaluate_match(ca_job, None, graph)
    assert ev_ca.hard_filter_passed


def test_contact_header_order_and_clickable_clean_links() -> None:
    from smartresume.domain.experience import TailoredResumePayload

    contact = {
        "full_name": "Zen Nguyen",
        "location": "Vancouver, BC",
        "phone": "(672) 673-2613",
        "email": "ttn54@sfu.ca",
        "linkedin_url": "https://linkedin.com/in/zennguyen1305",
        "github_url": "https://github.com/ttn54",
    }
    payload = TailoredResumePayload(tailored_summary="Computing Science student.")
    txt = render_resume_txt(contact, payload).decode("utf-8")
    assert (
        "Vancouver, BC | (672) 673-2613 | ttn54@sfu.ca | linkedin.com/in/zennguyen1305 | github.com/ttn54"
        in txt
    )
    html = render_resume_html(contact, payload)
    assert '<a href="https://linkedin.com/in/zennguyen1305"' in html
    assert ">linkedin.com/in/zennguyen1305</a>" in html
    assert '<a href="https://github.com/ttn54"' in html
    assert ">github.com/ttn54</a>" in html
    pdf_bytes = render_resume_pdf(contact, payload, template_name="latex_swe")
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        first_line_blob = pdf.pages[0].extract_text() or ""
        assert "Vancouver, BC" in first_line_blob
        assert "linkedin.com/in/zennguyen1305" in first_line_blob
        assert "https://linkedin.com" not in first_line_blob
        assert "github.com/ttn54" in first_line_blob


def test_github_enricher_and_validator_block_mako_and_future_dates() -> None:
    from datetime import UTC, datetime

    from smartresume.ai.tailor import validate_and_build_diff
    from smartresume.domain.experience import (
        ExperienceGraphData,
        TailoredBullet,
        TailoredProjectOut,
        TailoredResumePayload,
    )
    from smartresume.integrations.enrichers import _filter_github_languages, _format_repo_date

    # 1. Boilerplate/template languages (Mako, Shell, Makefile) and tiny <3% languages are dropped
    filtered = _filter_github_languages(
        {"Python": 120000, "TypeScript": 80000, "Mako": 900, "Shell": 500, "Ruby": 1000},
        primary_lang="Python",
    )
    assert filtered == ["Python", "TypeScript"]
    assert "Mako" not in filtered

    # 2. Active repos (pushed within 45 days or ahead due to UTC edge) render 'Present', never future months
    ref = datetime(2026, 12, 31, 23, 25, tzinfo=UTC)
    assert _format_repo_date("2026-11-28T04:00:00Z", "2027-01-01T05:00:00Z", now=ref) == "Nov 2026 - Present"
    assert _format_repo_date("2025-11-01T00:00:00Z", "2026-01-15T00:00:00Z", now=ref) == "Nov 2025 - Jan 2026"

    # 3. Even if an older saved ExperienceGraph already contains Mako and a future date, validator cleans both
    graph = ExperienceGraphData.model_validate(
        {
            "skills": [
                {"name": "Python", "category": "Languages"},
                {"name": "FastAPI", "category": "Backend & Full-Stack"},
                {"name": "Mako", "category": "Technical Skills"},
            ],
            "projects": [
                {
                    "node_id": "proj_1",
                    "name": "SmartResume",
                    "date": "Nov 2026 - Jan 2099",
                    "tech_stack": ["Python", "Mako", "FastAPI"],
                    "bullets": ["Built FastAPI backend and Python services."],
                }
            ],
        }
    )
    payload = TailoredResumePayload(
        tailored_summary="Backend engineer using Python and FastAPI.",
        skills_by_category={"Languages": ["Python"], "Technical Skills": ["Mako"], "Backend & Full-Stack": ["FastAPI"]},
        projects=[
            TailoredProjectOut(
                source_node_id="proj_1",
                name="SmartResume",
                date="Nov 2026 - Jan 2099",
                tech_stack=["Python", "Mako", "FastAPI"],
                bullets=[
                    TailoredBullet(
                        source_node_id="proj_1",
                        original_text="Built FastAPI backend and Python services.",
                        text="Built FastAPI backend and Python services.",
                    )
                ],
            )
        ],
    )
    cleaned, _ = validate_and_build_diff(graph, payload, job_description="Python FastAPI developer")
    all_skills = [s for sks in cleaned.skills_by_category.values() for s in sks]
    assert "Mako" not in all_skills
    assert "Technical Skills" not in cleaned.skills_by_category
    assert "Mako" not in cleaned.projects[0].tech_stack
    assert cleaned.projects[0].date == "Nov 2026 - Present"


def test_cover_letter_renders_matching_resume_header_in_html_pdf_and_docx() -> None:
    from docx import Document

    from smartresume.documents.renderer import (
        render_cover_letter_docx,
        render_cover_letter_html,
        render_cover_letter_pdf,
    )

    contact = {
        "full_name": "Zen Nguyen",
        "phone": "(672) 673-2613",
        "email": "ttn54@sfu.ca",
        "linkedin_url": "https://linkedin.com/in/zennguyen1305",
        "github_url": "https://github.com/ttn54",
        "portfolio_url": "https://zennguyen.me",
    }
    body = (
        "January 1, 2027\n\n"
        "Hiring Manager\nMetanoya Marketing\nRemote, Canada\n\n"
        "Re: Software Developer Intern - AI & Integrations\n\n"
        "Dear Hiring Manager,\n\n"
        "I am excited to apply for the Software Developer Intern role.\n\n"
        "Sincerely,\n\nZen Nguyen"
    )

    html = render_cover_letter_html(body, role="SWE Intern", company="Metanoya", contact=contact, template_name="latex_swe")
    assert "<h1>Zen Nguyen</h1>" in html
    assert 'href="mailto:ttn54@sfu.ca"' in html
    assert ">linkedin.com/in/zennguyen1305</a>" in html
    assert ">github.com/ttn54</a>" in html
    assert ">zennguyen.me</a>" in html

    pdf_bytes = render_cover_letter_pdf(body, contact=contact, template_name="latex_swe")
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        assert len(pdf.pages) == 1
        text = pdf.pages[0].extract_text() or ""
        assert "Zen Nguyen" in text
        assert "(672) 673-2613" in text
        assert "ttn54@sfu.ca" in text
        assert "linkedin.com/in/zennguyen1305" in text
        assert "zennguyen.me" in text

    docx_bytes = render_cover_letter_docx(body, contact=contact, template_name="latex_swe")
    doc = Document(io.BytesIO(docx_bytes))
    full_docx_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Zen Nguyen" in full_docx_text
    assert "(672) 673-2613 | ttn54@sfu.ca | linkedin.com/in/zennguyen1305 | github.com/ttn54 | zennguyen.me" in full_docx_text
