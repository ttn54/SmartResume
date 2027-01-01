"""CV text extraction (PDF/DOCX/TXT/Images), universal multi-industry parser, and GitHub verifier."""

from __future__ import annotations

import asyncio
import base64
import io
import re
from datetime import UTC, datetime
from typing import Any

import httpx
import pdfplumber
from docx import Document
from pydantic import BaseModel, Field

from smartresume.domain.experience import (
    EducationNode,
    ExperienceGraphData,
    ParsedContactInfo,
    ProjectNode,
    VerifiedSkill,
    WorkExperienceNode,
)

_GITHUB_API = "https://api.github.com"

_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")

# Canonical multi-industry skill/competency dictionary (Tech, Hardware/CE, Finance/IB/FP&A,
# Consulting, Biotech/Research, Healthcare/Nursing, Retail/Ops, Marketing/Sales)
_CANONICAL_TECH: list[tuple[str, str, str]] = [
    # ── Languages ────────────────────────────────────────────────────────────
    ("python", "Python", "Languages"),
    ("typescript", "TypeScript", "Languages"),
    ("javascript", "JavaScript", "Languages"),
    ("java", "Java", "Languages"),
    ("c++", "C++", "Languages"),
    ("c#", "C#", "Languages"),
    ("golang", "Go", "Languages"),
    ("rust", "Rust", "Languages"),
    ("swift", "Swift", "Languages"),
    ("kotlin", "Kotlin", "Languages"),
    ("dart", "Dart", "Languages"),
    ("ocaml", "OCaml", "Languages"),
    ("haskell", "Haskell", "Languages"),
    ("ruby", "Ruby", "Languages"),
    ("php", "PHP", "Languages"),
    ("scala", "Scala", "Languages"),
    ("r programming", "R", "Languages"),
    ("matlab", "MATLAB", "Languages"),
    ("vba", "VBA", "Languages"),
    ("verilog", "Verilog", "Languages"),
    ("vhdl", "VHDL", "Languages"),
    ("shell scripting", "Shell Scripting", "Languages"),
    ("bash", "Bash", "Languages"),
    ("sql", "SQL", "Languages"),
    ("html", "HTML/CSS", "Languages"),
    ("css", "HTML/CSS", "Languages"),
    # ── Backend, Web & Hardware ──────────────────────────────────────────────
    ("fastapi", "FastAPI", "Backend & Full-Stack"),
    ("django", "Django", "Backend & Full-Stack"),
    ("flask", "Flask", "Backend & Full-Stack"),
    ("node.js", "Node.js", "Backend & Full-Stack"),
    ("express.js", "Express.js", "Backend & Full-Stack"),
    ("expressjs", "Express.js", "Backend & Full-Stack"),
    (".net", ".NET", "Backend & Full-Stack"),
    ("asp.net", "ASP.NET", "Backend & Full-Stack"),
    ("entity framework", "Entity Framework", "Backend & Full-Stack"),
    ("react", "React", "Backend & Full-Stack"),
    ("next.js", "Next.js", "Backend & Full-Stack"),
    ("vue", "Vue.js", "Backend & Full-Stack"),
    ("angular", "Angular", "Backend & Full-Stack"),
    ("flutter", "Flutter", "Backend & Full-Stack"),
    ("jquery", "jQuery", "Backend & Full-Stack"),
    ("tailwind", "Tailwind CSS", "Backend & Full-Stack"),
    ("spring boot", "Spring Boot", "Backend & Full-Stack"),
    ("graphql", "GraphQL", "Backend & Full-Stack"),
    ("restful", "RESTful APIs", "Backend & Full-Stack"),
    ("rest api", "RESTful APIs", "Backend & Full-Stack"),
    ("grpc", "gRPC", "Backend & Full-Stack"),
    ("tcp", "TCP Sockets", "Backend & Full-Stack"),
    ("distributed systems", "Distributed Systems", "Backend & Full-Stack"),
    ("microservices", "Microservices", "Backend & Full-Stack"),
    ("application resiliency", "Application Resiliency", "Backend & Full-Stack"),
    ("system design", "System Design", "Backend & Full-Stack"),
    ("sdlc", "SDLC", "Backend & Full-Stack"),
    ("software development life cycle", "SDLC", "Backend & Full-Stack"),
    ("nosql", "NoSQL", "Cloud, Databases & Tools"),
    ("sql server", "SQL Server", "Cloud, Databases & Tools"),
    ("kafka", "Apache Kafka", "Cloud, Databases & Tools"),
    ("ai-assisted", "AI-Assisted Development", "AI & Data"),
    ("ai coding", "AI-Assisted Development", "AI & Data"),
    ("claude code", "Claude Code", "AI & Data"),
    ("github copilot", "GitHub Copilot", "AI & Data"),
    ("arduino", "Arduino", "Hardware & Embedded"),
    ("fpga", "FPGA", "Hardware & Embedded"),
    ("embedded", "Embedded Systems", "Hardware & Embedded"),
    ("rtos", "RTOS", "Hardware & Embedded"),
    ("circuit design", "Circuit Design", "Hardware & Embedded"),
    ("microcontroller", "Microcontrollers", "Hardware & Embedded"),
    ("networking", "Networked Systems", "Hardware & Embedded"),
    # ── Databases, Cloud & Tools ─────────────────────────────────────────────
    ("postgresql", "PostgreSQL", "Cloud, Databases & Tools"),
    ("postgres", "PostgreSQL", "Cloud, Databases & Tools"),
    ("mysql", "MySQL", "Cloud, Databases & Tools"),
    ("mongodb", "MongoDB", "Cloud, Databases & Tools"),
    ("redis", "Redis", "Cloud, Databases & Tools"),
    ("sqlite", "SQLite", "Cloud, Databases & Tools"),
    ("hadoop", "Hadoop", "Cloud, Databases & Tools"),
    ("openstack", "OpenStack", "Cloud, Databases & Tools"),
    ("docker", "Docker", "Cloud, Databases & Tools"),
    ("kubernetes", "Kubernetes", "Cloud, Databases & Tools"),
    ("terraform", "Terraform", "Cloud, Databases & Tools"),
    ("aws", "AWS", "Cloud, Databases & Tools"),
    ("gcp", "GCP", "Cloud, Databases & Tools"),
    ("azure", "Azure", "Cloud, Databases & Tools"),
    ("github actions", "GitHub Actions", "Cloud, Databases & Tools"),
    ("github", "GitHub", "Cloud, Databases & Tools"),
    ("git", "Git", "Cloud, Databases & Tools"),
    ("ci/cd", "CI/CD", "Cloud, Databases & Tools"),
    ("continuous integration", "CI/CD", "Cloud, Databases & Tools"),
    ("continuous delivery", "CI/CD", "Cloud, Databases & Tools"),
    ("linux", "Linux", "Cloud, Databases & Tools"),
    ("nginx", "Nginx", "Cloud, Databases & Tools"),
    ("playwright", "Playwright", "Cloud, Databases & Tools"),
    ("pytest", "pytest", "Cloud, Databases & Tools"),
    ("junit", "JUnit", "Cloud, Databases & Tools"),
    ("maven", "Maven", "Cloud, Databases & Tools"),
    ("jira", "Jira", "Cloud, Databases & Tools"),
    ("agile", "Agile", "Cloud, Databases & Tools"),
    # ── AI & Data ────────────────────────────────────────────────────────────
    ("pytorch", "PyTorch", "AI & Data"),
    ("tensorflow", "TensorFlow", "AI & Data"),
    ("scikit-learn", "scikit-learn", "AI & Data"),
    ("sklearn", "scikit-learn", "AI & Data"),
    ("xgboost", "XGBoost", "AI & Data"),
    ("lightgbm", "LightGBM", "AI & Data"),
    ("scipy", "SciPy", "AI & Data"),
    ("matplotlib", "Matplotlib", "AI & Data"),
    ("seaborn", "Seaborn", "AI & Data"),
    ("streamlit", "Streamlit", "Backend & Full-Stack"),
    ("sqlalchemy", "SQLAlchemy", "Backend & Full-Stack"),
    ("pandas", "Pandas", "AI & Data"),
    ("numpy", "NumPy", "AI & Data"),
    ("langchain", "LangChain", "AI & Data"),
    ("rag", "RAG Architecture", "AI & Data"),
    ("faiss", "FAISS", "AI & Data"),
    ("chromadb", "ChromaDB", "AI & Data"),
    ("pgvector", "pgvector", "AI & Data"),
    ("openai", "OpenAI API", "AI & Data"),
    ("anthropic", "Anthropic API", "AI & Data"),
    ("tableau", "Tableau", "AI & Data"),
    ("power bi", "Power BI", "AI & Data"),
    ("jmp", "JMP", "AI & Data"),
    ("spss", "SPSS", "AI & Data"),
    ("machine learning", "Machine Learning", "AI & Data"),
    ("stochastic gradient descent", "Machine Learning", "AI & Data"),
    ("data analysis", "Data Analysis", "AI & Data"),
    # ── Finance, IB & FP&A ───────────────────────────────────────────────────
    ("dcf", "DCF Valuation", "Finance & Valuation"),
    ("lbo", "LBO Modeling", "Finance & Valuation"),
    ("accretion/dilution", "Accretion/Dilution Modeling", "Finance & Valuation"),
    ("valuation", "Financial Valuation", "Finance & Valuation"),
    ("financial modeling", "Financial Modeling", "Finance & Valuation"),
    ("financial models", "Financial Modeling", "Finance & Valuation"),
    ("financial analysis", "Financial Analysis", "Finance & Valuation"),
    ("fp&a", "FP&A", "Finance & Valuation"),
    ("budgeting", "Budgeting & Forecasting", "Finance & Valuation"),
    ("forecasting", "Budgeting & Forecasting", "Finance & Valuation"),
    ("variance", "Variance Analysis", "Finance & Valuation"),
    ("p&l", "P&L Management", "Finance & Valuation"),
    ("management reporting", "Management Reporting", "Finance & Valuation"),
    ("accounting", "Accounting", "Finance & Valuation"),
    ("investment banking", "Investment Banking", "Finance & Valuation"),
    ("equity", "Equity & Capital Markets", "Finance & Valuation"),
    ("commodity trading", "Commodity Trading", "Finance & Valuation"),
    ("bloomberg", "Bloomberg Terminal", "Systems & Tools"),
    ("capital iq", "Capital IQ", "Systems & Tools"),
    ("pigment", "Pigment", "Systems & Tools"),
    ("solver", "Excel Solver", "Systems & Tools"),
    ("crystal ball", "Crystal Ball", "Systems & Tools"),
    ("excel", "Microsoft Excel", "Systems & Tools"),
    ("microsoft office", "Microsoft Office Suite", "Systems & Tools"),
    ("powerpoint", "Microsoft PowerPoint", "Systems & Tools"),
    ("ms access", "Microsoft Access", "Systems & Tools"),
    # ── Consulting, Strategy & Marketing ─────────────────────────────────────
    ("consulting", "Management Consulting", "Strategy & Analysis"),
    ("market research", "Market Research", "Strategy & Analysis"),
    ("competitive analysis", "Competitive Analysis", "Strategy & Analysis"),
    ("market sizing", "Market Sizing & Strategy", "Strategy & Analysis"),
    ("business plan", "Business Planning & Strategy", "Strategy & Analysis"),
    ("business strategy", "Business Strategy", "Strategy & Analysis"),
    ("go-to-market", "Go-to-Market Strategy", "Strategy & Analysis"),
    ("product roadmap", "Product Roadmapping", "Strategy & Analysis"),
    ("stakeholder", "Stakeholder Management", "Strategy & Analysis"),
    ("due diligence", "Due Diligence", "Strategy & Analysis"),
    ("content marketing", "Content Marketing", "Marketing & Growth"),
    ("digital marketing", "Digital Marketing", "Marketing & Growth"),
    ("social media", "Social Media Marketing", "Marketing & Growth"),
    ("email newsletter", "Email & Lifecycle Marketing", "Marketing & Growth"),
    ("seo", "SEO", "Marketing & Growth"),
    ("adobe creative cloud", "Adobe Creative Cloud", "Systems & Tools"),
    ("graphic design", "Graphic Design", "Marketing & Growth"),
    ("salesforce", "Salesforce", "Systems & Tools"),
    ("crm", "CRM Management", "Marketing & Growth"),
    # ── Biotech & Academic Research ──────────────────────────────────────────
    ("pcr", "PCR", "Laboratory & Research"),
    ("primer design", "Primer Design", "Laboratory & Research"),
    ("restriction enzyme", "Restriction Enzyme Digestion", "Laboratory & Research"),
    ("gel electrophoresis", "Gel Electrophoresis", "Laboratory & Research"),
    ("elisa", "ELISA", "Laboratory & Research"),
    ("elispot", "ELISPOT", "Laboratory & Research"),
    ("flow cytometry", "Flow Cytometry", "Laboratory & Research"),
    ("tissue harvest", "Tissue Harvest & Histology", "Laboratory & Research"),
    ("immunizations", "Immunology Lab Assays", "Laboratory & Research"),
    ("clinical research", "Clinical Research", "Laboratory & Research"),
    ("health surveillance", "Public Health Surveillance", "Laboratory & Research"),
    ("survey data", "Survey & Clinical Data Management", "Laboratory & Research"),
    # ── Healthcare & Nursing ─────────────────────────────────────────────────
    ("nicu", "NICU & Neonatal Care", "Clinical & Patient Care"),
    ("pediatrics", "Pediatric Care", "Clinical & Patient Care"),
    ("pediatric", "Pediatric Care", "Clinical & Patient Care"),
    ("breastfeeding", "Lactation & Breastfeeding Support", "Clinical & Patient Care"),
    ("lactation", "Lactation & Breastfeeding Support", "Clinical & Patient Care"),
    ("patient care", "Patient Care", "Clinical & Patient Care"),
    ("clinical documentation", "Clinical Documentation", "Clinical & Patient Care"),
    ("ehr", "EHR / Charting", "Healthcare Systems"),
    ("epic", "Epic EHR", "Healthcare Systems"),
    ("triage", "Patient Triage & Assessment", "Clinical & Patient Care"),
    ("medication administration", "Medication Administration", "Clinical & Patient Care"),
    ("vital signs", "Vital Signs & Monitoring", "Clinical & Patient Care"),
    ("clinical assessment", "Clinical Assessment", "Clinical & Patient Care"),
    ("care plan", "Patient Care Planning", "Clinical & Patient Care"),
    ("family education", "Patient & Family Education", "Clinical & Patient Care"),
    ("hipaa", "HIPAA Compliance", "Clinical & Patient Care"),
    ("cpr", "CPR / BLS Certified", "Clinical & Patient Care"),
    ("care coordination", "Care Coordination", "Clinical & Patient Care"),
    ("interdisciplinary", "Interdisciplinary Care Coordination", "Clinical & Patient Care"),
    ("child development", "Child Development & Family Care", "Clinical & Patient Care"),
    ("infant", "Infant & Neonatal Care", "Clinical & Patient Care"),
    ("bedside", "Bedside Patient Support", "Clinical & Patient Care"),
    ("home visit", "Home Visit Assessments", "Clinical & Patient Care"),
    ("nursing", "Clinical Nursing Practice", "Clinical & Patient Care"),
    # ── Retail, Operations & Hospitality ─────────────────────────────────────
    ("inventory management", "Inventory Management", "Operations & Inventory"),
    ("inventory accuracy", "Inventory Accuracy", "Operations & Inventory"),
    ("inventory", "Inventory Management", "Operations & Inventory"),
    ("replenishment", "Replenishment & Stocking", "Operations & Inventory"),
    ("fulfillment", "Order Fulfillment", "Operations & Inventory"),
    ("merchandising", "Merchandising & Presentation", "Operations & Inventory"),
    ("merchandise", "Merchandising & Presentation", "Operations & Inventory"),
    ("floor set", "Floor Set Execution", "Operations & Inventory"),
    ("loss prevention", "Loss Prevention", "Operations & Inventory"),
    ("workplace safety", "Workplace Safety & Hygiene", "Operations & Inventory"),
    ("sanitation", "Sanitation & Hygiene", "Operations & Inventory"),
    ("food safety", "Food Safety & Sanitation", "Operations & Inventory"),
    ("hygienic", "Food Safety & Hygiene", "Operations & Inventory"),
    ("wastage", "Waste & Inventory Control", "Operations & Inventory"),
    ("spoilage", "Waste & Inventory Control", "Operations & Inventory"),
    ("customer service", "Customer Service", "Customer Experience & Sales"),
    ("customer experience", "Customer Experience", "Customer Experience & Sales"),
    ("point-of-sale", "POS Systems", "Systems & Tools"),
    ("pos", "POS Systems", "Systems & Tools"),
    ("cash register", "Cash Handling & POS", "Customer Experience & Sales"),
    ("cash out", "Cash Handling & Reconciliation", "Customer Experience & Sales"),
    ("handling money", "Cash Handling & Reconciliation", "Customer Experience & Sales"),
    ("cashier", "Cashier & Checkout Operations", "Customer Experience & Sales"),
    ("barista", "Barista & Beverage Preparation", "Customer Experience & Sales"),
    ("sales", "Sales & Upselling", "Customer Experience & Sales"),
    ("onboarding", "Onboarding & Training", "Leadership & Teamwork"),
    ("training", "Staff Training", "Leadership & Teamwork"),
    ("mentoring", "Mentoring & Coaching", "Leadership & Teamwork"),
    ("tutoring", "Teaching & Tutoring", "Leadership & Teamwork"),
    ("teamwork", "Teamwork & Collaboration", "Leadership & Teamwork"),
    ("mathematics", "Quantitative Analysis", "Analytical & Quantitative"),
    ("math skills", "Quantitative Analysis", "Analytical & Quantitative"),
]


