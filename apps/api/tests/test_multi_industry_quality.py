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
