"""Async enrichers (GitHub repo verifier, portfolio extractor, CV PDF/DOCX parser)."""

from __future__ import annotations

import base64
import io
import re

import httpx
import pdfplumber
from docx import Document

from smartresume.domain.experience import (
    EducationNode,
    ExperienceGraphData,
    ParsedContactInfo,
    ProjectNode,
    VerifiedSkill,
    WorkExperienceNode,
)

_GITHUB_API = "https://api.github.com"

_CANONICAL_TECH: list[tuple[str, str, str]] = [
    ("python", "Python", "Languages"),
    ("typescript", "TypeScript", "Languages"),
    ("javascript", "JavaScript", "Languages"),
    ("golang", "Go", "Languages"),
    ("rust", "Rust", "Languages"),
    ("java", "Java", "Languages"),
    ("c++", "C++", "Languages"),
    ("c#", "C#", "Languages"),
    ("swift", "Swift", "Languages"),
    ("kotlin", "Kotlin", "Languages"),
    ("dart", "Dart", "Languages"),
    ("ruby", "Ruby", "Languages"),
    ("php", "PHP", "Languages"),
    ("scala", "Scala", "Languages"),
    ("sql", "SQL", "Languages"),
    ("bash", "Bash", "Languages"),
    ("react", "React", "Frontend"),
    ("next.js", "Next.js", "Frontend"),
    ("nextjs", "Next.js", "Frontend"),
    ("tailwind", "Tailwind CSS", "Frontend"),
    ("vue", "Vue", "Frontend"),
    ("angular", "Angular", "Frontend"),
    ("svelte", "Svelte", "Frontend"),
    ("fastapi", "FastAPI", "Backend & Systems"),
    ("django", "Django", "Backend & Systems"),
    ("flask", "Flask", "Backend & Systems"),
    ("spring boot", "Spring Boot", "Backend & Systems"),
    (".net", ".NET", "Backend & Systems"),
    ("node.js", "Node.js", "Backend & Systems"),
    ("express", "Express", "Backend & Systems"),
    ("restful apis", "RESTful APIs", "Backend & Systems"),
    ("graphql", "GraphQL", "Backend & Systems"),
    ("grpc", "gRPC", "Backend & Systems"),
    ("tcp sockets", "TCP Sockets", "Backend & Systems"),
    ("postgresql", "PostgreSQL", "Databases"),
    ("postgres", "PostgreSQL", "Databases"),
    ("mysql", "MySQL", "Databases"),
    ("sqlite", "SQLite", "Databases"),
    ("pgvector", "pgvector", "Databases"),
    ("redis", "Redis", "Databases"),
    ("mongodb", "MongoDB", "Databases"),
    ("docker", "Docker", "Cloud & DevOps"),
    ("kubernetes", "Kubernetes", "Cloud & DevOps"),
    ("aws", "AWS", "Cloud & DevOps"),
    ("azure", "Azure", "Cloud & DevOps"),
    ("gcp", "GCP", "Cloud & DevOps"),
    ("terraform", "Terraform", "Cloud & DevOps"),
    ("git", "Git", "Cloud & DevOps"),
    ("github", "GitHub", "Cloud & DevOps"),
    ("github actions", "GitHub Actions", "Cloud & DevOps"),
    ("continuous integration", "CI/CD", "Cloud & DevOps"),
    ("ci/cd", "CI/CD", "Cloud & DevOps"),
    ("linux", "Linux", "Cloud & DevOps"),
    ("maven", "Maven", "Cloud & DevOps"),
    ("playwright", "Playwright", "Testing & Automation"),
    ("pytest", "Pytest", "Testing & Automation"),
    ("junit", "JUnit", "Testing & Automation"),
    ("jest", "Jest", "Testing & Automation"),
    ("cypress", "Cypress", "Testing & Automation"),
    ("openai", "OpenAI", "AI & Data"),
    ("anthropic", "Anthropic", "AI & Data"),
    ("gemini", "Gemini", "AI & Data"),
    ("pytorch", "PyTorch", "AI & Data"),
    ("langchain", "LangChain", "AI & Data"),
    ("rag", "RAG", "AI & Data"),
    ("faiss", "FAISS", "AI & Data"),
    ("pandas", "Pandas", "AI & Data"),
    ("github copilot", "GitHub Copilot", "AI Tools"),
    ("claude code", "Claude Code", "AI Tools"),
    ("openai codex", "OpenAI Codex", "AI Tools"),
    ("confluence", "Confluence", "Collaboration & Docs"),
    ("sharepoint", "SharePoint", "Collaboration & Docs"),
    ("microsoft 365", "Microsoft 365", "Collaboration & Docs"),
    ("mermaid", "Mermaid", "Collaboration & Docs"),
    ("jira", "Jira", "Collaboration & Docs"),
    ("figma", "Figma", "Design"),
    ("stripe", "Stripe", "Backend & Systems"),
    # Retail, Operations, Hospitality, Business, Sales & General Workforce
    ("inventory", "Inventory Management", "Operations & Inventory"),
    ("stocking", "Replenishment & Stocking", "Operations & Inventory"),
    ("stock merchandise", "Replenishment & Stocking", "Operations & Inventory"),
    ("replenishment", "Replenishment & Stocking", "Operations & Inventory"),
    ("fulfillment", "Order Fulfillment", "Operations & Inventory"),
    ("merchandising", "Merchandising & Presentation", "Operations & Inventory"),
    ("merchandise presentation", "Merchandising & Presentation", "Operations & Inventory"),
    ("floor set", "Floor Set Execution", "Operations & Inventory"),
    ("loss prevention", "Loss Prevention", "Operations & Inventory"),
    ("standard operating procedures", "Standard Operating Procedures (SOPs)", "Operations & Inventory"),
    ("safety", "Workplace Safety & Hygiene", "Operations & Inventory"),
    ("onboarding", "Onboarding & Training", "Leadership & Teamwork"),
    ("training", "Staff Training", "Leadership & Teamwork"),
    ("conflict resolution", "Conflict Resolution", "Leadership & Teamwork"),
    ("customer service", "Customer Service", "Customer Experience & Sales"),
    ("customer care", "Customer Service", "Customer Experience & Sales"),
    ("customer-facing", "Customer Service", "Customer Experience & Sales"),
    ("customer experience", "Customer Experience", "Customer Experience & Sales"),
    ("retail", "Retail Operations", "Operations & Inventory"),
    ("point-of-sale", "POS Systems", "Systems & Tools"),
    ("pos", "POS Systems", "Systems & Tools"),
    ("cash handling", "Cash Handling", "Customer Experience & Sales"),
    ("cashier", "Cashier & Checkout Operations", "Customer Experience & Sales"),
    ("loyalty program", "Loyalty Program Enrollment", "Customer Experience & Sales"),
    ("warranty sales", "Warranty & Add-on Sales", "Customer Experience & Sales"),
    ("credit card enrollment", "Credit Card Enrollment", "Customer Experience & Sales"),
    ("product recommendations", "Product Recommendations", "Customer Experience & Sales"),
    ("sales", "Sales & Upselling", "Customer Experience & Sales"),
    ("food safety", "Food Safety & Sanitation", "Operations & Inventory"),
    ("sanitation", "Sanitation & Hygiene", "Operations & Inventory"),
    ("scheduling", "Shift Scheduling", "Operations & Inventory"),
    ("bilingual", "Bilingual Communication", "Languages & Communication"),
    ("excel", "Microsoft Excel", "Systems & Tools"),
    ("salesforce", "Salesforce", "Systems & Tools"),
    ("pigment", "Pigment", "Systems & Tools"),
    ("financial modeling", "Financial Modeling", "Finance & Analytics"),
    ("financial analysis", "Financial Analysis", "Finance & Analytics"),
    ("fp&a", "FP&A", "Finance & Analytics"),
    ("budgeting", "Budgeting & Forecasting", "Finance & Analytics"),
    ("forecasting", "Budgeting & Forecasting", "Finance & Analytics"),
    ("variance", "Variance Analysis", "Finance & Analytics"),
    ("p&l", "P&L Management", "Finance & Analytics"),
    ("management reporting", "Management Reporting", "Finance & Analytics"),
    ("accounting", "Accounting", "Finance & Analytics"),
    ("barista", "Barista & Beverage Preparation", "Customer Experience & Sales"),
    ("cooking", "Food Preparation & Kitchen Operations", "Operations & Inventory"),
    ("hygienic", "Food Safety & Hygiene", "Operations & Inventory"),
    ("wastage", "Waste & Inventory Control", "Operations & Inventory"),
    ("spoilage", "Waste & Inventory Control", "Operations & Inventory"),
    ("cash out", "Cash Handling & Reconciliation", "Customer Experience & Sales"),
    ("handling money", "Cash Handling & Reconciliation", "Customer Experience & Sales"),
    ("conflict", "Conflict Resolution & Teamwork", "Leadership & Communication"),
    ("teamwork", "Teamwork & Collaboration", "Leadership & Communication"),
    ("mathematics", "Quantitative & Math Skills", "Finance & Analytics"),
    ("math skills", "Quantitative & Math Skills", "Finance & Analytics"),
]