def is_image_resume(filename: str) -> bool:
    return (filename or "").lower().endswith(_IMAGE_EXTENSIONS)


def image_mime_type(filename: str) -> str:
    low = (filename or "").lower()
    if low.endswith(".png"):
        return "image/png"
    if low.endswith(".webp"):
        return "image/webp"
    return "image/jpeg"


def _clean_extracted_text(raw: str) -> str:
    """Normalize PDF font-encoding glitches ((cid:3), Wingdings bullets, smart dashes)."""
    text = raw.replace("(cid:3)", " ").replace("(cid:882)", "-").replace("(cid:173)", "-")
    text = re.sub(r"\(cid:\d+\)", " ", text)
    # Normalize all Unicode / Symbol / Wingdings bullet glyphs to standard "• "
    text = re.sub(r"[\uf0b7\uf0a7\uf076\uf0d8\u2022\u2023\u25aa\u25cf\u25cb\u25e6\u25a0\u27a2]\s*", "• ", text)
    # Fix PDF hyphen-wrap spacing glitches like "6- developer team" -> "6-developer team"
    text = re.sub(r"(?<=\w)-\s+(?=[a-z])", "-", text)
    # Normalize multiple spaces
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _extract_pdf_page_column_aware(page: pdfplumber.page.Page) -> str:
    """Extract text from a PDF page while preserving reading order on 2-column Canva/modern resumes."""
    bx0, btop, bx1, bbot = page.bbox
    w, h = bx1 - bx0, bbot - btop
    if w <= 0 or h <= 0:
        return _clean_extracted_text(page.extract_text() or "")

    words = page.extract_words() or []
    hdr_y = btop + h * 0.14
    body_words = [wd for wd in words if wd["top"] > hdr_y]
    best_split: float | None = None
    best_cross = 999
    for pct in range(28, 49, 2):
        x = bx0 + w * (pct / 100.0)
        crossing = sum(1 for wd in body_words if wd["x0"] < x - 4 and wd["x1"] > x + 4)
        left_cnt = sum(1 for wd in body_words if wd["x1"] <= x + 4)
        right_cnt = sum(1 for wd in body_words if wd["x0"] >= x - 4)
        if crossing <= 2 and left_cnt >= 15 and right_cnt >= 25 and crossing < best_cross:
            best_cross = crossing
            best_split = x

    if best_split is not None:
        try:
            top_hdr = page.crop((bx0, btop, bx1, hdr_y)).extract_text() or ""
            left_txt = page.crop((bx0, hdr_y, best_split, bbot)).extract_text() or ""
            right_txt = page.crop((best_split, hdr_y, bx1, bbot)).extract_text() or ""
            merged = "\n\n".join(p.strip() for p in (top_hdr, left_txt, right_txt) if p.strip())
            if merged:
                return _clean_extracted_text(merged)
        except Exception:
            pass
    return _clean_extracted_text(page.extract_text() or "")


