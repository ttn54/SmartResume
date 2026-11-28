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
    ("financial modeling", "Financial Modeling", "Finance & Analytics"),
    ("accounting", "Accounting", "Finance & Analytics"),
]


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
                txt = page.extract_text() or ""
                if txt.strip():
                    parts.append(txt.strip())
        return "\n\n".join(parts)

    if lower.endswith(".docx"):
        doc = Document(io.BytesIO(data))
        return "\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())

    return data.decode("utf-8", errors="replace").strip()


def parse_cv_text_deterministic(raw_text: str) -> ExperienceGraphData:
    """Fast, section-aware zero-LLM fallback parser to structure raw CV text."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    verified_skills = [
        VerifiedSkill(name=name, category=cat, source="resume")
        for name, cat in extract_known_skills(raw_text)
    ]

    # Split lines into logical resume sections so skills never leak into experience/projects
    section = "header"
    sec_lines: dict[str, list[str]] = {"header": [], "skills": [], "experience": [], "projects": [], "education": []}
    for ln in lines:
        upper = re.sub(r"[^A-Z ]", "", ln.upper()).strip()
        if len(upper) <= 32 and upper in {
            "SKILLS", "TECHNICAL SKILLS", "CORE COMPETENCIES", "TECHNOLOGIES",
        }:
            section = "skills"
            continue
        if len(upper) <= 32 and upper in {
            "EXPERIENCE", "WORK EXPERIENCE", "PROFESSIONAL EXPERIENCE", "EMPLOYMENT",
        }:
            section = "experience"
            continue
        if len(upper) <= 32 and upper in {
            "PROJECTS", "TECHNICAL PROJECTS", "PERSONAL PROJECTS", "SELECTED PROJECTS",
        }:
            section = "projects"
            continue
        if len(upper) <= 32 and upper in {"EDUCATION", "ACADEMIC BACKGROUND"}:
            section = "education"
            continue
        sec_lines[section].append(ln)

    def _collect_bullets(block: list[str]) -> list[str]:
        out: list[str] = []
        for ln in block:
            if re.match(r"^[•\-\*▪]\s+", ln):
                out.append(re.sub(r"^[•\-\*▪]\s+", "", ln).strip())
            elif out and not re.search(r"(20\d\d|Present)", ln) and len(ln) < 140:
                out[-1] = f"{out[-1]} {ln}".strip()
        return [b for b in out if len(b) > 20]

    projects: list[ProjectNode] = []
    if sec_lines["projects"]:
        cur_name = ""
        cur_date = ""
        cur_bullets: list[str] = []
        for ln in sec_lines["projects"]:
            if re.match(r"^[•\-\*▪]\s+", ln):
                cur_bullets.append(re.sub(r"^[•\-\*▪]\s+", "", ln).strip())
            elif cur_bullets and not re.search(r"(20\d\d|Present)", ln):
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
                date_match = re.search(r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+20\d\d\s*[–-]\s*(?:Present|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+20\d\d))", ln)
                if date_match:
                    cur_date = date_match.group(1)
                    cur_name = ln[: date_match.start()].strip(" |–-")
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

    experiences: list[WorkExperienceNode] = []
    exp_bullets = _collect_bullets(sec_lines["experience"])
    if exp_bullets:
        header_line = next((ln for ln in sec_lines["experience"] if not re.match(r"^[•\-\*▪]\s+", ln)), "Software Engineer")
        experiences.append(
            WorkExperienceNode(
                title=header_line[:100],
                company="",
                bullets=exp_bullets[:6],
                skills=[s.name for s in verified_skills[:8]],
                source="resume",
            )
        )

    edu_pool = sec_lines["education"] or [
        ln
        for ln in lines
        if any(
            kw in ln.lower()
            for kw in ("university", "college", "bachelor", "master", "b.sc", "b.s.", "m.s.")
        )
    ]
    educations = (
        [EducationNode(institution=edu_pool[0][:120], degree=edu_pool[1][:120] if len(edu_pool) > 1 else "Degree")]
        if edu_pool
        else []
    )

    header_text = "\n".join(sec_lines["header"][:6])
    email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", header_text)
    phone_m = re.search(r"(\+?\d{1,2}[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}", header_text)
    gh_m = re.search(r"(?:https?://)?(?:www\.)?github\.com/[\w-]+", header_text, re.I)
    li_m = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w-]+", header_text, re.I)
    full_name = ""
    if sec_lines["header"]:
        first_line = sec_lines["header"][0].strip()
        if "@" not in first_line and not re.search(r"\d{3}", first_line) and 2 <= len(first_line.split()) <= 4:
            full_name = first_line[:80]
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

    summary = ""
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