def _extract_pdf_page_column_aware(page: pdfplumber.page.Page) -> str:
    """Extract text from a PDF page while preserving reading order on 2-column Canva/modern resumes."""
    bx0, btop, bx1, bbot = page.bbox
    w, h = bx1 - bx0, bbot - btop
    if w <= 0 or h <= 0:
        return (page.extract_text() or "").strip()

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
                return merged
        except Exception:
            pass
    return (page.extract_text() or "").strip()


def extract_known_skills(text: str) -> list[tuple[str, str]]:
    """Return unique (canonical_name, category) tuples verified in *text*."""
    lower = text.lower()
    seen: set[str] = set()
    found: list[tuple[str, str]] = []
    for needle, display, cat in _CANONICAL_TECH:
        pattern = r"\b" + re.escape(needle) + r"\b" if " " not in needle else re.escape(needle)
        if re.search(pattern, lower) and display.lower() not in seen:
            seen.add(display.lower())
            found.append((display, cat))
    return found


def extract_text_from_cv_bytes(filename: str, data: bytes) -> str:
    """Extract plain text from uploaded PDF, DOCX, or TXT/MD resume bytes."""
    lower = filename.lower()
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
        return "\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())

    return data.decode("utf-8", errors="replace").strip()


_DATE_RANGE_RE = re.compile(
    r"((?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+)?20\d\d\s*[–\-]\s*"
    r"(?:Present|Current|(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+)?20\d\d))",
    re.I,
)