def extract_known_skills(text: str) -> list[tuple[str, str]]:
    """Return unique (canonical_name, category) tuples verified in *text* (supports C#, C++, .NET, CI/CD)."""
    lower = text.lower()
    seen: set[str] = set()
    found: list[tuple[str, str]] = []
    for needle, display, cat in _CANONICAL_TECH:
        pattern = rf"(?<![a-z0-9_]){re.escape(needle)}(?![a-z0-9_])" if " " not in needle else re.escape(needle)
        if re.search(pattern, lower) and display.lower() not in seen:
            seen.add(display.lower())
            found.append((display, cat))
    return found


def extract_text_from_cv_bytes(filename: str, data: bytes) -> str:
    """Extract plain text from uploaded PDF, DOCX, or TXT/MD resume bytes."""
    lower = (filename or "").lower()
    if lower.endswith(".pdf"):
        parts: list[str] = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                txt = _extract_pdf_page_column_aware(page)
                if txt:
                    parts.append(txt)
        return "\n\n".join(parts)

    if lower.endswith(".docx"):
        doc = Document(io.BytesIO(data))
        return _clean_extracted_text("\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip()))

    if is_image_resume(lower):
        return ""

    return _clean_extracted_text(data.decode("utf-8", errors="replace"))


_MONTH_OR_SEASON = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?|"
    r"Spring|Summer|Fall|Autumn|Winter)\.?"
)
_YEAR_TOK = r"20(?:\d\d|[xX]{2})"

_DATE_RANGE_RE = re.compile(
    rf"((?:{_MONTH_OR_SEASON}\s+)?{_YEAR_TOK}(?:\s*[–\-]\s*(?:Present|Current|(?:{_MONTH_OR_SEASON}\s+)?{_YEAR_TOK}))?|"
    rf"(?:{_MONTH_OR_SEASON}\s+20\s*[–\-]\s*(?:Present|Current|(?:{_MONTH_OR_SEASON}\s+)?20(?:\d\d|[xX]{2})?\b)))",
    re.I,
)

_MULTI_WORD_CITIES = (
    "New York", "San Francisco", "Los Angeles", "San Jose", "San Diego", "Las Vegas",
    "Salt Lake City", "King of Prussia", "North Vancouver", "West Vancouver", "New Westminster",
    "Hong Kong", "Ann Arbor", "Palo Alto", "Mountain View", "Santa Clara", "New Haven",
    "New Orleans", "St. Louis", "Baton Rouge", "West Chester", "Fort Worth", "El Paso",
    "Grand Rapids", "Chapel Hill", "State College", "College Park", "Jersey City", "White Plains",
)

_LOCATION_RE = re.compile(
    r"(?:\b(?:"
    + "|".join(re.escape(c) for c in _MULTI_WORD_CITIES)
    + r")|\b[A-Z][a-z]{2,}(?:-[A-Z][a-z]+)?),\s*(?:[A-Z]{2}\b|U\.A\.E\.|England\b|Korea\b|Canada\b|Saskatchewan\b|Ontario\b|British Columbia\b)"
)

_NOT_CITY_WORDS = {
    "Assistant", "Technology", "Pennsylvania", "University", "College", "School", "Hospital",
    "Department", "Management", "Institute", "Program", "Center", "Engineering", "Science",
    "Research", "Clinical", "Laboratory", "Associate", "Intern", "Analyst", "Consultant",
    "Director", "Manager", "Coordinator", "Supervisor", "President", "Captain", "Boy",
}


def _extract_location(text: str) -> str:
    """Extract a genuine City, ST/Country location without grabbing preceding role/school words."""
    for m in _LOCATION_RE.finditer(text):
        cand = m.group(0).strip()
        city_part = cand.split(",", 1)[0].strip()
        if city_part in _NOT_CITY_WORDS:
            continue
        return cand
    return ""


def _normalize_date_token(tok: str) -> str:
    clean = re.sub(r"\s+", " ", tok.strip())
    # Fix placeholder dates with blank digits like 'September 20' -> 'September 20XX'
    clean = re.sub(r"\b20$", "20XX", clean)
    return clean

_BULLET_PREFIX_RE = re.compile(r"^[•\-\*▪◦●○]\s*")

_ROLE_TITLE_WORDS = {
    "engineer", "developer", "student", "manager", "analyst", "specialist",
    "associate", "designer", "architect", "consultant", "director", "intern",
    "resume", "curriculum", "vitae", "senior", "junior", "lead", "staff",
}


def _normalize_spaced_name(raw: str) -> str:
    tokens = raw.strip().split()
    if len(tokens) >= 4 and all(len(t) == 1 and t.isalpha() for t in tokens):
        words = ["".join(part.split()).title() for part in re.split(r"\s{2,}", raw.strip()) if part.strip()]
        return " ".join(words)
    return raw.strip()


def _looks_like_person_name(line: str) -> bool:
    clean = line.strip()
    if not clean or len(clean) > 60:
        return False
    if any(ch in clean for ch in ("@", "&", "/", ":", ";", "|", ".", ",", "!", "?")):
        return False
    if re.search(r"\d", clean):
        return False
    words = clean.split()
    if not (2 <= len(words) <= 4):
        return False
    if any(w.lower() in _ROLE_TITLE_WORDS for w in words):
        return False
    return all(w[0].isupper() for w in words if w)


def _classify_section_heading(line: str) -> str | None:
    """Identify resume section headers across all industries (Consulting, Finance, Nursing, Research, Tech, Retail)."""
    stripped = line.strip()
    if not stripped or len(stripped) > 52 or _BULLET_PREFIX_RE.match(stripped):
        return None
    # Section headings are usually ALL CAPS or Title Case without ending punctuation or dates
    if stripped.endswith(".") or _DATE_RANGE_RE.search(stripped):
        return None
    letters = [c for c in stripped if c.isalpha()]
    if not letters:
        return None
    upper_ratio = sum(1 for c in letters if c.isupper()) / len(letters)
    word_count = len(stripped.split())
    up = re.sub(r"[^A-Z &/]", "", stripped.upper()).strip()

    # For Title-Case lines (not ALL CAPS), require an exact/canonical section header phrase
    # so role titles like "Community Food Bank Volunteer" are NEVER mistaken for section headers!
    if upper_ratio < 0.8:
        exact_title_case_headers = {
            "CONTACT": "header",
            "CONTACT INFORMATION": "header",
            "PROFILE": "profile",
            "SUMMARY": "profile",
            "PROFESSIONAL SUMMARY": "profile",
            "OBJECTIVE": "profile",
            "ABOUT ME": "profile",
            "EDUCATION": "education",
            "ACADEMIC BACKGROUND": "education",
            "RELEVANT COURSEWORK": "coursework",
            "COURSEWORK": "coursework",
            "SKILLS": "skills",
            "TECHNICAL SKILLS": "skills",
            "SKILLS & COMPETENCIES": "skills",
            "SKILLS AND INTERESTS": "skills",
            "CORE COMPETENCIES": "skills",
            "ADDITIONAL": "skills",
            "ADDITIONAL INFORMATION": "skills",
            "EXPERIENCE": "experience",
            "WORK EXPERIENCE": "experience",
            "PROFESSIONAL EXPERIENCE": "experience",
            "RELEVANT EXPERIENCE": "experience",
            "RESEARCH EXPERIENCE": "experience",
            "CLINICAL EXPERIENCE": "experience",
            "HEALTHCARE EXPERIENCE": "experience",
            "ADDITIONAL EXPERIENCE": "experience",
            "OTHER EXPERIENCE": "experience",
            "EMPLOYMENT": "experience",
            "EMPLOYMENT HISTORY": "experience",
            "PROJECTS": "projects",
            "TECHNICAL PROJECTS": "projects",
            "VOLUNTEER": "projects",
            "VOLUNTEER EXPERIENCE": "projects",
            "VOLUNTEER & COMMUNITY": "projects",
            "LEADERSHIP": "projects",
            "LEADERSHIP EXPERIENCE": "projects",
            "LEADERSHIP & ACTIVITIES": "projects",
            "EXTRACURRICULAR ACTIVITIES": "projects",
            "EXTRACURRICULAR EXPERIENCE": "projects",
            "COMMUNITY INVOLVEMENT": "projects",
            "HONORS AND AWARDS": "projects",
            "HONORS & AWARDS": "projects",
            "ACTIVITIES": "projects",
            "REFERENCES": "other",
            "INTERESTS": "other",
            "LANGUAGES": "other",
        }
        return exact_title_case_headers.get(up)

    if word_count > 6:
        return None
    if up in {"CONTACT", "CONTACT INFORMATION"}:
        return "header"
    if up in {"PROFILE", "SUMMARY", "OBJECTIVE", "ABOUT ME", "PROFESSIONAL SUMMARY"}:
        return "profile"
    if "COURSEWORK" in up:
        return "coursework"
    if up in {"EDUCATION", "ACADEMIC BACKGROUND", "EDUCATION & TRAINING"} or up.startswith("EDUCATION"):
        return "education"
    if any(k in up for k in ("SKILL", "COMPETENC", "QUALIFICATION", "TECHNOLOG")) or up in {"ADDITIONAL", "ADDITIONAL INFORMATION"}:
        return "skills"
    if any(k in up for k in ("PROJECT", "VOLUNTEER", "EXTRACURRICULAR", "COMMUNITY", "ACTIVIT", "LEADERSHIP", "HONORS", "AWARDS")):
        return "projects"
    if "EXPERIENCE" in up or up in {"EMPLOYMENT", "EMPLOYMENT HISTORY", "INTERNSHIPS", "CLINICAL ROTATIONS"}:
        return "experience"
    if up in {"REFERENCES", "INTERESTS", "HOBBIES", "LANGUAGES", "PERSONAL"}:
        return "other"
    return None


def _parse_plain_sentences(lines: list[str]) -> list[str]:
    """Extract clean bullets from either explicit bulleted lines or bullet-less Canva sentence lines."""
    has_explicit_bullets = any(_BULLET_PREFIX_RE.match(ln) for ln in lines)
    bullets: list[str] = []
    if has_explicit_bullets:
        for ln in lines:
            if _BULLET_PREFIX_RE.match(ln):
                clean = _BULLET_PREFIX_RE.sub("", ln).strip()
                if clean:
                    bullets.append(clean)
            elif bullets and not ln.endswith(":"):
                bullets[-1] = f"{bullets[-1]} {ln}".strip()
        return [b for b in bullets if len(b) >= 14]

    buf = ""
    for ln in lines:
        clean = ln.strip()
        if not clean:
            continue
        if not buf:
            buf = clean
        elif buf.endswith(".") or (clean[0].isupper() and len(buf) >= 45):
            bullets.append(buf.strip())
            buf = clean
        else:
            buf = f"{buf} {clean}".strip()
    if buf:
        bullets.append(buf.strip())
    return [b for b in bullets if len(b) >= 18]


def _split_outside_parens(text: str) -> list[str]:
    """Split a comma/semicolon-delimited skill list without splitting inside parentheses."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch in ",;|" and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf))
    return parts


def _extract_explicit_skills_from_lines(skill_lines: list[str]) -> list[VerifiedSkill]:
    """Parse explicit 'Category: item1, item2, ...' lines directly from a resume's SKILLS / ADDITIONAL section."""
    out: list[VerifiedSkill] = []
    seen: set[str] = set()
    # Join wrapped lines cleanly
    joined: list[str] = []
    for ln in skill_lines:
        clean = _BULLET_PREFIX_RE.sub("", ln).strip()
        if not clean:
            continue
        if ":" in clean and len(clean.split(":", 1)[0]) <= 36:
            joined.append(clean)
        elif joined and not clean.lower().startswith("interests"):
            joined[-1] = f"{joined[-1]} {clean}".strip()

    for line in joined:
        cat_raw, items_raw = line.split(":", 1)
        cat = cat_raw.strip()
        if cat.lower() in {"interests", "hobbies", "honors", "awards"}:
            continue
        # Strip qualifiers like "Fluent in", "Proficient in", "Familiar with", "Working knowledge of"
        cleaned_items = re.sub(
            r"\b(?:fluent|proficient|familiar|experienced|skilled)\s+(?:in|with)\b",
            "",
            items_raw,
            flags=re.I,
        )
        raw_tokens = _split_outside_parens(cleaned_items)
        expanded: list[str] = []
        for tok in raw_tokens:
            # Split simple 'X and Y' pairs outside parentheses (e.g. 'OCaml and Arduino')
            if "(" not in tok and " and " in tok and len(tok.split()) <= 5:
                expanded.extend(tok.split(" and "))
            else:
                expanded.append(tok)
        for token in expanded:
            item = token.strip(" .")
            if not item or len(item) < 2 or len(item) > 65:
                continue
            # Skip non-skill conversational filler phrases
            low_item = item.lower()
            if any(phrase in low_item for phrase in ("talent for", "internet proficiency", "strong work ethic", "team player")):
                continue
            if len(item.split()) > 7 and "(" not in item:
                continue
            # Capitalize cleanly if item starts lowercase (e.g. 'business proficiency in French')
            if item[0].islower():
                item = item[0].upper() + item[1:]
            key = low_item
            if key not in seen:
                seen.add(key)
                out.append(VerifiedSkill(name=item, category=cat or "Core Competencies", source="resume"))
    return out