_ROLE_TITLE_WORDS = {
    "engineer", "developer", "student", "manager", "analyst", "specialist",
    "associate", "designer", "architect", "consultant", "director", "intern",
    "resume", "curriculum", "vitae", "senior", "junior", "lead", "staff",
}


def _normalize_spaced_name(raw: str) -> str:
    """Collapse Canva letter-spaced names like 'D A T T O' -> 'Dat To'."""
    tokens = raw.strip().split()
    if len(tokens) >= 4 and all(len(t) == 1 and t.isalpha() for t in tokens):
        # Preserve double-space word boundaries if present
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


def _parse_plain_sentences(lines: list[str]) -> list[str]:
    """Turn bullet-less Canva sentence lines into clean individual resume bullets."""
    bullets: list[str] = []
    buf = ""
    for ln in lines:
        clean = re.sub(r"^[•\-\*▪]\s+", "", ln).strip()
        if not clean:
            continue
        if re.match(r"^[•\-\*▪]\s+", ln):
            if buf:
                bullets.append(buf.strip())
                buf = ""
            bullets.append(clean)
            continue
        # Start a new bullet when line ends a previous sentence or starts with a capitalized action phrase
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


def parse_cv_text_deterministic(raw_text: str) -> ExperienceGraphData:
    """Fast, section-aware zero-LLM fallback parser supporting 1-col LaTeX and 2-col Canva PDFs."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    verified_skills = [
        VerifiedSkill(name=name, category=cat, source="resume")
        for name, cat in extract_known_skills(raw_text)
    ]

    section = "header"
    sec_lines: dict[str, list[str]] = {
        "header": [],
        "profile": [],
        "skills": [],
        "experience": [],
        "projects": [],
        "volunteer": [],
        "education": [],
        "other": [],
    }
    for ln in lines:
        upper = re.sub(r"[^A-Z ]", "", ln.upper()).strip()
        if len(upper) <= 34:
            if upper in {"CONTACT", "CONTACT INFORMATION"}:
                section = "header"
                continue
            if upper in {"PROFILE", "SUMMARY", "OBJECTIVE", "ABOUT ME", "PROFESSIONAL SUMMARY"}:
                section = "profile"
                continue
            if upper in {"SKILLS", "TECHNICAL SKILLS", "CORE COMPETENCIES", "TECHNOLOGIES", "KEY SKILLS"}:
                section = "skills"
                continue
            if upper in {"EXPERIENCE", "WORK EXPERIENCE", "PROFESSIONAL EXPERIENCE", "EMPLOYMENT", "EMPLOYMENT HISTORY"}:
                section = "experience"
                continue
            if upper in {"PROJECTS", "TECHNICAL PROJECTS", "PERSONAL PROJECTS", "SELECTED PROJECTS"}:
                section = "projects"
                continue
            if upper in {"VOLUNTEER", "VOLUNTEER EXPERIENCE", "VOLUNTEERING", "ACTIVITIES", "EXTRACURRICULAR ACTIVITIES", "LEADERSHIP"}:
                section = "volunteer"
                continue
            if upper in {"EDUCATION", "ACADEMIC BACKGROUND"}:
                section = "education"
                continue
            if upper in {"REFERENCES", "INTERESTS", "HOBBIES", "LANGUAGES"}:
                section = "other"
                continue
        sec_lines[section].append(ln)

    # 1. Projects section (explicit bullets or sentences)
    projects: list[ProjectNode] = []
    if sec_lines["projects"]:
        cur_name = ""
        cur_date = ""
        cur_bullets: list[str] = []
        for ln in sec_lines["projects"]:
            if re.match(r"^[•\-\*▪]\s+", ln):
                cur_bullets.append(re.sub(r"^[•\-\*▪]\s+", "", ln).strip())
            elif cur_bullets and not _DATE_RANGE_RE.search(ln):
                cur_bullets[-1] = f"{cur_bullets[-1]} {ln}".strip()
            else:
                if cur_name and cur_bullets:
                    projects.append(
                        ProjectNode(
                            name=cur_name,
                            date=cur_date,
                            tech_stack=[s for s, _ in extract_known_skills(f"{cur_name} {' '.join(cur_bullets)}")][:6],
                            bullets=cur_bullets[:4],
                            source="resume",
                        )
                    )
                    cur_bullets = []
                dm = _DATE_RANGE_RE.search(ln)
                if dm:
                    cur_date = dm.group(1)
                    cur_name = ln[: dm.start()].strip(" |–-")
                elif not cur_name:
                    cur_name = ln[:100]
        if cur_name and cur_bullets:
            projects.append(
                ProjectNode(
                    name=cur_name,
                    date=cur_date,
                    tech_stack=[s for s, _ in extract_known_skills(f"{cur_name} {' '.join(cur_bullets)}")][:6],
                    bullets=cur_bullets[:4],
                    source="resume",
                )
            )

    # Volunteer section -> structured ProjectNode entries so they're preserved in tailoring!
    if sec_lines["volunteer"]:
        vol_name = ""
        vol_lines: list[str] = []
        for ln in sec_lines["volunteer"]:
            is_title_line = (
                len(ln) <= 45
                and not ln.endswith(",")
                and (
                    " - " in ln
                    or ln.istitle()
                    or (len(ln.split()) <= 4 and ln[0].isupper() and not ln.lower().startswith(("help ", "make ", "organize ", "assist ")))
                )
            )
            if is_title_line and vol_lines:
                projects.append(
                    ProjectNode(
                        name=vol_name or "Volunteer Activity",
                        date="Volunteer",
                        bullets=_parse_plain_sentences(vol_lines)[:3] or [" ".join(vol_lines)],
                        source="resume",
                    )
                )
                vol_name = ln.rstrip(".")
                vol_lines = []
            elif not vol_name:
                vol_name = ln.rstrip(".")
            else:
                vol_lines.append(ln)
        if vol_name:
            projects.append(
                ProjectNode(
                    name=vol_name,
                    date="Volunteer",
                    bullets=_parse_plain_sentences(vol_lines)[:3] or ([" ".join(vol_lines)] if vol_lines else []),
                    source="resume",
                )
            )

    # 2. Work Experiences (handles BOTH bulleted LaTeX resumes AND bullet-less multi-role Canva resumes!)
    experiences: list[WorkExperienceNode] = []
    exp_lines = sec_lines["experience"]
    if exp_lines:
        cur_title = ""
        cur_company = ""
        cur_start = ""
        cur_end = ""
        cur_body: list[str] = []

        def _flush_exp() -> None:
            if not cur_title and not cur_company:
                return
            bullets = _parse_plain_sentences(cur_body)
            if bullets:
                experiences.append(
                    WorkExperienceNode(
                        title=(cur_title or cur_company)[:100],
                        company=cur_company[:100],
                        start_date=cur_start,
                        end_date=cur_end or "Present",
                        bullets=bullets[:6],
                        skills=[s for s, _ in extract_known_skills(" ".join(bullets))][:6],
                        source="resume",
                    )
                )

        for idx, ln in enumerate(exp_lines):
            dm = _DATE_RANGE_RE.search(ln)
            is_bullet = bool(re.match(r"^[•\-\*▪]\s+", ln))
            if dm and not is_bullet:
                # Company + date line (or "Title - Company | 2021 - 2023")
                before_date = ln[: dm.start()].strip(" |–-")
                date_str = dm.group(1)
                parts_d = re.split(r"\s*[–\-]\s*", date_str, maxsplit=1)
                d_start = parts_d[0].strip()
                d_end = parts_d[1].strip() if len(parts_d) > 1 else "Present"

                # Check if previous buffered line was a short role title (e.g. "Cook", "Barista", "Cashier")
                if cur_body and len(cur_body[-1]) <= 42 and not cur_body[-1].endswith(".") and len(cur_body[-1].split()) <= 5:
                    next_title = cur_body.pop()
                    _flush_exp()
                    cur_title = next_title
                    cur_company = before_date
                elif not cur_body and cur_title and not cur_company:
                    cur_company = before_date
                else:
                    _flush_exp()
                    if " - " in before_date or " — " in before_date or " | " in before_date:
                        sp = re.split(r"\s*(?:—|-|\|)\s*", before_date, maxsplit=1)
                        cur_title = sp[0].strip()
                        cur_company = sp[1].strip() if len(sp) > 1 else ""
                    else:
                        cur_title = before_date
                        cur_company = ""
                cur_start = d_start
                cur_end = d_end
                cur_body = []
            elif not is_bullet and not cur_title and idx == 0:
                if " - " in ln or " — " in ln:
                    sp = re.split(r"\s*(?:—|-)\s*", ln, maxsplit=1)
                    cur_title = sp[0].strip()
                    cur_company = sp[1].strip() if len(sp) > 1 else ""
                else:
                    cur_title = ln[:100]
            else:
                cur_body.append(ln)
        _flush_exp()

        # Fallback if experience lines had no recognizable date headers
        if not experiences:
            bullets = _parse_plain_sentences(exp_lines[1:] if len(exp_lines) > 1 else exp_lines)
            if bullets:
                experiences.append(
                    WorkExperienceNode(
                        title=exp_lines[0][:100],
                        company="",
                        bullets=bullets[:6],
                        skills=[s.name for s in verified_skills[:8]],
                        source="resume",
                    )
                )

    # 3. Education (supports universities, colleges, AND high schools / collegiates!)
    edu_pool = sec_lines["education"] or [
        ln
        for ln in lines
        if any(
            kw in ln.lower()
            for kw in ("university", "college", "collegiate", "high school", "secondary", "bachelor", "master", "b.sc", "b.s.", "m.s.", "diploma")
        )
    ]
    educations: list[EducationNode] = []
    if edu_pool:
        edu_blob = " ".join(edu_pool)
        dm = _DATE_RANGE_RE.search(edu_blob)
        e_start, e_end = "", ""
        if dm:
            parts_d = re.split(r"\s*[–\-]\s*", dm.group(1), maxsplit=1)
            e_start = parts_d[0].strip()
            e_end = parts_d[1].strip() if len(parts_d) > 1 else ""
        gpa_m = re.search(r"(?:GPA|Academic Average)\s*:?\s*([0-9.]+%?)", edu_blob, re.I)
        inst = edu_pool[0].strip(" ,")[:120]
        deg = ""
        for ln in edu_pool[1:]:
            if any(k in ln.lower() for k in ("bachelor", "master", "b.sc", "b.s.", "diploma", "high school", "degree", "honor", "average")):
                deg = ln[:120]
                break
        if not deg:
            deg = "High School Diploma" if any(k in edu_blob.lower() for k in ("collegiate", "high school")) else (edu_pool[1][:120] if len(edu_pool) > 1 else "Degree")
        educations.append(
            EducationNode(
                institution=inst,
                degree=deg,
                start_date=e_start,
                end_date=e_end,
                gpa=gpa_m.group(1) if gpa_m else "",
            )
        )

    # 4. Contact & Summary
    header_text = "\n".join(sec_lines["header"][:10])
    email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", header_text)
    phone_m = re.search(r"(\+?\d{1,2}[\s.-]?)?\(?\d{3}\)?[\s.-]+\d{3}[\s.-]+\d{4}", header_text)
    gh_m = re.search(r"(?:https?://)?(?:www\.)?github\.com/[\w-]+", header_text, re.I)
    li_m = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w-]+", header_text, re.I)
    full_name = ""
    if sec_lines["header"]:
        first_line = _normalize_spaced_name(sec_lines["header"][0])
        if _looks_like_person_name(first_line):
            full_name = first_line[:80]
    if not full_name:
        name_intro = re.search(r"\b(?:my (?:legal )?name is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b", raw_text, re.I)
        if name_intro:
            full_name = name_intro.group(1).strip()
    location = ""
    loc_m = re.search(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?,\s*[A-Z]{2})\b", header_text)
    if loc_m:
        location = loc_m.group(1)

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


async def fetch_github_projects(username_or_url: str, max_repos: int = 6) -> list[ProjectNode]:
    """Async GitHub repo & README verifier using httpx (never blocks event loop)."""
    username = re.sub(r"^(?:https?://)?github\.com/", "", username_or_url.strip()).strip("/")
    if not username or "/" in username:
        return []

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "SmartResume/1.0",
    }
    async with httpx.AsyncClient(timeout=12.0, headers=headers) as client:
        resp = await client.get(
            f"{_GITHUB_API}/users/{username}/repos",
            params={"per_page": 50, "sort": "pushed", "type": "owner"},
        )
        if resp.status_code != 200:
            return []
        repos = resp.json()

        owned = [
            r
            for r in repos
            if not r.get("fork", False)
            and r.get("name", "").lower() != username.lower()
            and r.get("language") is not None
        ]
        owned.sort(key=lambda r: (r.get("stargazers_count", 0), r.get("pushed_at", "")), reverse=True)
        selected = owned[:max_repos]

        projects: list[ProjectNode] = []
        for repo in selected:
            name = repo["name"]
            desc = (repo.get("description") or "").strip()
            lang = repo.get("language") or ""
            readme_text = ""
            readme_resp = await client.get(f"{_GITHUB_API}/repos/{username}/{name}/readme")
            if readme_resp.status_code == 200:
                rdata = readme_resp.json()
                if rdata.get("encoding") == "base64":
                    readme_text = base64.b64decode(rdata["content"].replace("\n", "")).decode(
                        "utf-8", errors="replace"
                    )[:4000]

            combined = f"{lang} {desc}\n{readme_text}"
            verified_tech = [t for t, _ in extract_known_skills(combined)]
            if lang and lang.lower() not in {t.lower() for t in verified_tech}:
                verified_tech.insert(0, lang)

            bullets: list[str] = []
            if desc:
                bullets.append(desc)
            for line in readme_text.splitlines():
                clean = re.sub(r"^[•\-\*]\s+", "", line.strip())
                if re.match(r"^[•\-\*]\s+", line.strip()) and 25 <= len(clean) <= 180:
                    bullets.append(clean)
                    if len(bullets) >= 3:
                        break
            if not bullets:
                bullets.append(f"Built {name} using {', '.join(verified_tech[:4]) or lang}.")

            pushed = (repo.get("pushed_at") or "")[:7]
            projects.append(
                ProjectNode(
                    name=name,
                    date=pushed,
                    url=repo.get("html_url", ""),
                    tech_stack=verified_tech[:6],
                    github_verified_tech=verified_tech[:10],
                    bullets=bullets[:4],
                    source="github",
                )
            )
        return projects