def _split_role_header(header_lines: list[str]) -> tuple[str, str, str, str, str]:
    """Parse 1-3 header lines into (title, company, location, start_date, end_date)."""
    joined = " | ".join(header_lines)
    dm = _DATE_RANGE_RE.search(joined)
    start_d, end_d = "", ""
    if dm:
        raw_d = dm.group(1).strip()
        parts_d = re.split(r"\s*[–\-]\s*", raw_d, maxsplit=1)
        start_d = _normalize_date_token(parts_d[0])
        end_d = _normalize_date_token(parts_d[1]) if len(parts_d) > 1 else ""

    cleaned_lines = [
        re.sub(r"\(\s*\)", "", _DATE_RANGE_RE.sub("", ln)).strip(" ,|–-")
        for ln in header_lines
    ]
    cleaned_lines = [ln for ln in cleaned_lines if ln]

    location = _extract_location(joined)
    if location:
        stripped_loc = [ln.replace(location, "").strip(" ,|–-") for ln in cleaned_lines]
        cleaned_lines = [ln for ln in stripped_loc if ln]

    if not cleaned_lines:
        return ("Experience", "", location, start_d, end_d)

    if len(cleaned_lines) == 1:
        line0 = cleaned_lines[0]
        if "," in line0:
            parts = [p.strip() for p in line0.split(",") if p.strip()]
            org_hints = (
                "university", "hospital", "bank", "inc", "corp", "center", "institute",
                "commission", "department", "restaurant", "loft", "network", "club", "college",
                "school", "clinic", "solutions", "group", "missions", "company",
            )
            if len(parts) == 2 or any(any(h in p.lower() for h in org_hints) for p in parts):
                return (parts[1][:100], parts[0][:100], location, start_d, end_d)
            return (line0[:100], "", location, start_d, end_d)
        if " - " in line0 or " \u2014 " in line0 or " – " in line0:
            sp = re.split(r"\s*(?:\u2014|–|-)\s*", line0, maxsplit=1)
            return (sp[0][:100], sp[1][:100], location, start_d, end_d)
        return (line0[:100], "", location, start_d, end_d)

    line0 = cleaned_lines[0]
    line1 = cleaned_lines[1]

    # Special case: project subtitle line like "Personal Project Python, LangChain, FAISS"
    if re.match(r"^(?:Personal|Collaborative|Team|Academic|Course|Side|Open[- ]Source)\s+Project\b", line1, re.I):
        return (line0[:110], "", location, start_d, end_d)

    # Heuristic: if line0 looks like an organization (ALL CAPS, or has Bank/University/Hospital/Inc/Center/Commission),
    # then line0=company and line1=title; otherwise line0=title and line1=company.
    org_signals = (
        "university", "hospital", "bank", "inc", "corp", "center", "institute", "commission",
        "department", "restaurant", "loft", "network", "club", "college", "school", "clinic",
        "solutions", "group", "missions", "project", "children",
    )
    title_signals = (
        "assistant", "intern", "analyst", "consultant", "engineer", "developer", "associate",
        "coordinator", "manager", "director", "president", "captain", "member", "volunteer",
        "nurse", "student", "researcher", "specialist", "lead", "winner", "boy", "representative",
    )
    line0_is_org = line0.isupper() or any(w in line0.lower() for w in org_signals)
    line1_is_org = any(w in line1.lower() for w in org_signals)
    line0_is_title = any(w in line0.lower() for w in title_signals)
    line1_is_title = any(w in line1.lower() for w in title_signals)

    if line0_is_org and not line1_is_org:
        return (line1[:100], line0[:100], location, start_d, end_d)
    if line1_is_org and not line0_is_org:
        return (line0[:100], line1[:100], location, start_d, end_d)
    if line1_is_title and not line0_is_title:
        return (line1[:100], line0[:100], location, start_d, end_d)
    if line0_is_title and not line1_is_title:
        return (line0[:100], line1[:100], location, start_d, end_d)
    return (line1[:100], line0[:100], location, start_d, end_d)


def _parse_role_blocks(lines: list[str], fallback_title: str = "Experience") -> list[tuple[str, str, str, str, str, list[str]]]:
    """Split a section's lines into distinct (title, company, location, start, end, bullets) entries."""
    if not lines:
        return []

    has_bullets = any(_BULLET_PREFIX_RE.match(ln) for ln in lines)
    blocks: list[tuple[list[str], list[str]]] = []

    if has_bullets:
        cur_headers: list[str] = []
        cur_bullets: list[str] = []
        for ln in lines:
            is_b = bool(_BULLET_PREFIX_RE.match(ln))
            # Sub-headers like "Selected Transactions:" stay inside current role
            if ln.endswith(":") and len(ln) <= 36 and cur_bullets:
                continue
            if is_b:
                cur_bullets.append(ln)
            else:
                if cur_bullets:
                    # A continuation line starting with lowercase is NEVER a new role header!
                    if ln[0].islower():
                        cur_bullets[-1] = f"{cur_bullets[-1]} {ln}".strip()
                        continue
                    looks_like_new_role = bool(_DATE_RANGE_RE.search(ln)) or (
                        len(ln) <= 78
                        and ln[0].isupper()
                        and not ln.endswith(".")
                        and ("," in ln or " - " in ln or " – " in ln or ln.isupper() or len(ln.split()) <= 6)
                    )
                    if looks_like_new_role:
                        blocks.append((cur_headers, cur_bullets))
                        cur_headers = [ln]
                        cur_bullets = []
                    else:
                        cur_bullets[-1] = f"{cur_bullets[-1]} {ln}".strip()
                else:
                    cur_headers.append(ln)
        if cur_headers or cur_bullets:
            blocks.append((cur_headers, cur_bullets))
    else:
        # Bullet-less Canva / sentence-based experience blocks split by date lines
        cur_headers = []
        cur_body: list[str] = []

        def _is_short_hdr(s: str) -> bool:
            return len(s) <= 52 and not s.endswith(".") and len(s.split()) <= 6

        for idx, ln in enumerate(lines):
            dm = _DATE_RANGE_RE.search(ln)
            if dm:
                # Pop up to 2 short header lines (e.g., Role + Company) sitting immediately above the date line
                popped_hdrs: list[str] = []
                while cur_body and len(popped_hdrs) < 2 and _is_short_hdr(cur_body[-1]):
                    popped_hdrs.insert(0, cur_body.pop())
                if popped_hdrs:
                    if cur_headers or cur_body:
                        blocks.append((cur_headers, cur_body))
                    cur_headers = [*popped_hdrs, ln]
                    cur_body = []
                elif not cur_body and cur_headers:
                    cur_headers.append(ln)
                else:
                    if cur_headers or cur_body:
                        blocks.append((cur_headers, cur_body))
                    cur_headers = [ln]
                    cur_body = []
            elif not cur_headers and idx == 0:
                cur_headers = [ln]
            elif not cur_body and len(cur_headers) == 1 and _is_short_hdr(ln):
                cur_headers.append(ln)
            else:
                cur_body.append(ln)
        if cur_headers or cur_body:
            blocks.append((cur_headers, cur_body))

    parsed: list[tuple[str, str, str, str, str, list[str]]] = []
    for hdrs, body in blocks:
        bullets = _parse_plain_sentences(body)
        if not bullets and not hdrs:
            continue
        title, company, loc, sd, ed = _split_role_header(hdrs)
        if not title:
            title = fallback_title
        parsed.append((title, company, loc, sd, ed, bullets))
    return parsed


def _parse_educations(edu_lines: list[str], coursework_lines: list[str]) -> list[EducationNode]:
    if not edu_lines:
        return []
    school_kw = ("university", "college", "collegiate", "high school", "academy", "institute", "school")
    non_school_starts = (
        "cumulative gpa", "gpa", "cgpa", "minor:", "minor ", "honors:", "honors ",
        "dean's list", "relevant coursework", "coursework:", "activities:", "school of engineering",
        "college of arts", "wharton school", "bachelor", "master", "b.sc", "b.s.", "m.s.", "candidate for",
        "high school diploma", "diploma", "associate of", "academic average",
    )
    groups: list[list[str]] = []
    for ln in edu_lines:
        clean = _BULLET_PREFIX_RE.sub("", ln).strip()
        low = clean.lower()
        is_bullet = bool(_BULLET_PREFIX_RE.match(ln))
        starts_as_detail = any(low.startswith(p) for p in non_school_starts)
        has_school = any(k in low for k in school_kw) and not starts_as_detail
        is_inline_school_bullet = is_bullet and has_school and "|" in clean
        if has_school and (not is_bullet or is_inline_school_bullet) and groups:
            # If the current group doesn't yet contain a school line (e.g., degree came on line 1, university on line 2),
            # keep this university inside the SAME education entry!
            cur_has_school = any(
                any(k in _BULLET_PREFIX_RE.sub("", gl).lower() for k in school_kw)
                and not any(_BULLET_PREFIX_RE.sub("", gl).lower().startswith(p) for p in non_school_starts)
                for gl in groups[-1]
            )
            if cur_has_school:
                groups.append([ln])
            else:
                groups[-1].append(ln)
        elif not groups:
            groups.append([ln])
        else:
            groups[-1].append(ln)

    cw_list: list[str] = []
    if coursework_lines:
        cw_blob = " ".join(coursework_lines)
        cw_list = [c.strip(" .;") for c in re.split(r"[,;]", cw_blob) if len(c.strip()) >= 3][:10]

    educations: list[EducationNode] = []
    for idx, grp in enumerate(groups[:3]):
        blob = " ".join(grp)
        dm = _DATE_RANGE_RE.search(blob)
        sd, ed = "", ""
        if dm:
            parts_d = re.split(r"\s*[–\-]\s*", dm.group(1), maxsplit=1)
            sd = _normalize_date_token(parts_d[0])
            ed = _normalize_date_token(parts_d[1]) if len(parts_d) > 1 else ""
        gpa_m = re.search(
            r"(?:Cumulative\s+)?(?:C?G\.?P\.?A\.?|Academic Average)\s*:?\s*([0-9.]+(?:\s*/\s*[0-9.]+)?%?)",
            blob,
            re.I,
        )
        gpa_val = re.sub(r"\s*/\s*", "/", gpa_m.group(1).strip()) if gpa_m else ""
        location = _extract_location(blob)

        # Find institution line (prefer line containing a school keyword)
        inst_line = grp[0]
        for gl in grp:
            cl = _BULLET_PREFIX_RE.sub("", gl).strip()
            low_cl = cl.lower()
            if any(k in low_cl for k in school_kw) and not any(low_cl.startswith(p) for p in non_school_starts):
                inst_line = cl
                break
        inst = _DATE_RANGE_RE.sub("", _BULLET_PREFIX_RE.sub("", inst_line)).strip(" ,|–-")
        if gpa_m:
            inst = inst.replace(gpa_m.group(0), "").strip(" ,|–-")
        if location and inst.endswith(location):
            inst = inst[: -len(location)].strip(" ,|–-")
        elif location and f", {location}" in inst:
            inst = inst.replace(f", {location}", "").strip(" ,|–-")
        elif location:
            inst = inst.replace(location, "").strip(" ,|–-")
        if inst.lower().endswith("university of"):
            city = location.split(",", 1)[0].strip()
            if city:
                inst = f"{inst} {city}"

        # Find degree line (explicit degree keyword across ANY line in the group, excluding the chosen inst_line)
        deg = ""
        for gl in grp:
            c = _BULLET_PREFIX_RE.sub("", gl).strip()
            if c == inst_line and len(grp) > 1:
                continue
            low_c = c.lower()
            if any(k in low_c for k in ("bachelor", "master", "b.sc", "b.s.", "bse", "bsn", "bs in", "ba in", "diploma", "candidate for", "high school", "degree", "cum laude", "honor")):
                deg_clean = _DATE_RANGE_RE.sub("", c).strip(" ,|–-")
                if gpa_m:
                    deg_clean = deg_clean.replace(gpa_m.group(0), "").strip(" ,|–-")
                deg = deg_clean[:130]
                break
        if not deg:
            if any(k in blob.lower() for k in ("collegiate", "high school")):
                deg = "High School Diploma"
            else:
                other_lines = [
                    _BULLET_PREFIX_RE.sub("", gl).strip()
                    for gl in grp
                    if _BULLET_PREFIX_RE.sub("", gl).strip() != inst_line
                    and not _BULLET_PREFIX_RE.sub("", gl).strip().lower().startswith("relevant coursework")
                ]
                deg = _DATE_RANGE_RE.sub("", other_lines[0]).strip(" ,|–-")[:120] if other_lines else ""

        # Inline coursework inside education lines (join wrapped continuation lines so "Linear\nAlgebra (A-)" never truncates!)
        entry_cw = list(cw_list) if idx == 0 else []
        if not entry_cw:
            for g_i, gl in enumerate(grp):
                cleaned_gl = _BULLET_PREFIX_RE.sub("", gl).strip()
                cw_m = re.search(r"Relevant Coursework\s*:\s*(.+)$", cleaned_gl, re.I)
                if cw_m:
                    cw_text = cw_m.group(1).strip()
                    # Append any immediately following non-bullet, non-school, non-date continuation lines
                    for nxt in grp[g_i + 1 :]:
                        if _BULLET_PREFIX_RE.match(nxt) or _DATE_RANGE_RE.search(nxt):
                            break
                        nxt_clean = nxt.strip()
                        if any(k in nxt_clean.lower() for k in school_kw) and not any(
                            nxt_clean.lower().startswith(p) for p in non_school_starts
                        ):
                            break
                        if ":" in nxt_clean and len(nxt_clean.split(":", 1)[0]) <= 24:
                            break
                        cw_text = f"{cw_text} {nxt_clean}".strip()
                    entry_cw = [c.strip(" .;") for c in re.split(r"[,;]", cw_text) if len(c.strip()) >= 3][:10]
                    break

        if not deg and " | " in inst:
            inst_p, deg_p = inst.split(" | ", 1)
            inst, deg = inst_p.strip(), deg_p.strip()

        educations.append(
            EducationNode(
                institution=inst[:120],
                degree=deg[:130],
                location=location,
                start_date=sd,
                end_date=ed,
                gpa=gpa_val,
                coursework=entry_cw,
            )
        )
    return educations


def parse_cv_text_deterministic(raw_text: str) -> ExperienceGraphData:
    """Universal section-aware zero-LLM resume parser for all industries & PDF formats."""
    cleaned_raw = _clean_extracted_text(raw_text)
    lines = [ln.strip() for ln in cleaned_raw.splitlines() if ln.strip()]

    section = "header"
    sec_lines: dict[str, list[str]] = {
        "header": [],
        "profile": [],
        "skills": [],
        "experience": [],
        "projects": [],
        "education": [],
        "coursework": [],
        "other": [],
    }
    for ln in lines:
        detected = _classify_section_heading(ln)
        if detected is not None:
            section = detected
            continue
        sec_lines[section].append(ln)

    # 1. Verified skills = canonical skills across entire CV + explicit skills declared in SKILLS/ADDITIONAL sections
    skills_by_key: dict[str, VerifiedSkill] = {}
    for sk in _extract_explicit_skills_from_lines(sec_lines["skills"]):
        skills_by_key[sk.name.lower()] = sk
    for name, cat in extract_known_skills(cleaned_raw):
        skills_by_key.setdefault(name.lower(), VerifiedSkill(name=name, category=cat, source="resume"))
    verified_skills = list(skills_by_key.values())

    # 2. Work Experiences
    experiences: list[WorkExperienceNode] = []
    for title, company, loc, sd, ed, bullets in _parse_role_blocks(sec_lines["experience"]):
        if not bullets and not company:
            continue
        experiences.append(
            WorkExperienceNode(
                title=title,
                company=company,
                location=loc,
                start_date=sd,
                end_date=ed or ("Present" if sd else ""),
                bullets=bullets[:6],
                skills=[s for s, _ in extract_known_skills(" ".join(bullets))][:6],
                source="resume",
            )
        )

    # 3. Projects / Volunteer / Leadership / Extracurriculars
    projects: list[ProjectNode] = []
    for title, company, _loc, sd, ed, bullets in _parse_role_blocks(sec_lines["projects"], fallback_title="Project"):
        if not bullets and not title:
            continue
        proj_name = f"{title} - {company}" if (company and company.lower() not in title.lower()) else title
        date_str = f"{sd} - {ed}".strip(" -") if (sd or ed) else ""
        url_m = re.search(r"([a-z0-9-]+\.(?:dev|me|io|com|org|app)(?:/[\w-]+)?)", f"{proj_name} {' '.join(bullets)}", re.I)
        extracted_url = url_m.group(1) if url_m else ""
        if extracted_url:
            proj_name = re.sub(rf"\s*\({re.escape(extracted_url)}\)", "", proj_name, flags=re.I).strip()
        projects.append(
            ProjectNode(
                name=proj_name[:110],
                date=date_str,
                url=extracted_url,
                tech_stack=[s for s, _ in extract_known_skills(f"{proj_name} {' '.join(bullets)}")][:6],
                bullets=bullets[:4],
                source="resume",
            )
        )

    # 4. Education (supports multiple degrees + coursework + GPA/Average)
    edu_pool = sec_lines["education"] or [
        ln
        for ln in lines
        if any(
            kw in ln.lower()
            for kw in ("university", "college", "collegiate", "high school", "secondary", "bachelor", "master", "b.sc", "b.s.", "m.s.", "diploma")
        )
    ]
    educations = _parse_educations(edu_pool, sec_lines["coursework"])

    # 5. Contact & Summary
    header_text = "\n".join(sec_lines["header"][:10])
    email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", header_text)
    phone_m = re.search(r"(\+?\d{1,2}[ \t.-])?\(?\d{3}\)?[ \t.-]+\d{3}[ \t.-]+\d{4}", header_text)
    gh_m = re.search(r"(?:https?://)?(?:www\.)?github\.com/[\w-]+", header_text, re.I)
    li_m = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w-]+", header_text, re.I)
    full_name = ""
    if sec_lines["header"]:
        first_line = _normalize_spaced_name(sec_lines["header"][0])
        if _looks_like_person_name(first_line):
            full_name = first_line[:80]
    if not full_name:
        name_intro = re.search(
            r"\b(?:my (?:legal )?name is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b",
            cleaned_raw,
            re.I,
        )
        if name_intro:
            full_name = name_intro.group(1).strip()
    location = _extract_location(header_text)

    contact = ParsedContactInfo(
        full_name=full_name,
        email=email_m.group(0) if email_m else "",
        phone=phone_m.group(0).strip() if phone_m else "",
        location=location,
        github_url=(gh_m.group(0) if gh_m.group(0).startswith("http") else f"https://{gh_m.group(0)}") if gh_m else "",
        linkedin_url=(li_m.group(0) if li_m.group(0).startswith("http") else f"https://{li_m.group(0)}") if li_m else "",
    )

    profile_lines = [ln for ln in sec_lines["profile"] if len(ln.strip()) >= 8 and not ln.strip().isdigit()]
    summary = " ".join(profile_lines)[:500].strip()

    return ExperienceGraphData(
        contact=contact,
        summary=summary,
        skills=verified_skills,
        work_experiences=experiences,
        projects=projects,
        educations=educations,
    )


_ACRONYMS = {
    "ai", "ml", "api", "apis", "sfu", "sql", "rag", "cli", "aws", "gcp", "nlp",
    "llm", "llms", "tcp", "udp", "http", "dns", "mvc", "ocr", "etl", "ui", "ux",
    "ios", "sdk", "mcp", "jwt", "pdf", "csv", "json", "gpu", "cpu", "epl",
}
_MANIFEST_FILES = (
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "pom.xml",
    "go.mod",
    "Cargo.toml",
)


class _GitHubBulletsOutput(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=90)
    bullets: list[str] = Field(..., min_length=2, max_length=4)


def _humanize_repo_name(slug: str) -> str:
    cleaned = re.sub(r"[-_]+", " ", (slug or "").strip()).strip()
    if not cleaned:
        return "Project"
    words: list[str] = []
    for tok in cleaned.split():
        low = tok.lower()
        if low in _ACRONYMS:
            words.append(low.upper())
        elif any(c.isupper() for c in tok[1:]):
            # Preserve CamelCase like TitanSwarm or FastAPI
            words.append(tok)
        else:
            words.append(tok.capitalize())
    return " ".join(words)[:90]


_SETUP_BULLET_MARKERS = (
    "pip install",
    "npm install",
    "git clone",
    "docker compose run",
    "docker compose build",
    "python3 -m venv",
    "source venv",
    "http://localhost",
    "copy .env",
    "jump straight to",
    "is already committed",
    "gitignored",
    "named e.g.",
    "from scratch",
    "directly inside the container",
    "e0.csv",
)


def is_setup_instruction_bullet(text: str) -> bool:
    """Detect README installation/download/CLI instructions that should NEVER appear on a resume."""
    s = (text or "").strip()
    if not s:
        return True
    low = s.lower()
    if s.endswith((":", ":.")) or low.startswith(
        (
            "download ",
            "or run ",
            "to rebuild ",
            "to run ",
            "to install ",
            "to start ",
            "clone ",
            "run ",
            "build the image",
            "option ",
            "step ",
            "note:",
            "warning:",
            "todo",
            "built with ",
            "public github repository:",
        )
    ):
        return True
    return any(m in low for m in _SETUP_BULLET_MARKERS)


def _extract_readme_bullets(
    readme_text: str,
    description: str,
    repo_name: str,
    verified_tech: list[str],
    root_files: list[str],
) -> list[str]:
    """Deterministically extract crisp factual project bullets from a GitHub README (zero setup commands, zero hallucinations)."""
    bullets: list[str] = []
    seen_low: set[str] = set()

    def _add(line: str) -> None:
        raw_clean = re.sub(r"\s+", " ", line).strip(" -*•\t")
        # Reject markdown code-block lead-ins ending in ':' BEFORE formatting
        if not raw_clean or raw_clean.endswith(":"):
            return
        s = re.sub(r"`([^`]+)`", r"\1", raw_clean)
        s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
        s = re.sub(r"\*([^*]+)\*", r"\1", s)
        # Clean leading script names like "models.py tunes and trains..." -> "Tuned and trained..." / "Engineered models.py that..."
        s = re.sub(r"^[a-zA-Z0-9_]+\.(?:py|ts|tsx|js|java|go|rs)\s+(?=[a-z])", "", s).strip()
        if s and s[0].islower():
            s = s[0].upper() + s[1:]
        s = s.strip()
        if len(s) < 40 or len(s) > 260:
            return
        low = s.lower()
        if is_setup_instruction_bullet(s):
            return
        extra_skip = (
            "group ", "author", "license", "table of contents", "prerequisites",
            "getting started", "mit license", "contributing", "screenshots", "demo video",
            "section 3", "see below", "pass --", "into data/",
        )
        if any(m in low for m in extra_skip):
            return
        if low in seen_low:
            return
        seen_low.add(low)
        if not s.endswith((".", "!", "?")):
            s += "."
        bullets.append(s)

    if description and len(description) >= 35:
        _add(description)

    if readme_text:
        # Strip fenced code blocks, HTML tags/badges, markdown images
        stripped = re.sub(r"```.*?```", "\n", readme_text, flags=re.S)
        stripped = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", stripped)
        stripped = re.sub(r"<[^>]+>", " ", stripped)

        skip_section = False
        for raw_ln in stripped.splitlines():
            ln = raw_ln.strip()
            if not ln or ln.startswith(("|", "---", "===")):
                continue
            if ln.startswith("#"):
                h_low = ln.lstrip("#").strip().lower()
                skip_section = any(
                    k in h_low
                    for k in (
                        "setup",
                        "install",
                        "getting started",
                        "environment",
                        "data preparation",
                        "prerequisites",
                        "license",
                        "acknowledg",
                        "author",
                        "team",
                        "usage",
                        "quick start",
                        "running",
                        "repository overview",
                        "how to",
                    )
                )
                continue
            if skip_section:
                continue
            if ln.startswith(("-", "*", "•", "1.", "2.", "3.", "4.")):
                candidate = re.sub(r"^(?:[-*•]|\d+\.)\s+", "", ln)
                _add(candidate)
            else:
                for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z])", ln):
                    _add(sent)
            if len(bullets) >= 3:
                break

    # If README was empty or sparse, build honest repo-structure bullet from verified files & stack
    if not bullets:
        tech_str = ", ".join(verified_tech[:6]) if verified_tech else "software engineering tools"
        py_mods = [f for f in root_files if f.endswith((".py", ".ts", ".tsx", ".java", ".go", ".rs"))][:5]
        if py_mods:
            bullets.append(
                f"Engineered {_humanize_repo_name(repo_name)} using {tech_str}, organized across modular source files ({', '.join(py_mods)})."
            )
        else:
            bullets.append(f"Developed {_humanize_repo_name(repo_name)} using {tech_str}.")

    return bullets[:3]


def _strip_setup_sections_for_llm(readme_text: str) -> str:
    """Trim installation/setup boilerplate so the LLM focuses on architecture, modeling, and results."""
    stripped = re.sub(r"```.*?```", "\n", readme_text, flags=re.S)
    out: list[str] = []
    skip = False
    for ln in stripped.splitlines():
        s = ln.strip()
        if s.startswith("#"):
            h_low = s.lstrip("#").strip().lower()
            skip = any(k in h_low for k in ("environment setup", "installation", "prerequisites", "getting started", "license"))
        if not skip:
            out.append(ln)
    return "\n".join(out)[:5500]


_IGNORED_GITHUB_LANGUAGES = {
    "dockerfile",
    "makefile",
    "shell",
    "tex",
    "html",
    "css",
    "scss",
    "sass",
    "less",
    "mako",
    "jinja",
    "smarty",
    "handlebars",
    "ejs",
    "pug",
    "procfile",
    "batchfile",
    "powershell",
    "roff",
    "rich text format",
    "m4",
    "cmake",
    "nix",
    "jupyter notebook",
    "plpgsql",
    "tsql",
}


def _filter_github_languages(lang_data: dict[str, Any], primary_lang: str = "") -> list[str]:
    """Keep substantive programming languages (>= 3% of repo bytes) and drop template/build boilerplate."""
    numeric_items = [
        (str(k), int(v))
        for k, v in lang_data.items()
        if isinstance(v, (int, float)) and v > 0
    ]
    total_bytes = sum(v for _, v in numeric_items) or 1
    lang_list = [
        k
        for k, byte_count in sorted(numeric_items, key=lambda kv: kv[1], reverse=True)
        if k.lower() not in _IGNORED_GITHUB_LANGUAGES and (byte_count / total_bytes) >= 0.03
    ][:4]
    if (
        primary_lang
        and primary_lang not in lang_list
        and primary_lang.lower() not in _IGNORED_GITHUB_LANGUAGES
    ):
        lang_list.insert(0, primary_lang)
    return lang_list[:4]


def _format_repo_date(created_at: str, pushed_at: str, *, now: datetime | None = None) -> str:
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    ref_now = now or datetime.now(UTC)

    def _parse_iso(iso: str) -> datetime | None:
        raw = (iso or "").strip()
        if not raw:
            return None
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            m = re.match(r"^(\d{4})-(\d{2})", raw)
            if not m:
                return None
            y, mo = int(m.group(1)), int(m.group(2))
            return datetime(y, mo, 1, tzinfo=UTC) if 1 <= mo <= 12 else None

    c_dt = _parse_iso(created_at)
    p_dt = _parse_iso(pushed_at)

    # Clamp future UTC edge timestamps (e.g. local Dec 31 vs UTC Jan 1) cleanly to current month/Present
    is_active = False
    if p_dt is not None:
        age_days = (ref_now - p_dt).total_seconds() / 86400.0
        if age_days <= 45.0:
            is_active = True

    c = (c_dt.year, c_dt.month) if c_dt else None
    p = (p_dt.year, p_dt.month) if p_dt else None
    if c and (c > (ref_now.year, ref_now.month)):
        c = (ref_now.year, ref_now.month)

    if c and is_active:
        return f"{months[c[1] - 1]} {c[0]} - Present"
    if c and p:
        if c == p:
            return f"{months[p[1] - 1]} {p[0]}"
        return f"{months[c[1] - 1]} {c[0]} - {months[p[1] - 1]} {p[0]}"
    if p:
        return f"{months[p[1] - 1]} {p[0]}"
    return (pushed_at or "")[:4]


async def _fetch_single_repo_details(
    client: httpx.AsyncClient,
    owner: str,
    repo: dict[str, Any],
    router: Any = None,
    llm_sem: asyncio.Semaphore | None = None,
    skip_llm: bool = False,
) -> ProjectNode:
    slug = str(repo.get("name") or "")
    desc = (repo.get("description") or "").strip()
    lang = str(repo.get("language") or "").strip()
    topics = [str(t) for t in (repo.get("topics") or []) if t]
    homepage = str(repo.get("homepage") or "").strip()
    if homepage and not re.match(r"^https?://", homepage, re.I) and "." in homepage and " " not in homepage:
        homepage = f"https://{homepage}"
    if homepage and not re.search(r"localhost|127\.0\.0\.1", homepage, re.I):
        url = homepage
    else:
        url = str(repo.get("html_url") or "")
    date_str = _format_repo_date(str(repo.get("created_at") or ""), str(repo.get("pushed_at") or ""))

    # Concurrently fetch README, languages, and root file listing
    readme_req = client.get(f"{_GITHUB_API}/repos/{owner}/{slug}/readme")
    langs_req = client.get(f"{_GITHUB_API}/repos/{owner}/{slug}/languages")
    contents_req = client.get(f"{_GITHUB_API}/repos/{owner}/{slug}/contents")
    readme_resp, langs_resp, contents_resp = await asyncio.gather(
        readme_req, langs_req, contents_req, return_exceptions=True
    )

    readme_text = ""
    if isinstance(readme_resp, httpx.Response) and readme_resp.status_code == 200:
        try:
            encoded = readme_resp.json().get("content", "")
            readme_text = base64.b64decode(encoded).decode("utf-8", errors="replace")[:7000]
        except Exception:
            readme_text = ""

    lang_list: list[str] = []
    if isinstance(langs_resp, httpx.Response) and langs_resp.status_code == 200:
        try:
            lang_data = langs_resp.json()
            if isinstance(lang_data, dict):
                lang_list = _filter_github_languages(lang_data, primary_lang=lang)
        except Exception:
            pass
    if not lang_list and lang and lang.lower() not in _IGNORED_GITHUB_LANGUAGES:
        lang_list = [lang]

    root_files: list[str] = []
    manifest_text = ""
    if isinstance(contents_resp, httpx.Response) and contents_resp.status_code == 200:
        try:
            entries = contents_resp.json()
            if isinstance(entries, list):
                root_files = [str(x.get("name") or "") for x in entries if isinstance(x, dict)]
                # Fetch first matching dependency manifest (requirements.txt, package.json, pyproject.toml, etc.)
                for mf in _MANIFEST_FILES:
                    match_entry = next((x for x in entries if isinstance(x, dict) and x.get("name") == mf), None)
                    if match_entry and match_entry.get("download_url"):
                        mr = await client.get(str(match_entry["download_url"]))
                        if mr.status_code == 200:
                            manifest_text += f"\n--- {mf} ---\n{mr.text[:2500]}"
                            break
        except Exception:
            pass

    # Extract 100% verified tech stack from languages + topics + root files + manifest + README (strip URLs so .php links don't falsely match PHP!)
    clean_readme_for_skills = re.sub(r"https?://\S+", " ", readme_text[:4000])
    file_signals = " ".join(root_files)
    signal_blob = f"{' '.join(lang_list)} {' '.join(topics)} {desc} {file_signals} {manifest_text} {clean_readme_for_skills}"
    known = [
        name for name, _ in extract_known_skills(signal_blob)
        if name not in {"Bash", "Shell Scripting", "HTML/CSS"} or not lang_list
    ]
    if any(f.lower().startswith("dockerfile") or "docker-compose" in f.lower() for f in root_files):
        if "Docker" not in known:
            known.append("Docker")
    verified_tech = list(dict.fromkeys([*lang_list, *known]))[:8]

    display_name = _humanize_repo_name(slug)
    bullets = _extract_readme_bullets(readme_text, desc, slug, verified_tech, root_files)

    # When live LLM router is available and the repo has real README/manifest evidence,
    # synthesize 3 sharp, 100% fact-grounded ATS resume bullets directly from the repo evidence!
    has_live_llm = bool(
        router is not None and getattr(router, "cfg", None) is not None and router.cfg.has_live_llm
    )
    if (
        not skip_llm
        and has_live_llm
        and (len(readme_text) >= 120 or len(manifest_text) >= 40 or len(desc) >= 40)
    ):
        try:
            focused_readme = _strip_setup_sections_for_llm(readme_text)
            async def _call_synth():
                return await router.generate_structured(
                    system_prompt=(
                        "You are an elite technical resume writer extracting 3 crisp, recruiter-ready resume bullets "
                        "from a candidate's real GitHub repository.\n"
                        "STRICT GROUNDING RULES:\n"
                        "- Use ONLY facts, algorithms, datasets, frameworks, tools, and numbers explicitly present in "
                        "the provided README, dependency manifest, languages, or file list.\n"
                        "- NEVER invent metrics, user counts, latency gains, or tools not in the source.\n"
                        "- Start each bullet with a strong past-tense action verb (Engineered, Architected, Built, Implemented, Evaluated, Containerized).\n"
                        "- Keep each bullet concise (18-32 words), technical, and free of setup/installation/download instructions or author lists.\n"
                        "- Set `display_name` to a clean professional project title (no course codes like 'CMPT 310 Project'; e.g. 'Premier League Forecast Engine')."
                    ),
                    user_prompt=(
                        f"REPO SLUG: {slug}\n"
                        f"DESCRIPTION: {desc or '(none)'}\n"
                        f"VERIFIED TECH: {', '.join(verified_tech)}\n"
                        f"ROOT FILES: {', '.join(root_files[:25])}\n"
                        f"DEPENDENCIES:\n{manifest_text[:2000] or '(none)'}\n\n"
                        f"README:\n{focused_readme}"
                    ),
                    response_model=_GitHubBulletsOutput,
                    tier="strong",
                    temperature=0.2,
                )

            if llm_sem is not None:
                async with llm_sem:
                    synth, _ = await _call_synth()
            else:
                synth, _ = await _call_synth()
            if synth.bullets:
                clean_llm_bullets = [
                    b.strip().lstrip("•-* ").strip()
                    for b in synth.bullets
                    if len(b.strip()) >= 25 and not is_setup_instruction_bullet(b)
                ]
                if clean_llm_bullets:
                    bullets = clean_llm_bullets[:3]
            if synth.display_name and len(synth.display_name.strip()) >= 3:
                display_name = synth.display_name.strip()[:90]
        except Exception:
            pass

    return ProjectNode(
        name=display_name,
        date=date_str,
        url=url,
        tech_stack=verified_tech[:6],
        github_verified_tech=verified_tech[:8],
        bullets=bullets,
        source="github",
    )


async def fetch_github_projects(
    username_or_url: str,
    max_repos: int = 8,
    router: Any = None,
    existing_cv_keys: set[str] | None = None,
) -> list[ProjectNode]:
    """Async GitHub repo, README, language & dependency verifier (strictly fact-grounded)."""
    username = re.sub(r"^(?:https?://)?github\.com/", "", username_or_url.strip()).strip("/")
    if not username or "/" in username:
        return []

    cv_keys = existing_cv_keys or set()
    llm_sem = asyncio.Semaphore(2)
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "SmartResume/1.0",
    }
    async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
        resp = await client.get(
            f"{_GITHUB_API}/users/{username}/repos",
            params={"per_page": 30, "sort": "pushed", "type": "owner"},
        )
        if resp.status_code != 200:
            return []
        repos = [r for r in resp.json() if isinstance(r, dict) and not r.get("fork")]
        selected = repos[:max_repos]
        if not selected:
            return []

        def _already_on_cv(repo_slug: str) -> bool:
            norm = re.sub(r"[^a-z0-9]+", "", (repo_slug or "").lower())
            if not norm:
                return False
            return any(len(k) >= 4 and (norm in k or k in norm) for k in cv_keys)

        results = await asyncio.gather(
            *[
                _fetch_single_repo_details(
                    client,
                    username,
                    repo,
                    router=router,
                    llm_sem=llm_sem,
                    skip_llm=_already_on_cv(str(repo.get("name") or "")),
                )
                for repo in selected
            ],
            return_exceptions=True,
        )
        return [p for p in results if isinstance(p, ProjectNode)]
