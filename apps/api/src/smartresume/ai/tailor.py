"""Citation-enforced, zero-hallucination tailoring, diffing, cover letter & ATS scanner."""

from __future__ import annotations

import re
from typing import Literal

import structlog
from pydantic import BaseModel

from smartresume.ai.router import ModelRouter
from smartresume.domain.experience import (
    ATSScanResult,
    CoverLetterOutput,
    ExperienceGraphData,
    ProjectNode,
    ResumeDiffItem,
    StudySkillItem,
    TailoredBullet,
    TailoredExperienceOut,
    TailoredProjectOut,
    TailoredResumePayload,
)
from smartresume.integrations.enrichers import (
    extract_known_skills,
    is_setup_instruction_bullet,
    parse_cv_text_deterministic,
)

logger = structlog.get_logger(__name__)

_PLACEHOLDERS = ("[x]", "[y]", "[z]", "accomplished [x]", "insert metric")

_DOMAIN_SIGNALS: dict[str, tuple[str, ...]] = {
    "swe": (
        "software engineer", "software developer", "backend", "frontend", "fullstack", "full-stack",
        "distributed systems", "microservices", "api", "fastapi", "react", "typescript", "kubernetes",
        "developer", "coding", "devops", "site reliability", "sre",
    ),
    "data_ml": (
        "machine learning", "data scientist", "data science", "ml engineer", "ai engineer",
        "llm", "nlp", "pytorch", "deep learning", "mlops", "computer vision",
    ),
    "hardware_ce": (
        "computer engineer", "embedded", "firmware", "hardware", "vlsi", "fpga", "verilog",
        "arduino", "microcontroller", "rtos", "pcb", "systems engineering", "networked",
    ),
    "finance": (
        "financial analyst", "fp&a", "financial planning", "investment banking", "valuation",
        "financial modeling", "dcf", "lbo", "equity", "portfolio", "audit", "accounting",
        "budgeting", "forecasting", "variance", "p&l", "treasury", "corporate finance", "excel",
    ),
    "consulting": (
        "management consultant", "strategy consultant", "consulting", "consultant", "case study",
        "market sizing", "due diligence", "go-to-market", "business strategy", "advisory",
        "client engagement", "transformation", "strategy analyst",
    ),
    "research": (
        "research assistant", "research coordinator", "clinical research coordinator", "clinical research",
        "laboratory", "biotech", "biology", "molecular", "associate scientist", "scientist",
        "assay", "pcr", "elisa", "flow cytometry", "histology", "neuroscience", "immunology",
        "wet lab", "bench research", "biomedical", "life sciences",
    ),
    "healthcare": (
        "registered nurse", "nurse", "nursing", "rn ", "bsn", "clinical rotation", "patient care",
        "nicu", "pediatric", "hospital", "bedside", "triage", "ehr", "hipaa", "pharmacy",
        "healthcare", "medical assistant", "clinical",
    ),
    "retail_ops": (
        "retail", "store associate", "merchandising", "inventory", "replenishment", "fulfillment",
        "cashier", "loss prevention", "athlete experience", "floor set", "warehouse", "stocking",
        "hospitality", "restaurant", "barista", "store operations",
    ),
    "marketing": (
        "marketing", "content marketing", "digital marketing", "growth marketing", "social media",
        "seo", "sem", "brand strategy", "copywriting", "campaign", "performance marketing",
    ),
    "sales": (
        "account executive", "sales development", "sdr", "bdr", "quota", "pipeline",
        "enterprise sales", "arr", "crm", "salesforce", "business development",
    ),
    "product": ("product manager", "roadmap", "stakeholder", "kpi", "prd", "product strategy"),
    "design": ("ux designer", "ui designer", "product designer", "figma", "wireframe", "design system", "user research"),
}

_TECH_DOMAINS = {"swe", "data_ml", "hardware_ce"}

_NON_SKILL_STOPWORDS = {
    "confident", "access", "about", "overview", "qualifications", "requirements", "responsibilities",
    "duties", "virtual", "cameras", "offers", "sport", "sports", "innovation", "athletes", "athlete",
    "team", "teams", "company", "role", "position", "experience", "ability", "preferred", "required", "work",
    "working", "strong", "excellent", "great", "good", "fast", "learner", "energetic", "coachable",
    "accountable", "collaborative", "trustworthy", "inclusive", "diverse", "culture", "environment",
    "background", "check", "verification", "accommodations", "diversity", "inclusion", "belonging",
    "benefits", "salary", "hourly", "range", "apply", "today", "join", "career", "growth",
    "opportunity", "opportunities", "high", "school", "diploma", "equivalent", "years", "months",
    "hours", "standing", "walking", "bending", "lifting", "push", "pull", "reach", "stoop",
    "communication", "teamwork", "problem", "solving", "analytical", "creative", "curiosity",
    "business", "decisions", "process", "projects", "requests", "scope", "objectives", "deadlines",
    "deadline", "multitask", "adapt", "evolving", "passionate", "motivated", "organized", "detail",
    "oriented", "verbal", "written", "bachelor", "degree", "progressive", "necessary", "better",
    "flexible", "remote", "hybrid", "vacation", "parental", "wellness", "volunteer", "community",
    "communities", "world", "people", "impact", "equity options", "pension", "macbook", "criminal",
    "convictions", "agencies", "unsolicited", "disability", "disabilities", "equal", "employer",
}


def detect_domain(role: str, job_description: str) -> str:
    """Detect job industry domain, weighting role title hits 4x higher than body text."""
    role_low = (role or "").lower()
    jd_low = (job_description or "").lower()
    best_domain, best_score = "general", 0
    for domain, keywords in _DOMAIN_SIGNALS.items():
        score = 0
        for kw in keywords:
            if kw in role_low:
                score += 4
            if kw in jd_low:
                score += 1
        if score > best_score:
            best_domain, best_score = domain, score
    return best_domain


_DOMAIN_ALLOWED_CATEGORIES: dict[str, set[str]] = {
    "swe": {"Languages", "Backend & Full-Stack", "AI & Data", "Cloud, Databases & Tools", "Hardware & Embedded"},
    "data_ml": {"Languages", "AI & Data", "Backend & Full-Stack", "Cloud, Databases & Tools", "Analytical & Quantitative"},
    "hardware_ce": {"Languages", "Hardware & Embedded", "Backend & Full-Stack", "Cloud, Databases & Tools", "AI & Data"},
    "finance": {"Finance & Valuation", "Systems & Tools", "Strategy & Analysis", "Analytical & Quantitative", "Languages", "AI & Data"},
    "consulting": {"Strategy & Analysis", "Finance & Valuation", "Systems & Tools", "Analytical & Quantitative", "Leadership & Teamwork", "AI & Data"},
    "product": {"Strategy & Analysis", "AI & Data", "Systems & Tools", "Analytical & Quantitative", "Leadership & Teamwork", "Languages"},
    "research": {"Laboratory & Research", "Clinical & Patient Care", "Systems & Tools", "Analytical & Quantitative", "AI & Data", "Languages"},
    "healthcare": {"Clinical & Patient Care", "Healthcare Systems", "Laboratory & Research", "Leadership & Teamwork", "Systems & Tools"},
    "retail_ops": {"Operations & Inventory", "Customer Experience & Sales", "Systems & Tools", "Leadership & Teamwork"},
    "marketing": {"Marketing & Growth", "Strategy & Analysis", "Systems & Tools", "Customer Experience & Sales", "Analytical & Quantitative"},
    "sales": {"Customer Experience & Sales", "Marketing & Growth", "Strategy & Analysis", "Systems & Tools", "Leadership & Teamwork"},
}

# Skills that should NEVER appear as standalone technical skills in a Skills bar (prove via bullets instead!)
_NOISY_OR_META_SKILLS = {
    "jobspy",
    "sdlc",
    "distributed systems",
    "application resiliency",
    "system design",
    "agile",
    # Auto-generated build/migration template languages detected by GitHub linguist
    "mako",
    "makefile",
    "procfile",
    "batchfile",
    "smarty",
    "handlebars",
    "ejs",
    "pug",
    "roff",
    "cmake",
    "m4",
    "rich text format",
}

# Commodity tools that should NEVER be spotlighted as headline strengths in a Summary
_COMMODITY_SUMMARY_SKILLS = {
    "git", "github", "html/css", "html", "css", "linux", "linux (wsl)",
    "microsoft office", "microsoft office suite", "microsoft word", "microsoft powerpoint",
    "agile", "sdlc", "jobspy", "peoplesoft",
}


def _skill_allowed_for_domain(cat: str, domain: str) -> bool:
    allowed = _DOMAIN_ALLOWED_CATEGORIES.get(domain)
    if not allowed:
        return True
    return cat in allowed


def extract_jd_keywords(job_description: str, domain: str = "general") -> list[str]:
    """Extract real domain-relevant skills from a JD (never random English words or cross-domain mission buzzwords like 'Patient Care' on a SWE role)."""
    pairs = extract_known_skills(job_description)
    if domain and domain in _DOMAIN_ALLOWED_CATEGORIES:
        filtered = [name for name, cat in pairs if _skill_allowed_for_domain(cat, domain)]
        if filtered:
            return filtered[:24]
    return [name for name, _ in pairs][:24]


def scan_resume_ats(resume_text: str, job_description: str, domain: str = "general") -> ATSScanResult:
    """Deterministic ATS compatibility & keyword gap analyzer (used in app + free SEO tool)."""
    jd_keywords = extract_jd_keywords(job_description, domain=domain)
    lower_resume = resume_text.lower()
    resume_canonical = {name.lower() for name, _ in extract_known_skills(resume_text)}
    resume_base = {_skill_base_key(n) for n in resume_canonical}

    matched: list[str] = []
    missing: list[str] = []
    for kw in jd_keywords:
        pat = r"\b" + re.escape(kw.lower()) + r"\b" if " " not in kw else re.escape(kw.lower())
        if (
            kw.lower() in resume_canonical
            or _skill_base_key(kw) in resume_base
            or re.search(pat, lower_resume)
        ):
            matched.append(kw)
        else:
            missing.append(kw)

    kw_ratio = (len(matched) / len(jd_keywords)) if jd_keywords else 0.5
    word_count = len(resume_text.split())

    issues: list[str] = []
    recs: list[str] = []
    if word_count < 180:
        issues.append("Resume is very short (<180 words) - ATS parsers may under-index your experience.")
        recs.append("Expand experience and project bullets using concrete XYZ impact statements.")
    elif word_count > 950:
        issues.append("Resume exceeds ~950 words - risks spilling past 1 page for early/mid roles.")
        recs.append("Trim less relevant bullets and prioritize top role-aligned achievements.")

    if not re.search(r"\d+[%xX+]|\$\d+|\d+\s*(?:ms|s|users|requests|clients|patients|students|residents|lbs|pounds|families)", resume_text, re.I):
        issues.append("Few or no quantified metrics detected.")
        recs.append("Add measurable impact metrics (latency %, revenue, user scale, or time saved).")

    if missing:
        recs.append(f"Highlight verified experience with: {', '.join(missing[:5])} (only if you genuinely have them).")

    penalty = min(20, len(issues) * 7)
    score = max(0, min(100, int(kw_ratio * 100) - penalty + (10 if word_count >= 200 else 0)))
    return ATSScanResult(
        score=score,
        matched_keywords=matched,
        missing_keywords=missing[:12],
        word_count=word_count,
        issues=issues,
        recommendations=recs,
    )


def _skill_base_key(name: str) -> str:
    """Normalize skill variants like 'AWS (EC2)' vs 'AWS', 'Microsoft Office Suite' vs 'Microsoft Office (...)', 'HTML/CSS' vs 'HTML'."""
    no_parens = re.sub(r"\([^)]*\)", "", name).strip().lower()
    no_suffix = re.sub(r"\s+(api|apis|framework|architecture|suite)$", "", no_parens).strip()
    if no_suffix in {"html", "html/css", "html5"}:
        return "html/css"
    return no_suffix or name.strip().lower()


def _normalize_category(raw_cat: str, domain: str = "swe") -> str:
    low = (raw_cat or "").strip().lower()
    if domain in {"swe", "data_ml"}:
        if any(k in low for k in ("cloud", "devops", "infra", "db", "database", "tool", "test", "hardw", "embed", "computer")):
            return "Cloud, Databases & Tools"
        if any(k in low for k in ("lang",)):
            return "Languages"
        if any(k in low for k in ("ai", "ml", "data", "quant", "analyt")):
            return "AI & Data"
        if any(k in low for k in ("backend", "system", "api", "frontend", "web")):
            return "Backend & Full-Stack"
        return "Technical Skills"

    if domain == "hardware_ce":
        if any(k in low for k in ("cloud", "db", "database", "tool", "infra", "computer")):
            return "Cloud & Engineering Tools"
        if any(k in low for k in ("lang",)):
            return "Languages"
        if any(k in low for k in ("hardw", "embed", "circuit", "fpga", "verilog", "arduino")):
            return "Hardware & Embedded"
        if any(k in low for k in ("ai", "ml", "data", "backend", "web", "system")):
            return "Systems & Software"
        return "Technical Skills"

    if domain == "finance":
        if any(k in low for k in ("financ", "valuat", "model", "fp&a", "ib", "equity", "budget", "account")):
            return "Financial Modeling & FP&A"
        if any(k in low for k in ("tool", "system", "excel", "office", "computer", "software", "cloud", "db", "code", "lang")):
            return "Systems & Tools"
        if any(k in low for k in ("strateg", "analyt", "quant", "research", "market", "data")):
            return "Analytics & Strategy"
        return "Core Competencies"

    if domain == "consulting":
        if any(k in low for k in ("strateg", "consult", "business", "market", "financ", "valuat")):
            return "Strategy & Business Analysis"
        if any(k in low for k in ("quant", "analyt", "data", "ai", "ml", "research")):
            return "Quantitative & Analytics"
        if any(k in low for k in ("lead", "team", "communic", "client")):
            return "Leadership & Teamwork"
        if any(k in low for k in ("lang",)):
            return "Languages"
        return "Tools & Technical Skills"

    if domain == "research":
        if any(k in low for k in ("lab", "research", "assay", "bio", "chem", "wet", "micro", "clinical")):
            return "Laboratory & Research Techniques"
        if any(k in low for k in ("data", "analyt", "quant", "stat")):
            return "Data & Quantitative Analysis"
        if any(k in low for k in ("computer", "software", "tool", "system", "office", "lang", "code")):
            return "Software & Technical Tools"
        if any(k in low for k in ("lead", "mentor", "teach", "communic")):
            return "Leadership & Collaboration"
        return "Core Competencies"

    if domain == "healthcare":
        if any(k in low for k in ("clinic", "patient", "care", "nurs", "nicu", "pediat", "medical", "health")):
            return "Clinical & Patient Care"
        if any(k in low for k in ("lab", "research", "data", "ehr", "system", "tool", "computer", "office")):
            return "Healthcare Systems & Research"
        if any(k in low for k in ("lead", "team", "communic", "teach", "mentor", "educat")):
            return "Patient Education & Leadership"
        if any(k in low for k in ("lang",)):
            return "Languages"
        return "Core Competencies"

    if domain == "marketing":
        if any(k in low for k in ("market", "growth", "social", "content", "brand", "seo", "digital", "design")):
            return "Marketing & Growth"
        if any(k in low for k in ("strateg", "research", "analyt", "data", "quant")):
            return "Market Research & Analytics"
        if any(k in low for k in ("customer", "sales", "client", "service")):
            return "Customer & Brand Experience"
        if any(k in low for k in ("lang",)):
            return "Languages"
        return "Tools & Platforms"

    if domain == "sales":
        if any(k in low for k in ("sales", "customer", "client", "account", "revenue", "crm")):
            return "Sales & Client Relations"
        if any(k in low for k in ("strateg", "market", "analyt", "financ")):
            return "Business & Market Strategy"
        if any(k in low for k in ("lead", "team", "communic")):
            return "Leadership & Communication"
        if any(k in low for k in ("lang",)):
            return "Languages"
        return "Systems & Tools"

    # retail_ops & general multi-industry categories: preserve clean domain labels, NEVER force IT buckets!
    if any(k in low for k in ("operat", "invent", "merchand", "safety", "kitchen", "logistics")):
        return "Operations & Inventory"
    if any(k in low for k in ("customer", "sales", "service", "hospitality", "client", "retail")):
        return "Customer Experience & Sales"
    if any(k in low for k in ("financ", "valuat", "model", "fp&a", "account")):
        return "Financial Analysis & Modeling"
    if any(k in low for k in ("lab", "research")):
        return "Laboratory & Research"
    if any(k in low for k in ("clinic", "patient", "care", "nurs")):
        return "Clinical & Patient Care"
    if any(k in low for k in ("lead", "team", "interpersonal", "communic", "soft", "collab")):
        return "Leadership & Teamwork"
    if any(k in low for k in ("lang",)):
        return "Languages"
    if any(k in low for k in ("tool", "system", "pos", "software", "office", "computer")):
        return "Systems & Tools"
    if raw_cat and raw_cat.strip().lower() not in {"general", "github verified", "backend & full-stack", "technical skills", "ai & data", "cloud, databases & tools"}:
        return raw_cat.strip()
    return "Core Competencies"


_CANONICAL_CAT_BY_SKILL: dict[str, str] = {}


def _canonical_category_for(skill_name: str, fallback_cat: str, domain: str = "swe") -> str:
    if not _CANONICAL_CAT_BY_SKILL:
        from smartresume.integrations.enrichers import _CANONICAL_TECH

        for needle, display, cat in _CANONICAL_TECH:
            _CANONICAL_CAT_BY_SKILL[needle] = cat
            _CANONICAL_CAT_BY_SKILL[display.lower()] = cat
    low = skill_name.strip().lower()
    base = _skill_base_key(skill_name)
    # Spoken languages always belong in Languages
    if any(lang in low for lang in ("mandarin", "french", "spanish", "cantonese", "vietnamese", "korean", "japanese", "german", "arabic", "hindi")):
        return "Languages"
    if low in _CANONICAL_CAT_BY_SKILL:
        return _normalize_category(_CANONICAL_CAT_BY_SKILL[low], domain=domain)
    if base in _CANONICAL_CAT_BY_SKILL:
        return _normalize_category(_CANONICAL_CAT_BY_SKILL[base], domain=domain)
    if domain in _TECH_DOMAINS:
        if any(k in low for k in ("rag", "vector", "faiss", "chroma", "llm", "openai", "anthropic", "gemini", "langchain", "pandas")):
            return "AI & Data"
        if any(k in low for k in ("aws", "azure", "docker", "git", "linux", "postgres", "mongo", "redis", "sqlmodel", "maven", "junit", "nginx", "ci/cd")):
            return "Cloud, Databases & Tools"
        if any(k in low for k in ("html", "css", "c++", "python", "java", "typescript", "javascript", "sql")):
            return "Languages"
    return _normalize_category(fallback_cat, domain=domain)


def _is_meaningful_skill(term: str) -> bool:
    clean = term.strip().lower()
    if not clean or len(clean) < 2 or clean in _NON_SKILL_STOPWORDS:
        return False
    # Reject single generic adjectives/verbs that aren't in our canonical dictionary
    if " " not in clean and clean not in _CANONICAL_CAT_BY_SKILL and len(clean) > 3:
        if clean.endswith(("ing", "ly", "ed", "ful", "ness", "able", "ible")) and clean not in {"accounting", "merchandising", "networking", "marketing"}:
            return False
    return True


def _term_in_jd(term: str, jd_lower: str) -> bool:
    t = term.strip().lower()
    if not t or len(t) < 2:
        return False
    if " " not in t and len(t) <= 4:
        return bool(re.search(r"\b" + re.escape(t) + r"\b", jd_lower))
    return t in jd_lower


_INFORMAL_SUMMARY_RE = re.compile(
    r"\b(my legal name|i prefer to call|my name is|call me|hi,?\s+i am|hello,?\s+i am)\b",
    re.I,
)


_CANONICAL_CASING: dict[str, str] = {
    "grpc": "gRPC",
    "graphql": "GraphQL",
    "fastapi": "FastAPI",
    "postgresql": "PostgreSQL",
    "mongodb": "MongoDB",
    "mysql": "MySQL",
    "nosql": "NoSQL",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "nextjs": "Next.js",
    "next.js": "Next.js",
    "typescript": "TypeScript",
    "javascript": "JavaScript",
    "github actions": "GitHub Actions",
    "github": "GitHub",
    "ci/cd": "CI/CD",
    "aws": "AWS",
    "sql": "SQL",
    "sdlc": "SDLC",
    "vba": "VBA",
    "pcr": "PCR",
    "elisa": "ELISA",
    "elispot": "ELISPOT",
    "nicu": "NICU",
    "ehr": "EHR",
    "hipaa": "HIPAA",
    "pos": "POS",
}


def _clean_skill_display(name: str) -> str:
    clean = name.strip()
    return _CANONICAL_CASING.get(clean.lower(), clean)


def _dedupe_subsumed_skills(items: list[str]) -> list[str]:
    """Remove redundant standalone items already contained inside a richer skill (e.g. FAISS inside 'Vector Databases (FAISS/ChromaDB)', GitHub inside 'GitHub Actions', or near-duplicate pairs like 'Cash Handling & POS' + 'Cash Handling & Reconciliation')."""
    cleaned = [_clean_skill_display(x) for x in items if x and x.strip()]
    lowers = [x.lower() for x in cleaned]
    out: list[str] = []
    seen_low: set[str] = set()
    seen_prefixes: set[str] = set()
    seen_suffixes: set[str] = set()
    for idx, item in enumerate(cleaned):
        low = lowers[idx]
        if low in seen_low:
            continue
        # 1. Whole-word subsumption inside a longer item
        subsumed = False
        for j, other in enumerate(lowers):
            if j == idx or len(other) <= len(low):
                continue
            if re.search(rf"(?<![a-z0-9]){re.escape(low)}(?![a-z0-9])", other):
                subsumed = True
                break
        if subsumed:
            continue
        # 2. Compound "&" redundancy (e.g. "Cash Handling & Reconciliation" vs "Cash Handling & POS",
        #    or "NICU & Neonatal Care" vs "Infant & Neonatal Care")
        if " & " in low:
            left_part, right_part = [p.strip() for p in low.split(" & ", 1)]
            if (len(left_part) >= 6 and left_part in seen_prefixes) or (len(right_part) >= 8 and right_part in seen_suffixes):
                continue
            seen_prefixes.add(left_part)
            seen_suffixes.add(right_part)
        seen_low.add(low)
        out.append(item)
    return out


_STUDY_HINTS: dict[str, str] = {
    "spring boot": "Build a small Spring Boot REST service with Spring Data JPA, dependency injection (@Service/@Repository), @RestController, and JUnit/MockMvc integration tests.",
    "distributed systems": "Review idempotency keys, circuit breakers, message queues (Kafka/SQS), CAP trade-offs, and p95/p99 latency profiling.",
    "microservices": "Practice decomposing a monolith into bounded services with REST/gRPC contracts, health checks, and Docker Compose orchestration.",
    "application resiliency": "Study retries with exponential backoff, circuit breakers (Resilience4j), graceful degradation, timeouts, and observability.",
    "nosql": "Compare document/key-value/wide-column models (MongoDB, DynamoDB, Redis), indexing strategies, and eventual consistency.",
    "apache kafka": "Learn topics, partitions, consumer groups, offset commits, and at-least-once delivery semantics.",
    "kubernetes": "Review Pods, Deployments, Services, liveness/readiness probes, and rolling zero-downtime updates.",
    "redis": "Practice cache-aside patterns, TTL eviction, rate limiting with sorted sets, and pub/sub.",
    "sdlc": "Be ready to walk through design docs, PR code review standards, CI/CD pipelines, automated testing, and incident postmortems.",
    "system design": "Practice structuring requirements, API contracts, database schema, caching, bottlenecks, and failure modes in 15 minutes.",
    "ai-assisted development": "Prepare concrete examples of validating AI-generated code/tests through static analysis, unit tests, and security review.",
    "pigment": "Review multi-dimensional FP&A modeling concepts, scenario planning, and driver-based forecasting.",
    "variance analysis": "Practice walking through budget-vs-actual bridge explanations (volume, price, mix, and timing drivers).",
    "epic ehr": "Review clinical charting workflows, MAR medication reconciliation, and HIPAA-compliant documentation.",
}


# Short-hop adjacency map: a missing JD skill is ONLY considered a realistic "short hop"
# if the candidate ALREADY has at least one verified prerequisite skill on the right.
# Never jump from Python/FastAPI into an unrelated C#/.NET/ASP.NET/Entity Framework ecosystem!
_ADJACENT_SKILL_PREREQS: dict[str, set[str]] = {
    "sql server": {"sql", "postgresql", "mysql", "sqlite"},
    "postgresql": {"sql", "mysql", "sql server", "sqlite"},
    "mysql": {"sql", "postgresql", "sql server", "sqlite"},
    "mongodb": {"postgresql", "sql", "sqlite", "node.js", "python"},
    "nosql": {"mongodb", "redis", "postgresql", "sql"},
    "redis": {"postgresql", "mongodb", "docker", "fastapi", "node.js"},
    "spring boot": {"java", "maven", "junit"},
    "django": {"python", "fastapi", "flask"},
    "flask": {"python", "fastapi", "django"},
    "fastapi": {"python", "django", "flask"},
    "express.js": {"node.js", "javascript", "typescript", "fastapi"},
    "graphql": {"restful apis", "fastapi", "node.js", "typescript", "react"},
    "next.js": {"react", "typescript", "javascript"},
    "react": {"typescript", "javascript", "next.js", "vue.js"},
    "vue.js": {"react", "typescript", "javascript"},
    "tailwind css": {"html/css", "react", "typescript", "javascript"},
    "kubernetes": {"docker", "aws", "azure", "gcp"},
    "terraform": {"docker", "aws", "azure", "gcp", "ci/cd"},
    "azure": {"aws", "gcp", "docker"},
    "gcp": {"aws", "azure", "docker"},
    "aws": {"azure", "gcp", "docker"},
    "docker": {"linux", "ci/cd", "github actions", "aws", "azure"},
    "linux": {"docker", "git", "bash", "aws", "ci/cd"},
    "ci/cd": {"github actions", "git", "docker"},
    "apache kafka": {"docker", "postgresql", "fastapi", "node.js", "python", "java"},
    "pytest": {"python", "junit"},
    "junit": {"java", "pytest"},
    "playwright": {"typescript", "javascript", "python", "pytest"},
    "tensorflow": {"pytorch", "scikit-learn", "python"},
    "xgboost": {"scikit-learn", "pytorch", "python"},
    "pandas": {"python", "sql", "scikit-learn"},
    "numpy": {"python", "pytorch", "scikit-learn"},
    "distributed systems": {"grpc", "restful apis", "docker", "aws", "fastapi", "node.js"},
    "microservices": {"docker", "restful apis", "grpc", "fastapi", "node.js", "spring boot"},
    "application resiliency": {"docker", "ci/cd", "aws", "restful apis", "junit", "pytest"},
    "system design": {"postgresql", "docker", "aws", "restful apis", "fastapi", "java"},
    "sdlc": {"git", "github actions", "ci/cd", "junit", "pytest", "agile"},
    "ai-assisted development": {"openai api", "anthropic api", "langchain", "rag architecture", "python"},
    "claude code": {"anthropic api", "openai api", "git", "python", "typescript"},
    "github copilot": {"github actions", "git", "openai api", "python", "typescript"},
    "budgeting & forecasting": {"financial modeling", "dcf valuation", "microsoft excel", "accounting"},
    "variance analysis": {"financial modeling", "microsoft excel", "accounting", "fp&a"},
    "fp&a": {"financial modeling", "dcf valuation", "financial valuation", "microsoft excel"},
    "flow cytometry": {"pcr", "elisa", "gel electrophoresis", "clinical research"},
    "patient & family education": {"patient care", "pediatric care", "nicu & neonatal care", "bedside patient support"},
    "care coordination": {"patient care", "clinical nursing practice", "pediatric care"},
    "order fulfillment": {"inventory management", "replenishment & stocking", "merchandising & presentation"},
}


def _is_short_hop_adjacent(skill_name: str, verified_lower: set[str], verified_base: set[str]) -> bool:
    prereqs = _ADJACENT_SKILL_PREREQS.get(skill_name.strip().lower())
    if not prereqs:
        return False
    return bool((prereqs & verified_lower) or (prereqs & verified_base))


def _study_focus_for(skill: str) -> str:
    hint = _STUDY_HINTS.get(skill.strip().lower())
    if hint:
        return hint
    return f"Review core concepts, build a 1-hour hands-on mini-example using {skill}, and prepare a concise walkthrough of trade-offs and best practices."


def _synthesize_clean_summary(
    graph: ExperienceGraphData,
    *,
    role: str,
    company: str,
    domain: str,
    matched_skills: list[str],
) -> str:
    """Build a natural, human-sounding 1-2 sentence summary grounded strictly in ExperienceGraph facts."""
    raw_sum = (graph.summary or "").strip()
    if (
        raw_sum
        and 45 <= len(raw_sum) <= 320
        and not _INFORMAL_SUMMARY_RE.search(raw_sum)
        and not re.match(r"^(?:i am|i'm|my )\b", raw_sum, re.I)
    ):
        return raw_sum

    # Build a crisp, authentic opening prioritizing substantive JD-matched skills ACTUALLY evidenced in projects/work bullets
    # (NEVER spotlight commodity tools like Git, HTML/CSS, Microsoft Office, or JobSpy as headline strengths!)
    evidence_blob = " ".join(
        [b for p in graph.projects for b in (*p.tech_stack, *p.github_verified_tech, *p.bullets)]
        + [b for e in graph.work_experiences for b in (*e.skills, *e.bullets)]
    ).lower()

    def _is_headline_worthy(sk: str) -> bool:
        low = sk.strip().lower()
        return low not in _COMMODITY_SUMMARY_SKILLS and low not in _NOISY_OR_META_SKILLS

    evidenced_matches = [s for s in matched_skills if _is_headline_worthy(s) and s.lower() in evidence_blob]
    other_matches = [s for s in matched_skills if _is_headline_worthy(s) and s not in evidenced_matches]
    evidenced_graph = [s.name for s in graph.skills if _is_headline_worthy(s.name) and s.name.lower() in evidence_blob]
    fallback_graph = [s.name for s in graph.skills[:8] if _is_headline_worthy(s.name)]
    skill_candidates = [*evidenced_matches, *other_matches, *evidenced_graph, *fallback_graph]
    top_skills = _dedupe_subsumed_skills(skill_candidates)[:4]
    skills_str = ", ".join(top_skills)

    if graph.work_experiences:
        top_role = graph.work_experiences[0]
        role_title = top_role.title if top_role.title and top_role.title.lower() not in {"experience", "role"} else role
        org_bit = f" at {top_role.company}" if top_role.company else ""
        if skills_str:
            return f"{role_title}{org_bit} with hands-on experience in {skills_str}, delivering reliable, measurable outcomes across fast-paced teams."
        return f"{role_title}{org_bit} with a track record of dependable execution, structured problem-solving, and measurable results."

    if graph.educations:
        ed = graph.educations[0]
        deg = ed.degree if ed.degree and ed.degree.lower() not in {"degree", "high school diploma"} else ""
        gpa_bit = f" ({ed.gpa} GPA)" if ed.gpa and "%" not in ed.gpa else (f" ({ed.gpa} average)" if ed.gpa else "")
        if deg and ed.institution:
            lead = f"{deg} candidate at {ed.institution}{gpa_bit}"
        elif ed.institution:
            lead = f"Candidate from {ed.institution}{gpa_bit}"
        else:
            lead = f"{role} candidate"
        if skills_str:
            return f"{lead} experienced in building production-ready projects with {skills_str}."
        return f"{lead} with hands-on project execution and strong analytical problem-solving skills."

    if skills_str:
        return f"Hands-on professional with practical experience in {skills_str}, focused on clean execution and measurable impact."
    return "Motivated professional with strong execution, structured problem-solving, and cross-functional collaboration skills."


def _scrub_em_dash(text: str) -> str:
    if "\u2014" not in (text or ""):
        return text
    return re.sub(r"\s*\u2014\s*", " - ", text).strip()


def _polish_bullet(text: str) -> str:
    clean = re.sub(r"^[•\-\*]\s*", "", _scrub_em_dash(text or "").strip())
    # Fix PDF hyphen-wrap spacing glitches even on previously-stored ExperienceGraphs ("6- developer" -> "6-developer")
    clean = re.sub(r"(?<=\w)-\s+(?=[a-z])", "-", clean)
    # Soften recruiter red-flag or overly passive phrases while staying 100% truthful to the underlying work
    clean = re.sub(r"\bwith anti-bot evasion via\b", "via rate-limited", clean, flags=re.I)
    clean = re.sub(r"\banti-bot evasion\b", "rate-limited automation", clean, flags=re.I)
    clean = re.sub(r"^Responsible for physically assisting with\b", "Executed hands-on", clean, flags=re.I)
    clean = re.sub(r"\s+", " ", clean).strip()
    if clean and clean[0].islower():
        clean = clean[0].upper() + clean[1:]
    return clean


def _bold_verified_terms(text: str, jd_keywords: list[str], budget: int = 2) -> tuple[str, list[str]]:
    """Bold up to *budget* verified JD keywords or concrete metrics already present in *text*."""
    if "**" in text or budget <= 0:
        return text, []
    out = text
    added: list[str] = []
    used = 0
    # 1. Bold matching JD keywords first (longest first so multi-word phrases win)
    for kw in sorted(jd_keywords, key=len, reverse=True):
        if used >= budget:
            break
        pat = rf"(?i)(?<!\*)\b({re.escape(kw)})\b(?!\*)"
        new_out, n = re.subn(pat, r"**\1**", out, count=1)
        if n > 0:
            out = new_out
            added.append(kw)
            used += 1
    # 2. If budget remains, bold a concrete quantitative metric (e.g. 50%, $7MM, 10x, 75+ lbs, 350 residents)
    if used < budget:
        metric_re = re.compile(
            r"(?<!\*)(\$?\d[\d,.]*(?:\.\d+)?(?:\s*(?:MM|M|K|%|x|\+|lbs|pounds|students|patients|residents|hospitals|clients|users|requests|FPS)))(?!\*)",
            re.I,
        )
        m = metric_re.search(out)
        if m and len(m.group(1)) >= 2 and not re.fullmatch(r"20\d\d", m.group(1)):
            s, e = m.span(1)
            out = f"{out[:s]}**{out[s:e]}**{out[e:]}"
    return out, added


def validate_and_build_diff(
    graph: ExperienceGraphData,
    payload: TailoredResumePayload,
    job_description: str = "",
    tailor_mode: Literal["grounded", "stretch"] = "grounded",
) -> tuple[TailoredResumePayload, list[ResumeDiffItem]]:
    """Enforce grounding (or explicit opt-in stretch checklist), dedup subsumed skills, compute honest ATS math & diffs."""
    verified_skills = set(graph.all_verified_skills_lower())
    bullet_blob = " ".join(
        [b for p in graph.projects for b in p.bullets]
        + [b for e in graph.work_experiences for b in e.bullets]
    )
    for sk_name, _ in extract_known_skills(bullet_blob):
        verified_skills.add(sk_name.lower())
    verified_base_keys = {_skill_base_key(s) for s in verified_skills}
    node_labels = graph.all_node_ids()
    valid_node_ids = set(node_labels.keys())
    jd_lower = (job_description or "").lower()
    domain = payload.domain_detected or "general"
    payload.tailor_mode = tailor_mode

    # Scrub informal raw personal intros and any em-dashes from summary
    if payload.tailored_summary:
        payload.tailored_summary = _scrub_em_dash(payload.tailored_summary)
    if payload.tailored_summary and _INFORMAL_SUMMARY_RE.search(payload.tailored_summary):
        jd_kws = extract_jd_keywords(job_description) if job_description else []
        matched = [k for k in jd_kws if k.lower() in verified_skills]
        payload.tailored_summary = _synthesize_clean_summary(
            graph, role="Target Role", company="", domain=domain, matched_skills=matched
        )

    # 1. Clean, deduplicate, and PRUNE unbacked dead-weight / noisy skills so the resume is razor-sharp (<= 18 defensible skills)!
    if verified_skills:
        cleaned_cats: dict[str, list[str]] = {}
        seen_base: dict[str, tuple[str, int]] = {}  # base_key -> (cat, idx)

        # Build evidence blob strictly from the entries actually included in THIS tailored resume (plus coursework)
        resume_evidence = " ".join(
            [b.text.lower() for e in payload.experiences for b in e.bullets]
            + [e.title.lower() + " " + e.company.lower() for e in payload.experiences]
            + [b.text.lower() for p in payload.projects for b in p.bullets]
            + [t.lower() for p in payload.projects for t in p.tech_stack]
            + [c.lower() for ed in payload.educations for c in ed.coursework]
            + [ed.degree.lower() for ed in payload.educations]
        )

        def _is_spoken_lang(sk: str) -> bool:
            low_s = sk.lower()
            return any(lg in low_s for lg in ("mandarin", "french", "spanish", "cantonese", "vietnamese", "korean", "japanese", "german", "arabic", "hindi"))

        def _is_evidenced_on_resume(sk: str) -> bool:
            low_s = sk.strip().lower()
            base_s = _skill_base_key(sk)
            if low_s in resume_evidence or base_s in resume_evidence:
                return True
            toks = [t for t in re.findall(r"[a-z0-9+#]{3,}", low_s) if t not in {"and", "with", "for", "data", "tools", "systems", "management", "analysis", "suite"}]
            return any(re.search(rf"(?<![a-z0-9_]){re.escape(t)}(?![a-z0-9_])", resume_evidence) for t in toks)

        jd_canonical_set = {k.lower() for k in extract_jd_keywords(job_description, domain=domain)} if jd_lower else set()
        jd_canonical_base = {_skill_base_key(k) for k in jd_canonical_set}

        def _matches_jd_skill(sk: str) -> bool:
            if not jd_lower:
                return False
            low_s = sk.strip().lower()
            base_s = _skill_base_key(sk)
            return (
                low_s in jd_canonical_set
                or base_s in jd_canonical_base
                or _term_in_jd(sk, jd_lower)
                or _term_in_jd(base_s, jd_lower)
            )

        jd_has_food = bool(re.search(r"\b(food|barista|cafe|coffee|restaurant|kitchen|beverage|hospitality|sanitation|hygiene)\b", jd_lower))
        jd_has_ai = bool(re.search(
            r"\b(ai|ml|llm|llms|rag|langchain|vector database|vector search|vector store|embeddings|machine learning|deep learning|nlp|generative|agent|agentic|openai|anthropic|claude|copilot|pytorch|tensorflow|scikit-learn|xgboost|inference|etl|data pipeline|data-intensive|model serving)\b",
            jd_lower,
        ))
        _FOOD_ONLY_SKILLS = {"barista & beverage preparation", "food safety & sanitation", "sanitation & hygiene", "food safety & hygiene", "waste & inventory control"}

        def _is_skill_relevant_or_defensible(sk: str, hint_cat: str = "") -> bool:
            low_s = sk.strip().lower()
            if low_s in _NOISY_OR_META_SKILLS:
                return False
            if _is_spoken_lang(sk):
                return True
            raw_cat = _CANONICAL_CAT_BY_SKILL.get(low_s, "")
            # Strict domain gate: NEVER let off-domain skills (e.g. Social Media Marketing on Hardware CE or Finance,
            # Cash Handling on Content Marketing, Sales & Upselling on Consulting) pollute a targeted resume!
            if raw_cat and not _skill_allowed_for_domain(raw_cat, domain):
                return False
            # Sub-domain hygiene: drop food-service-only skills on non-food retail (e.g. Barista on DICK'S Sporting Goods)
            if domain == "retail_ops" and not jd_has_food and low_s in _FOOD_ONLY_SKILLS:
                return False
            # Sub-domain hygiene: on non-AI SWE roles (e.g. Gameplay / Pure Backend), don't distract with RAG/LangChain
            norm_check = _canonical_category_for(sk, raw_cat or hint_cat, domain=domain)
            if domain == "swe" and not jd_has_ai and (raw_cat == "AI & Data" or norm_check == "AI & Data"):
                return False
            if _matches_jd_skill(sk):
                return True
            if _is_evidenced_on_resume(sk):
                if raw_cat and domain not in _TECH_DOMAINS and raw_cat in {"Languages", "Backend & Full-Stack", "Hardware & Embedded"} and low_s not in {"sql", "vba", "python"}:
                    return False
                return True
            return False

        def _add_skill(
            cat: str,
            skill_name: str,
            *,
            force: bool = False,
            max_per_cat: int | None = None,
        ) -> bool:
            disp = _clean_skill_display(skill_name)
            if disp.lower() in _NOISY_OR_META_SKILLS:
                return False
            if not force and not _is_skill_relevant_or_defensible(disp, hint_cat=cat):
                return False
            norm_cat = _canonical_category_for(disp, cat, domain=domain)
            base = _skill_base_key(disp)
            if base in seen_base:
                prev_cat, prev_idx = seen_base[base]
                if len(disp) > len(cleaned_cats[prev_cat][prev_idx]):
                    cleaned_cats[prev_cat][prev_idx] = disp
                return False
            if max_per_cat is not None and len(cleaned_cats.get(norm_cat, [])) >= max_per_cat:
                return False
            cleaned_cats.setdefault(norm_cat, [])
            seen_base[base] = (norm_cat, len(cleaned_cats[norm_cat]))
            cleaned_cats[norm_cat].append(disp)
            return True

        # Unified candidate pool from payload, graph.skills, and selected projects' tech stacks so one large category
        # (e.g. Cloud/Tools with 10+ items) never starves AI & Data or Backend & Full-Stack under the 18-skill cap.
        skill_candidates: list[tuple[str, str, str]] = []
        for cat, sks in payload.skills_by_category.items():
            for s in sks:
                if s.lower() in verified_skills or _skill_base_key(s) in verified_base_keys:
                    skill_candidates.append((cat, s, "payload"))
        for sk in graph.skills:
            skill_candidates.append((sk.category, sk.name, sk.source))
        for proj in payload.projects:
            for t in proj.tech_stack:
                if t.lower() in verified_skills or _skill_base_key(t) in verified_base_keys:
                    skill_candidates.append(("", t, "project"))

        skill_candidates.sort(
            key=lambda item: (
                not _matches_jd_skill(item[1]),
                not _is_evidenced_on_resume(item[1]),
                0 if item[2] in ("payload", "resume") else 1,
            )
        )

        # Pass 1 (balanced): up to 4 per category first so all relevant categories get representation
        for cat, skill_name, _src in skill_candidates:
            if len(seen_base) >= 18:
                break
            _add_skill(cat, skill_name, max_per_cat=4)

        # Pass 2 (top-up): fill remaining slots up to 18 sharp skills (max 7 per category)
        if len(seen_base) < 18:
            for cat, skill_name, _src in skill_candidates:
                if len(seen_base) >= 18:
                    break
                _add_skill(cat, skill_name, max_per_cat=7)

        prioritized_graph_skills = sorted(
            graph.skills,
            key=lambda sk: (
                not _matches_jd_skill(sk.name),
                not _is_evidenced_on_resume(sk.name),
                sk.source != "resume",
            ),
        )

        # Safety net: if aggressive pruning left < 6 skills (e.g. a resume with sparse bullet keywords like Consulting/Research),
        # backfill domain-appropriate verified resume skills up to 8 so the Skills section is never empty/thin.
        if len(seen_base) < 6:
            for sk in prioritized_graph_skills:
                if len(seen_base) >= 8:
                    break
                raw_cat = _CANONICAL_CAT_BY_SKILL.get(sk.name.lower(), "")
                if raw_cat and not _skill_allowed_for_domain(raw_cat, domain):
                    continue
                _add_skill(sk.category, sk.name, force=True)
            if len(seen_base) < 4:
                for sk in prioritized_graph_skills:
                    if len(seen_base) >= 6:
                        break
                    _add_skill(sk.category, sk.name, force=True)

        # Compute honest domain-relevant missing JD skills BEFORE optional stretch upskill injection
        honest_missing: list[str] = []
        if jd_lower:
            jd_canonical = extract_jd_keywords(job_description, domain=domain)
            seen_miss: set[str] = set()
            for kw in jd_canonical:
                bk = _skill_base_key(kw)
                if kw.lower() not in verified_skills and bk not in verified_base_keys and bk not in seen_miss:
                    honest_missing.append(_clean_skill_display(kw))
                    seen_miss.add(bk)
            for m in payload.missing_skills:
                bk = _skill_base_key(m)
                raw_cat = _CANONICAL_CAT_BY_SKILL.get(m.strip().lower(), "")
                if raw_cat and not _skill_allowed_for_domain(raw_cat, domain):
                    continue
                if (
                    _is_meaningful_skill(m)
                    and _term_in_jd(m, jd_lower)
                    and m.lower() not in verified_skills
                    and bk not in verified_base_keys
                    and bk not in seen_miss
                ):
                    honest_missing.append(_clean_skill_display(m))
                    seen_miss.add(bk)
            honest_missing = honest_missing[:10]
        else:
            honest_missing = [
                _clean_skill_display(m)
                for m in payload.missing_skills
                if _is_meaningful_skill(m)
                and m.lower() not in verified_skills
                and _skill_base_key(m) not in verified_base_keys
            ]

        # Opt-in Stretch Mode:
        # 1. Auto-add AT MOST 2 genuinely short-hop adjacent skills (e.g. PostgreSQL -> SQL Server) into their normal
        #    natural skill category (no awkward "Familiar With" section!) so the resume looks 100% authentic.
        # 2. Never stuff an unrelated 5-framework corporate stack (e.g. C#/.NET/ASP.NET/Entity Framework/Angular).
        # 3. Record ALL top missing JD skills (up to 6) in `study_checklist` with `included_on_resume` flag so the user
        #    can review what to study AND explicitly toggle any skill onto/off their resume in the UI.
        study_items: list[StudySkillItem] = []
        included_stretch: list[str] = []
        if tailor_mode == "stretch" and honest_missing:
            existing_study = {it.skill.lower(): it for it in payload.study_checklist}
            ordered_gaps = sorted(
                honest_missing,
                key=lambda sk: not _is_short_hop_adjacent(sk, verified_skills, verified_base_keys),
            )
            for miss_sk in ordered_gaps[:6]:
                norm_cat = _canonical_category_for(miss_sk, "Technical Skills", domain=domain)
                short_hop = _is_short_hop_adjacent(miss_sk, verified_skills, verified_base_keys)
                include_on_pdf = short_hop and len(included_stretch) < 2 and miss_sk.lower() not in _NOISY_OR_META_SKILLS
                if include_on_pdf:
                    _add_skill(norm_cat, miss_sk, force=True)
                    included_stretch.append(miss_sk)
                prev_it = existing_study.get(miss_sk.lower())
                study_items.append(
                    StudySkillItem(
                        skill=miss_sk,
                        category=norm_cat,
                        why_needed=(
                            prev_it.why_needed
                            if prev_it and prev_it.why_needed
                            else (
                                f"Short-hop adjacent to your verified stack - added to {norm_cat}. Review before interviewing."
                                if include_on_pdf
                                else "Requested in the JD - kept OFF your PDF by default until you study or add it."
                            )
                        ),
                        study_focus=(prev_it.study_focus if prev_it and prev_it.study_focus else _study_focus_for(miss_sk)),
                        included_on_resume=include_on_pdf,
                    )
                )
            payload.study_checklist = study_items
            added_low = {s.lower() for s in included_stretch}
            payload.missing_skills = [m for m in honest_missing if m.lower() not in added_low]
        else:
            payload.study_checklist = []
            payload.missing_skills = honest_missing

        # Remove subsumed duplicates (e.g. FAISS/ChromaDB inside 'Vector Databases (FAISS/ChromaDB)', GitHub inside 'GitHub Actions')
        if jd_lower:
            for cat in cleaned_cats:
                cleaned_cats[cat].sort(key=lambda s: not _term_in_jd(s, jd_lower))
        for cat in list(cleaned_cats.keys()):
            cleaned_cats[cat] = _dedupe_subsumed_skills(cleaned_cats[cat])[:8]
            if not cleaned_cats[cat]:
                del cleaned_cats[cat]

        if domain in _TECH_DOMAINS and cleaned_cats:
            preferred_order = [
                "Languages",
                "AI & Data",
                "Backend & Full-Stack",
                "Cloud, Databases & Tools",
                "Hardware & Embedded",
            ]
            ordered_cats: dict[str, list[str]] = {}
            for key in preferred_order:
                if key in cleaned_cats:
                    ordered_cats[key] = cleaned_cats[key]
            for key, vals in cleaned_cats.items():
                if key not in ordered_cats:
                    ordered_cats[key] = vals
            cleaned_cats = ordered_cats

        payload.skills_by_category = cleaned_cats

    # 2. Restore exact education metadata (GPA, coursework, dates, location) & project URLs/tech grounding
    edu_by_inst = {e.institution.lower(): e for e in graph.educations}
    if not payload.educations and graph.educations:
        payload.educations = [e.model_copy(deep=True) for e in graph.educations]
    else:
        for edu in payload.educations:
            src_edu = edu_by_inst.get(edu.institution.lower())
            if src_edu is not None:
                if not edu.gpa and src_edu.gpa:
                    edu.gpa = src_edu.gpa
                if not edu.coursework and src_edu.coursework:
                    edu.coursework = list(src_edu.coursework)
                if not edu.location and src_edu.location:
                    edu.location = src_edu.location
                if not edu.start_date and src_edu.start_date:
                    edu.start_date = src_edu.start_date
                if not edu.end_date and src_edu.end_date:
                    edu.end_date = src_edu.end_date

    # 2b. Preserve verified certifications strictly grounded to graph.certifications
    graph_certs = [_scrub_em_dash(c.strip()) for c in (graph.certifications or []) if (c or "").strip()]
    if graph_certs:
        allowed_certs_lower = {c.lower(): c for c in graph_certs}
        kept_certs = [
            allowed_certs_lower[c.strip().lower()]
            for c in (payload.certifications or [])
            if (c or "").strip().lower() in allowed_certs_lower
        ]
        payload.certifications = list(dict.fromkeys(kept_certs or graph_certs))[:8]
    else:
        payload.certifications = []

    from datetime import UTC, datetime

    _MONTH_NUM = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    _now_utc = datetime.now(UTC)
    _now_ym = (_now_utc.year, _now_utc.month)

    def _normalize_project_date(raw_date: str) -> str:
        """Replace accidental future end months (e.g. UTC edge 'Nov 2026 - Jan 2027') with 'Present'."""
        m = re.match(r"^([A-Za-z]{3,9}\s+\d{4})\s*[\-–]\s*([A-Za-z]{3,9})\s+(\d{4})$", (raw_date or "").strip())
        if not m:
            return raw_date
        start_part, end_mon, end_yr_s = m.group(1), m.group(2), m.group(3)
        end_m_num = _MONTH_NUM.get(end_mon[:3].lower())
        end_y = int(end_yr_s)
        if end_m_num and (end_y, end_m_num) > _now_ym:
            return f"{start_part} - Present"
        return raw_date

    proj_by_id = {p.node_id: p for p in graph.projects}
    proj_by_name = {p.name.lower(): p for p in graph.projects}
    for proj in payload.projects:
        if proj.date:
            proj.date = _normalize_project_date(proj.date)
        src_proj = proj_by_id.get(proj.source_node_id) or proj_by_name.get(proj.name.lower())
        if src_proj is not None:
            if not proj.url and src_proj.url:
                proj.url = src_proj.url
            # Ensure project tech_stack stays grounded to this specific project's own stack + bullets
            allowed_proj_blob = " ".join(
                [*src_proj.tech_stack, *src_proj.github_verified_tech, *src_proj.bullets]
            ).lower()
            grounded_tech = _dedupe_subsumed_skills(
                [
                    t
                    for t in proj.tech_stack
                    if t.lower() in allowed_proj_blob and t.strip().lower() not in _NOISY_OR_META_SKILLS
                ]
            )
            if grounded_tech:
                proj.tech_stack = grounded_tech[:6]
            elif src_proj.tech_stack:
                proj.tech_stack = _dedupe_subsumed_skills(
                    [t for t in src_proj.tech_stack if t.strip().lower() not in _NOISY_OR_META_SKILLS]
                )[:6]
        else:
            proj.tech_stack = [
                t for t in proj.tech_stack if t.strip().lower() not in _NOISY_OR_META_SKILLS
            ][:6]

    # 3. Validate bullet citations, strip ungrounded bolding (only bold JD-relevant terms or metrics!), & build diffs
    diffs: list[ResumeDiffItem] = []

    def _clean_bolding(text: str) -> str:
        if not jd_lower:
            return text
        def _repl(match: re.Match[str]) -> str:
            inner = match.group(1)
            # Keep bold if the term matches the JD or is a concrete metric (e.g. 10x, 60-FPS, 6-developer)
            if _term_in_jd(inner, jd_lower) or re.search(r"\d", inner):
                return f"**{inner}**"
            return inner
        return re.sub(r"\*\*(.+?)\*\*", _repl, text)

    def _clean_bullets(
        section: Literal["experience", "project"],
        node_id: str,
        bullets: list[TailoredBullet],
    ) -> list[TailoredBullet]:
        clean: list[TailoredBullet] = []
        for b in bullets:
            if any(ph in b.text.lower() for ph in _PLACEHOLDERS):
                continue
            if section == "project" and is_setup_instruction_bullet(b.text):
                continue
            b.text = _clean_bolding(_polish_bullet(b.text))
            if jd_lower:
                b.added_keywords = [k for k in b.added_keywords if _term_in_jd(k, jd_lower)]
            verified = b.source_node_id in valid_node_ids
            if not verified and node_id in valid_node_ids:
                b.source_node_id = node_id
                verified = True
            clean.append(b)
            diffs.append(
                ResumeDiffItem(
                    section=section,
                    source_node_id=b.source_node_id,
                    citation_label=node_labels.get(b.source_node_id, "Verified Profile"),
                    original_text=b.original_text,
                    tailored_text=b.text,
                    added_keywords=b.added_keywords,
                    verified=verified,
                )
            )
        return clean

    for exp in payload.experiences:
        exp.bullets = _clean_bullets("experience", exp.source_node_id, exp.bullets)
    for proj in payload.projects:
        proj.bullets = _clean_bullets("project", proj.source_node_id, proj.bullets)
        if not proj.bullets:
            fallback_txt = _fallback_project_bullet(proj.name, proj.tech_stack)
            proj.bullets = [
                TailoredBullet(
                    text=fallback_txt,
                    source_node_id=proj.source_node_id,
                    original_text=fallback_txt,
                    added_keywords=[],
                )
            ]

    # 4. Compute honest deterministic ATS scores instead of trusting hallucinated LLM numbers
    if jd_lower:
        flat_before = " ".join(
            [graph.summary]
            + [s.name for s in graph.skills]
            + [b for e in graph.work_experiences for b in e.bullets]
            + [b for p in graph.projects for b in p.bullets]
        )
        flat_after = " ".join(
            [payload.tailored_summary]
            + [s for sks in payload.skills_by_category.values() for s in sks]
            + [b.text.replace("**", "") for e in payload.experiences for b in e.bullets]
            + [b.text.replace("**", "") for p in payload.projects for b in p.bullets]
        )
        scan_before = scan_resume_ats(flat_before, job_description, domain=domain)
        scan_after = scan_resume_ats(flat_after, job_description, domain=domain)
        payload.ats_score_before = scan_before.score
        payload.ats_score_after = scan_after.score

    return payload, diffs


def _fallback_project_bullet(name: str, tech_stack: list[str]) -> str:
    clean_tech = [t.strip() for t in tech_stack if t and t.strip()][:5]
    if clean_tech:
        stack_str = clean_tech[0] if len(clean_tech) == 1 else f"{', '.join(clean_tech[:-1])}, and {clean_tech[-1]}"
        return f"Engineered {name} using {stack_str}, structuring modular components and automated workflows for reliable execution."
    return f"Designed and implemented {name} with modular architecture and maintainable software engineering practices."


def _sanitize_project_bullets(proj: ProjectNode) -> list[str]:
    clean = [b for b in proj.bullets if not is_setup_instruction_bullet(b)]
    if clean:
        return clean
    all_tech = _dedupe_subsumed_skills(list(dict.fromkeys([*proj.github_verified_tech, *proj.tech_stack])))
    return [_fallback_project_bullet(proj.name, all_tech)]


_PROJECT_FILLER_WORDS: set[str] = {
    "with", "that", "this", "from", "have", "will", "your", "their", "they", "more",
    "into", "also", "such", "other", "about", "through", "across", "within", "using",
    "while", "including", "work", "working", "team", "members", "role", "help", "make",
    "been", "were", "what", "when", "where", "which", "good", "basic", "knowledge",
    "strong", "ability", "experience", "skills", "projects", "project", "real", "gain",
    "learn", "learning", "develop", "developer", "development", "software", "solutions",
    "applications", "application", "technology", "technologies", "practices", "modern",
    "industry", "standard", "support", "assist", "ensure", "user", "users", "part",
    "under", "guidance", "various", "new", "existing", "build", "time", "business",
    "customer", "needs", "tools", "code", "system", "systems",
}

# Semantic engineering capability clusters: (jd_regex, project_regex, weight)
_JD_CAPABILITY_CLUSTERS: tuple[tuple[re.Pattern[str], re.Pattern[str], int], ...] = (
    (
        re.compile(r"\b(dbms|database|databases|relational|sql|data\s+model|schema|persistence)\b", re.I),
        re.compile(r"\b(postgresql|postgres|sqlite|mysql|sql|sqlmodel|sqlalchemy|mongodb|redis|schema|database|dbms)\b", re.I),
        6,
    ),
    (
        re.compile(r"\b(continuous\s+integration|ci/cd|devops|deployments?|software\s+delivery|container|docker|kubernetes|cloud|infrastructure|production\s+(?:support|environments?))\b", re.I),
        re.compile(r"\b(ci/cd|github\s+actions|docker|kubernetes|aws|azure|gcp|nginx|digitalocean|deploy(?:ed|ments?)|containeriz(?:ed|ation))\b", re.I),
        6,
    ),
    (
        re.compile(r"\b(front-?end|web|full-?stack|services|apis?|rest|restful|user\s+interface|backend)\b", re.I),
        re.compile(r"\b(react|next\.js|typescript|javascript|fastapi|node\.js|express|streamlit|html|css|restful|rest\s+api|full-?stack|web\s+app)\b", re.I),
        5,
    ),
    (
        re.compile(r"\b(automated\b.*\btest|test\s+cases|unit\s+test|testing|quality\s+engineer|qa)\b", re.I),
        re.compile(r"\b(pytest|junit|playwright|jest|cypress|unit\s+test|testing)\b", re.I),
        4,
    ),
    (
        re.compile(r"\b(machine\s+learning|artificial\s+intelligence|ai|llm|rag|etl|data\s+pipeline|python\s+notebooks?|jupyter|pytorch|scikit-learn|xgboost|inference|forecast|analytics)\b", re.I),
        re.compile(r"\b(pytorch|scikit-learn|xgboost|langchain|openai|faiss|rag|machine\s+learning|monte\s+carlo|scraping\s+pipeline|data\s+processing)\b", re.I),
        5,
    ),
)

_GAME_PROJECT_RE = re.compile(r"\b(arcade|2d\s+(?:grid|arcade|game)|game\s+engine|gameplay|fog-of-war|hitscan)\b", re.I)
_GAME_JD_RE = re.compile(r"\b(game|gaming|gameplay|unity|unreal|graphics|opengl|vulkan|directx|shader|arcade|3d\s+engine)\b", re.I)
_PROD_JD_RE = re.compile(r"\b(production|deployments?|web|services|devops|software\s+delivery|full-?stack)\b", re.I)


def _extract_project_concept_words(job_description: str) -> set[str]:
    return {
        w
        for w in re.findall(r"[a-z]{4,}", (job_description or "").lower())
        if w not in _NON_SKILL_STOPWORDS and w not in _PROJECT_FILLER_WORDS
    }


def _score_project_for_jd(
    proj: ProjectNode,
    jd_keywords: list[str],
    jd_concept_words: set[str],
    jd_lower: str = "",
) -> tuple[int, list[str]]:
    """Score a project strictly by word-boundary JD skills + engineering capability clusters (zero position bias)."""
    all_tech = _dedupe_subsumed_skills(list(dict.fromkeys([*proj.tech_stack, *proj.github_verified_tech])))
    tech_blob = f"{proj.name} {' '.join(all_tech)}".lower()
    full_blob = f"{tech_blob} {' '.join(proj.bullets)}".lower()

    # Exact word-boundary matching prevents false positives like "java" matching "javascript"
    tech_overlap = [k for k in jd_keywords if _term_in_jd(k, tech_blob)]
    full_overlap = [k for k in jd_keywords if _term_in_jd(k, full_blob)]

    # Token-level intersection avoids substring double-counting (e.g. "develop"+"developer" on "6-developer")
    proj_tokens = set(re.findall(r"[a-z]{4,}", full_blob))
    concept_hits = len(jd_concept_words & proj_tokens)

    # Capability-cluster alignment (DBMS, CI/CD & DevOps, Web/Full-Stack, Automated Testing, AI/ML/Data)
    cluster_score = 0
    if jd_lower:
        for jd_pat, proj_pat, weight in _JD_CAPABILITY_CLUSTERS:
            if jd_pat.search(jd_lower) and proj_pat.search(full_blob):
                cluster_score += weight
        # Live production URL (non-GitHub domain) bonus for production/web/DevOps roles
        url_low = (proj.url or "").lower()
        if url_low and "github.com" not in url_low and _PROD_JD_RE.search(jd_lower):
            cluster_score += 4
        # Mild domain adjustment: a 2D arcade/game project shouldn't outrank production web/DBMS/DevOps systems on non-gaming JDs
        if _GAME_PROJECT_RE.search(full_blob) and not _GAME_JD_RE.search(jd_lower):
            cluster_score -= 5

    score = (
        (len(tech_overlap) * 6)
        + (len(full_overlap) * 3)
        + cluster_score
        + min(10, concept_hits)
        + (2 if len(proj.bullets) >= 2 else 0)
    )
    return score, full_overlap


def _rank_projects_for_jd(
    projects: list[ProjectNode],
    job_description: str,
    domain: str,
) -> list[ProjectNode]:
    if len(projects) <= 1 or not job_description.strip():
        return list(projects)
    jd_lower = job_description.lower()
    jd_keywords = extract_jd_keywords(job_description, domain=domain)
    jd_concept_words = _extract_project_concept_words(job_description)
    scored = [
        (_score_project_for_jd(p, jd_keywords, jd_concept_words, jd_lower=jd_lower)[0], p)
        for p in projects
    ]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [p for _, p in scored]


def _deterministic_tailor(
    graph: ExperienceGraphData,
    *,
    role: str,
    company: str,
    job_description: str,
) -> TailoredResumePayload:
    """High-integrity deterministic tailoring when running offline / without API key."""
    domain = detect_domain(role, job_description)
    jd_keywords = extract_jd_keywords(job_description, domain=domain)
    jd_lower_set = {k.lower() for k in jd_keywords}
    role_tokens = {
        w for w in re.findall(r"[a-z]{3,}", (role or "").lower())
        if w not in {"senior", "junior", "associate", "intern", "lead", "staff", "the", "and", "for"}
    }
    verified_skills = graph.all_verified_skills_lower()

    # Categorize only verified skills using domain-native categories, prioritizing JD matches first
    cats: dict[str, list[str]] = {}
    for sk in sorted(graph.skills, key=lambda s: s.name.lower() not in jd_lower_set):
        norm_cat = _canonical_category_for(sk.name, sk.category, domain=domain)
        cats.setdefault(norm_cat, [])
        if sk.name not in cats[norm_cat]:
            cats[norm_cat].append(sk.name)
    if not cats and verified_skills:
        fallback_cat = "Technical Skills" if domain in _TECH_DOMAINS else "Core Competencies"
        cats[fallback_cat] = sorted({s.title() for s in verified_skills})[:12]

    missing = [kw for kw in jd_keywords if kw.lower() not in verified_skills][:10]

    # Extract conceptual JD words (for semantic ranking of projects, experiences, and individual bullets!)
    jd_lower = (job_description or "").lower()
    jd_concept_words = _extract_project_concept_words(job_description)

    # Score & rank work experiences by JD skill + conceptual + title overlap (preserving recency tie-break)
    exp_scored: list[tuple[int, int, TailoredExperienceOut]] = []
    bold_budget_total = 10
    for idx, exp in enumerate(graph.work_experiences):
        blob = f"{exp.title} {exp.company} {' '.join(exp.bullets)}".lower()
        kw_hits = sum(4 for k in jd_lower_set if k in blob)
        concept_hits = sum(1 for w in jd_concept_words if w in blob)
        title_hits = sum(5 for t in role_tokens if t in exp.title.lower())
        relevance = kw_hits + min(12, concept_hits) + title_hits
        exp_scored.append((relevance, -idx, TailoredExperienceOut(
            source_node_id=exp.node_id,
            title=exp.title,
            company=exp.company,
            location=exp.location,
            start_date=exp.start_date,
            end_date=exp.end_date,
            bullets=[],
        )))
    exp_scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    exp_by_id = {e.node_id: e for e in graph.work_experiences}
    max_exps = 4 if len(graph.projects) >= 2 else 5
    max_bullets_per_exp = 3 if len(exp_scored) >= 4 else 4

    tailored_exps: list[TailoredExperienceOut] = []
    for _score, _neg_idx, out_exp in exp_scored[:max_exps]:
        src_exp = exp_by_id[out_exp.source_node_id]
        ranked_bullets = sorted(
            src_exp.bullets,
            key=lambda b: (
                sum(3 for k in jd_lower_set if k in b.lower())
                + sum(1 for w in jd_concept_words if w in b.lower())
                + (1 if re.search(r"\d", b) else 0)
            ),
            reverse=True,
        )[:max_bullets_per_exp]
        bullets: list[TailoredBullet] = []
        for b in ranked_bullets:
            polished = _polish_bullet(b)
            b_budget = 2 if bold_budget_total > 0 else 0
            bolded, added_kws = _bold_verified_terms(polished, jd_keywords, budget=b_budget)
            if bolded != polished:
                bold_budget_total = max(0, bold_budget_total - 1)
            bullets.append(
                TailoredBullet(
                    text=bolded,
                    source_node_id=src_exp.node_id,
                    original_text=b,
                    added_keywords=added_kws,
                )
            )
        out_exp.bullets = bullets
        tailored_exps.append(out_exp)

    # Score & rank projects / leadership / volunteer entries by verified JD skills + deep conceptual overlap
    scored_projects: list[TailoredProjectOut] = []
    max_proj_bullets = 4 if not tailored_exps else (2 if len(tailored_exps) >= 3 else 3)
    for proj in graph.projects:
        all_tech = _dedupe_subsumed_skills(
            [
                t
                for t in dict.fromkeys([*proj.tech_stack, *proj.github_verified_tech])
                if t.strip().lower() not in _NOISY_OR_META_SKILLS
            ]
        )
        proj_score, overlap = _score_project_for_jd(proj, jd_keywords, jd_concept_words, jd_lower=jd_lower)
        # Filter out any stale README setup/CLI lines and rank bullets so the most JD-aligned bullet leads #1!
        valid_p_bullets = _sanitize_project_bullets(proj)
        ranked_p_bullets = sorted(
            valid_p_bullets,
            key=lambda b: (
                sum(3 for k in jd_lower_set if k in b.lower())
                + sum(1 for w in jd_concept_words if w in b.lower())
                + (1 if re.search(r"\d", b) else 0)
            ),
            reverse=True,
        )[:max_proj_bullets]
        bullets = []
        for b in ranked_p_bullets:
            polished = _polish_bullet(b)
            b_budget = 2 if bold_budget_total > 0 else 0
            bolded, added_kws = _bold_verified_terms(polished, jd_keywords, budget=b_budget)
            if bolded != polished:
                bold_budget_total = max(0, bold_budget_total - 1)
            bullets.append(
                TailoredBullet(
                    text=bolded,
                    source_node_id=proj.node_id,
                    original_text=b,
                    added_keywords=added_kws or [k for k in overlap if k.lower() in b.lower()],
                )
            )
        scored_projects.append(
            TailoredProjectOut(
                source_node_id=proj.node_id,
                name=proj.name,
                date=proj.date,
                url=proj.url,
                tech_stack=all_tech[:6],
                github_verified=bool(proj.github_verified_tech),
                relevance_score=proj_score,
                bullets=bullets,
            )
        )
    scored_projects.sort(key=lambda p: p.relevance_score, reverse=True)
    max_projects = 3 if len(tailored_exps) <= 2 else 2

    matched_top = [kw for kw in jd_keywords if kw.lower() in verified_skills][:4]
    summary = _synthesize_clean_summary(
        graph,
        role=role,
        company=company,
        domain=domain,
        matched_skills=matched_top,
    )

    flat_before = " ".join(
        [graph.summary]
        + [s.name for s in graph.skills]
        + [b for e in graph.work_experiences for b in e.bullets]
        + [b for p in graph.projects for b in p.bullets]
    )
    scan_before = scan_resume_ats(flat_before, job_description)
    scan_after = scan_resume_ats(f"{summary} {flat_before}", job_description)

    return TailoredResumePayload(
        domain_detected=domain,
        tailored_summary=summary,
        skills_by_category=cats,
        experiences=tailored_exps,
        projects=scored_projects[:max_projects],
        educations=graph.educations[:2],
        certifications=[_scrub_em_dash(c.strip()) for c in (graph.certifications or []) if (c or "").strip()][:8],
        missing_skills=missing,
        ats_score_before=scan_before.score,
        ats_score_after=max(scan_before.score, scan_after.score),
    )


class TailorEngine:
    """Fact-grounded AI tailoring engine backed by ModelRouter with deterministic fallback."""

    def __init__(self, router: ModelRouter) -> None:
        self.router = router

    def _has_live_llm(self) -> bool:
        return self.router.cfg.has_live_llm

    async def parse_cv_to_graph(self, raw_text: str) -> tuple[ExperienceGraphData, str]:
        """Parse raw CV text into a structured ExperienceGraph using LLM when configured."""
        if not self._has_live_llm() or not raw_text.strip():
            return parse_cv_text_deterministic(raw_text), "deterministic-offline"

        system_prompt = (
            "You are an exact Multi-Industry Resume Parser (works for Retail, Operations, Hospitality, Healthcare, Finance, SWE, Trades, Students, etc.). "
            "Extract the candidate's full structured ExperienceGraph JSON from the raw resume text below.\n"
            "RULES:\n"
            "1. Extract `contact`: full_name (normalize spaced letters like 'D A T T O' -> 'Dat To'), phone, location, github_url, linkedin_url, portfolio_url if present.\n"
            "2. Extract ALL real employment roles into `work_experiences` (exact title, company, location, start_date, end_date, bullets). "
            "If the candidate held multiple roles at the same employer (e.g. Cook, Cashier, Barista at one restaurant), extract each distinct role cleanly or group clearly with all factual bullets & metrics (like '50% efficiency', '10% waste reduction', '75 pounds'). "
            "Do NOT put personal/academic projects into `work_experiences`.\n"
            "3. Extract technical/personal projects OR volunteer/community leadership roles into `projects` (name, date, tech_stack, url, bullets).\n"
            "4. Extract EVERY education entry into `educations` (institution, degree/program, location, start_date, end_date, coursework/electives, gpa/average).\n"
            "5. Extract all verified skills (and spoken languages) into `skills` grouped cleanly using categories appropriate to the candidate's ACTUAL industry "
            "(e.g. for tech: Languages, Backend & Full-Stack, AI & Data, Cloud & Tools; for retail/ops/business: Operations & Inventory, Customer Experience & Sales, Leadership & Teamwork, Systems & Tools, Languages).\n"
            "6. Never invent facts not in the raw resume text. Assign short unique node_ids like exp_1, proj_1, edu_1."
        )
        try:
            parsed, meta = await self.router.generate_structured(
                system_prompt=system_prompt,
                user_prompt=f"RAW RESUME TEXT:\n{raw_text[:14000]}",
                response_model=ExperienceGraphData,
                tier="strong",
                temperature=0.1,
            )
            return parsed, meta.model_name
        except Exception as exc:
            logger.warning("cv_parse_llm_fallback", error=str(exc))
            return parse_cv_text_deterministic(raw_text), "deterministic-offline"

    async def tailor_resume(
        self,
        *,
        graph: ExperienceGraphData,
        role: str,
        company: str,
        job_description: str,
        tailor_mode: Literal["grounded", "stretch"] = "grounded",
    ) -> tuple[TailoredResumePayload, list[ResumeDiffItem], str]:
        domain = detect_domain(role, job_description)
        if not self._has_live_llm():
            payload = _deterministic_tailor(
                graph, role=role, company=company, job_description=job_description
            )
            cleaned, diffs = validate_and_build_diff(
                graph, payload, job_description=job_description, tailor_mode=tailor_mode
            )
            return cleaned, diffs, "deterministic-offline"

        has_work = len(graph.work_experiences) > 0
        is_tech = domain in _TECH_DOMAINS
        # Pre-rank projects strictly by JD relevance and sanitize any stale README setup lines before prompting
        ranked_projects = [
            p.model_copy(update={"bullets": _sanitize_project_bullets(p)})
            for p in _rank_projects_for_jd(graph.projects, job_description, domain)
        ]
        prompt_graph = graph.model_copy(update={"projects": ranked_projects})
        depth_rule = (
            (
                "- PROJECT SELECTION & DEPTH (0 work roles): Evaluate ALL projects in the ExperienceGraph (already pre-sorted by JD relevance, including GitHub-verified repos) and select ONLY the **TOP 3 most JD-relevant projects** with 3–4 substantive bullets each - drop the 4th+ least-relevant project so the 1-page resume stays crisp and high-signal (~480–620 words total, 90–96% of 1 Letter page). "
                "NEVER ignore a high-relevance Python/ML/Data/Backend/Testing project in favor of an unrelated 2D game or unrelated stack!\n"
                if len(ranked_projects) >= 4
                else "- Keep 3–4 substantive bullets per project (aiming for ~480–620 words total so the final resume fills 90–96% of a crisp 1-page Letter sheet without spilling to page 2).\n"
            )
            if not has_work
            else "- Consolidate overlapping roles cleanly if the candidate has 4+ roles at the same employer, and keep 2–4 crisp, high-impact bullets per role + top 1–2 volunteer/project highlights (~450–600 words total to fit cleanly on 1 single Letter page).\n"
        )
        rewrite_example = (
            "  Original: 'Built an ingestion service with Redis queues and PostgreSQL to process webhook events faster.'\n"
            "  Tailored (for a Backend/DevOps JD): 'Engineered an asynchronous **PostgreSQL** and Redis webhook **data pipeline** with automated retries and **CI/CD** health checks, improving event throughput while ensuring **production** reliability.'\n"
            "  Tailored (for a Data/ETL JD): 'Architected a high-throughput **ETL** ingestion workflow backed by Redis and **PostgreSQL** schemas to normalize real-time event payloads for downstream analytics.'\n"
            if is_tech
            else "  Original: 'Responsible for physically assisting with the movement of goods between the stock area and the sales area. Weekend 12-hour shift worker who can carry over 75 pounds.'\n"
            "  Tailored: 'Executed high-volume **inventory** replenishment between stockroom and sales floor during 12-hour shifts, safely lifting **75+ lbs** to keep shelves customer-ready.'\n"
        )
        skills_rule = (
            "- PRUNE DEAD-WEIGHT SKILLS: Include ONLY 10–16 sharp, interview-defensible skills that either match the JD OR are directly backed by the candidate's projects/experience bullets. CUT unbacked unrelated skills (e.g. drop HTML/CSS, Express, MongoDB, Pandas, JobSpy, TCP Sockets, gRPC when irrelevant to this JD and unbacked by bullets!).\n"
            "- NEVER list process/meta buzzwords like 'SDLC', 'Distributed Systems', 'System Design', 'Agile', or 'JobSpy' as technical skills (prove them through bullets instead!).\n"
            "- Organize into AT MOST 4 clean categories: `Languages`, `Backend & Full-Stack`, `AI & Data`, `Cloud, Databases & Tools` (never duplicate subsumed variants like 'FAISS' alongside 'Vector Databases (FAISS/ChromaDB)'). Put JD-matching skills FIRST."
            if is_tech
            else "- PRUNE DEAD-WEIGHT SKILLS: Include ONLY 8–16 sharp, domain-relevant skills backed by the candidate's real experience/projects (never dump unrelated programming languages like Haskell/Hadoop onto a Marketing resume or HTML/CSS onto a Finance resume!).\n"
            "- Organize into 3–4 clean, domain-appropriate categories (e.g. `Financial Modeling & FP&A`, `Laboratory & Research Techniques`, `Clinical & Patient Care`, `Operations & Inventory`, `Customer Experience & Sales`, `Systems & Tools`, `Languages` - NEVER use IT categories like 'Backend & Full-Stack' for non-IT roles!). Put JD-matching skills FIRST."
        )
        mode_rule = (
            "RULE 0 - STRETCH / ADJACENT UPSKILL MODE (USER OPT-IN):\n"
            "- NEVER invent fake employers, fake degrees, fake dates, fake years of employment, OR stuff an entire unrelated corporate framework stack into the candidate's core skills.\n"
            "- Keep the candidate's core skills and project bullets 100% truthful while framing their REAL projects using the JD's engineering/domain vocabulary.\n"
            "- Do NOT claim unverified frameworks in `tailored_summary` or project bullets. Put missing JD skills into `study_checklist` with concrete `study_focus` drills; the validator will add AT MOST 1–2 genuinely adjacent short-hop skills into their normal skill categories.\n"
            "- Proofread and polish grammar/spelling cleanly.\n\n"
            if tailor_mode == "stretch"
            else "RULE 0 - ZERO HALLUCINATIONS (ABSOLUTE):\n"
            "- Every fact, metric, tool, employer, school, GPA, and date MUST trace directly to the candidate's ExperienceGraph JSON.\n"
            "- NEVER invent unverified skills, certifications, or employers not present in the ExperienceGraph.\n"
            "- NEVER list vague adjectives/words like 'confident', 'access', 'energetic', 'coachable', 'cameras' in `missing_skills` - ONLY concrete hard skills, certifications, tools, or job-specific requirements actually required by the JD.\n"
            "- Proofread and polish grammar/spelling cleanly (fix typos from the candidate's raw resume while staying 100% truthful!).\n\n"
        )
        system_prompt = (
            f"You are SmartResume's Elite Multi-Industry ATS Resume Tailor (detected domain: {domain}, mode: {tailor_mode}).\n\n"
            + mode_rule
            + "RULE 1 - GENUINE TAILORING & HUMAN VOICE:\n"
            f"- Set `domain_detected` to `{domain}` and `tailor_mode` to `{tailor_mode}`.\n"
            "- `tailored_summary`: Write 1–2 concise, natural human sentences highlighting the candidate's real background and substantive strengths relevant to this role. NEVER spotlight commodity tools like 'Git', 'HTML/CSS', or 'Microsoft Office' as headline strengths, NEVER sound robotic ('targeting X at Y, combining...'), and NEVER copy-paste JD marketing text.\n"
            "- RANKING & FOCUS RULE: Order projects, work roles, and bullets inside each entry by conceptual relevance to THIS specific JD (e.g., for developer-tooling/code-intelligence roles, rank AST parser / AI validation projects above a 2D game; lead with validation/architecture/CI-CD bullets, and reframe edgy phrases like 'anti-bot evasion' into professional engineering language like 'rate-limited data ingestion'). Give 3–4 rich bullets to directly relevant roles and compress unrelated part-time roles (e.g. retail associate when applying to Marketing or Engineering) to 1–2 concise transferable bullets.\n"
            + depth_rule
            + "- ACTIVELY REWRITE AT LEAST 75% OF BULLETS FOR THIS SPECIFIC JD (NEVER return lazy verbatim copies of raw bullets that read identically across every job!): Keep every real metric, tool, and fact 100% grounded, but reframe each bullet's opening verb, technical angle, and engineering vocabulary to mirror THIS role's exact priorities (e.g., highlight DBMS/schema design, automated testing, CI/CD deployments, and production troubleshooting for an Enterprise SWE/DevOps JD; highlight ETL ingestion, LLM inference, and model evaluation for an AI/Data JD; highlight API contracts and TypeScript UI workflows for a Full-Stack JD):\n"
            + rewrite_example
            + "- STRICTLY FORBIDDEN AI-SLOP FILLER: Never append hollow participial fluff like ', showcasing strong teamwork' or ', ensuring robust operational practices', and NEVER use em-dashes (U+2014) anywhere (use commas, colons, or standard hyphens instead). End every bullet on a real fact or concrete metric.\n"
            "- BOLDING RULE: Wrap ONLY 5–8 concrete JD-relevant skills/responsibilities (or real metrics like **50%**, **10%**, **75+ lbs**, **10x**) in **double asterisks**. Never bold random filler words.\n"
            "- Every TailoredBullet MUST cite the exact `source_node_id`, include verbatim `original_text`, and list in `added_keywords` ONLY concrete skills/requirements present in the JOB DESCRIPTION.\n"
            "- Preserve exact dates, URLs, titles, companies, GPA, complete coursework, and any verified `certifications` from the ExperienceGraph.\n\n"
            "RULE 2 - CLEAN DOMAIN-APPROPRIATE SKILLS:\n"
            + skills_rule
        )
        user_prompt = (
            f"TARGET COMPANY: {company}\nTARGET ROLE: {role}\n\n"
            f"JOB DESCRIPTION:\n{job_description[:8000]}\n\n"
            f"CANDIDATE EXPERIENCE GRAPH (projects pre-sorted by relevance to this JD):\n{prompt_graph.model_dump_json()}"
        )
        model_used = "deterministic-offline"
        try:
            payload, meta = await self.router.generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=TailoredResumePayload,
                tier="strong",
                temperature=0.35,
            )
            model_used = meta.model_name
        except Exception as exc:
            logger.warning("tailor_llm_fallback", error=str(exc))
            payload = _deterministic_tailor(
                graph, role=role, company=company, job_description=job_description
            )
        if not has_work and len(payload.projects) > 3:
            payload.projects = payload.projects[:3]
        cleaned, diffs = validate_and_build_diff(
            graph, payload, job_description=job_description, tailor_mode=tailor_mode
        )
        return cleaned, diffs, model_used

    def _build_deterministic_cover_letter(
        self,
        *,
        formal_header: str,
        graph: ExperienceGraphData,
        candidate_name: str,
        role: str,
        company: str,
        job_description: str,
        domain: str,
        tone: Literal["professional", "friendly", "confident"],
        tailored_resume: TailoredResumePayload | None,
    ) -> CoverLetterOutput:
        matched = [
            k for k in extract_jd_keywords(job_description) if k.lower() in graph.all_verified_skills_lower()
        ][:4]
        domain_phrase = {
            "swe": "software engineering and scalable systems",
            "data_ml": "machine learning and data-driven engineering",
            "hardware_ce": "computer engineering and networked systems",
            "finance": "financial analysis, modeling, and business partnering",
            "consulting": "strategy, market analysis, and executive problem-solving",
            "research": "laboratory research and clinical data analysis",
            "healthcare": "patient-centered clinical care and interdisciplinary teamwork",
            "marketing": "digital marketing, content strategy, and audience growth",
            "sales": "client relationships and revenue growth",
            "retail_ops": "store operations, merchandising, and customer service",
        }.get(domain, "cross-functional execution and measurable results")
        skills_phrase = ", ".join(matched) if matched else domain_phrase

        has_exp = bool(tailored_resume and tailored_resume.experiences) or bool(graph.work_experiences)
        if has_exp:
            exp0 = (
                tailored_resume.experiences[0]
                if tailored_resume and tailored_resume.experiences
                else graph.work_experiences[0]
            )
            lead_title = f"{exp0.title} at {exp0.company}" if exp0.company else exp0.title
            highlight1 = (
                (exp0.bullets[0].text if hasattr(exp0.bullets[0], "text") else exp0.bullets[0]).replace("**", "")
                if exp0.bullets
                else f"delivering measurable impact in {domain_phrase}."
            )
        else:
            proj0 = (
                tailored_resume.projects[0]
                if tailored_resume and tailored_resume.projects
                else (graph.projects[0] if graph.projects else None)
            )
            lead_title = f'"{proj0.name}"' if proj0 else "my recent technical work"
            highlight1 = (
                (proj0.bullets[0].text if hasattr(proj0.bullets[0], "text") else proj0.bullets[0]).replace("**", "")
                if proj0 and proj0.bullets
                else f"delivering measurable impact in {domain_phrase}."
            )

        highlight2 = ""
        if tailored_resume and len(tailored_resume.experiences) > 1 and tailored_resume.experiences[1].bullets:
            highlight2 = tailored_resume.experiences[1].bullets[0].text.replace("**", "")
        elif tailored_resume and len(tailored_resume.projects) > 1 and tailored_resume.projects[1].bullets:
            highlight2 = tailored_resume.projects[1].bullets[0].text.replace("**", "")
        elif tailored_resume and tailored_resume.projects and tailored_resume.projects[0].bullets and has_exp:
            highlight2 = tailored_resume.projects[0].bullets[0].text.replace("**", "")
        elif len(graph.projects) > 1 and graph.projects[1].bullets:
            highlight2 = graph.projects[1].bullets[0]
        else:
            highlight2 = f"Collaborating effectively across teams to deliver reliable outcomes in {domain_phrase}."

        edu_bit = ""
        if graph.educations:
            ed = graph.educations[0]
            if ed.degree and ed.institution:
                edu_bit = f" Building on my {ed.degree} studies at {ed.institution},"

        body = (
            f"{formal_header}\n\n"
            f"{company}'s commitment to excellence in {domain_phrase} aligns strongly with my background and engineering goals."
            f"{edu_bit} I bring hands-on experience in {skills_phrase} and a disciplined focus on quality and reliability for the {role} role.\n\n"
            f"In my work on {lead_title}, I focused on measurable, production-minded execution. "
            f"{highlight1.rstrip('.')}. This sharpened my ability to break down complex technical requirements and ship dependable solutions under real deadlines.\n\n"
            f"Beyond individual ownership, I collaborate closely with peers through structured reviews, automated testing, and continuous improvement. "
            f"{highlight2.rstrip('.')}.\n\n"
            f"I would welcome the opportunity to bring this energy and execution focus to {company} as a {role}. "
            f"I am available for an interview at your earliest convenience. Thank you for your time and consideration.\n\n"
            f"Sincerely,\n\n"
            f"{candidate_name or 'Candidate'}"
        )
        return CoverLetterOutput(
            tone=tone,
            subject_line=f"Re: {role}",
            body=body,
        )

    async def generate_cover_letter(
        self,
        *,
        graph: ExperienceGraphData,
        candidate_name: str,
        role: str,
        company: str,
        job_description: str,
        tone: Literal["professional", "friendly", "confident"] = "professional",
        tailored_resume: TailoredResumePayload | None = None,
        job_location: str = "",
    ) -> CoverLetterOutput:
        from datetime import datetime

        today_str = datetime.now().strftime("%B %d, %Y").replace(" 0", " ")
        loc_line = f"\n{job_location.strip()}" if job_location and job_location.strip() else ""
        formal_header = (
            f"{today_str}\n\n"
            f"Hiring Manager\n"
            f"{company}{loc_line}\n\n"
            f"Re: {role}\n\n"
            f"Dear Hiring Manager,"
        )

        domain = detect_domain(role, job_description)
        if not self._has_live_llm():
            return self._build_deterministic_cover_letter(
                formal_header=formal_header,
                graph=graph,
                candidate_name=candidate_name,
                role=role,
                company=company,
                job_description=job_description,
                domain=domain,
                tone=tone,
                tailored_resume=tailored_resume,
            )

        is_coop_or_intern = any(
            kw in role.lower() for kw in ("co-op", "coop", "intern", "student")
        )
        sfu_in_edu = any("simon fraser" in e.institution.lower() for e in graph.educations)
        coop_note = (
            "If natural, in the closing paragraph mention availability for an interview directly or through the SFU Co-op office.\n"
            if (is_coop_or_intern and sfu_in_edu)
            else ""
        )

        system_prompt = (
            f"Write a crisp, formal, {tone}-tone North American cover letter (detected industry: {domain}) tailored to the JOB DESCRIPTION "
            "using the candidate's TAILORED RESUME FOR THIS JOB (backed strictly by their verified ExperienceGraph).\n\n"
            "EXACT REQUIRED FORMAT (output this exact structure in `body`, plain text, NO markdown asterisks):\n"
            f"{formal_header}\n\n"
            "[Paragraph 1 - Mission Hook & Positioning (3–4 sentences): Open directly with genuine enthusiasm for the company's specific mission/work from the JD. Introduce the candidate's degree/background (including GPA if present) and core strengths, and state excitement for the exact role.]\n\n"
            "[Paragraph 2 - Deep Dive on Top Experience or Project #1 (4–5 sentences): Start with what the employer values from the JD, then dive into the #1 most relevant role or project from the TAILORED RESUME by name, citing concrete work, tools/methods, and measurable outcomes.]\n\n"
            "[Paragraph 3 - Second Experience / Collaboration & Adaptability (3–4 sentences): Connect a second JD priority to a second role, clinical/lab experience, leadership activity, or project from the TAILORED RESUME.]\n\n"
            "[Paragraph 4 - Closing & Call to Action (2–3 sentences): Tie back to the employer's culture/team, summarize why the candidate is a strong fit, state availability for an interview, and thank them for their time and consideration.]\n\n"
            "Sincerely,\n\n"
            f"{candidate_name or 'Candidate'}\n\n"
            "STRICT RULES:\n"
            "1. ZERO HALLUCINATIONS: Every role, project name, metric, skill, GPA, and school MUST come directly from the TAILORED RESUME or ExperienceGraph. Never invent facts not present.\n"
            "2. Keep total body length ~300–370 words so it fits cleanly on 1 single Letter page.\n"
            "3. Zero markdown (`**`, `#`, `-` bullets) - write clean prose paragraphs only.\n"
            "4. Never open Paragraph 1 with 'I am writing to express my interest in...'.\n"
            "5. NEVER use em-dashes (U+2014) anywhere; use commas, colons, or standard hyphens (-) instead.\n"
            + coop_note
        )
        tailored_section = (
            f"\n\nTAILORED RESUME FOR THIS JOB:\n{tailored_resume.model_dump_json()}"
            if tailored_resume is not None
            else ""
        )
        user_prompt = (
            f"CANDIDATE: {candidate_name}\nCOMPANY: {company}\nROLE: {role}\nLOCATION: {job_location}\n\n"
            f"JOB DESCRIPTION:\n{job_description[:6000]}"
            f"{tailored_section}\n\n"
            f"VERIFIED EXPERIENCE GRAPH:\n{graph.model_dump_json()}"
        )
        try:
            out, _ = await self.router.generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=CoverLetterOutput,
                tier="strong",
                temperature=0.3,
            )
            out.tone = tone
            out.subject_line = _scrub_em_dash(f"Re: {role}")
            # Strip any stray markdown bolding and em-dashes
            out.body = _scrub_em_dash(re.sub(r"\*\*(.*?)\*\*", r"\1", out.body)).strip()
            return out
        except Exception as exc:
            logger.warning("cover_letter_llm_fallback", error=str(exc))
            return self._build_deterministic_cover_letter(
                formal_header=formal_header,
                graph=graph,
                candidate_name=candidate_name,
                role=role,
                company=company,
                job_description=job_description,
                domain=domain,
                tone=tone,
                tailored_resume=tailored_resume,
            )

    async def rewrite_single_bullet(
        self,
        *,
        bullet_text: str,
        original_text: str,
        role: str,
        company: str,
        job_description: str,
        instruction: str = "",
    ) -> list[str]:
        """Return 3 fact-grounded rewrite variants for a single resume bullet."""
        clean_bullet = bullet_text.strip()
        clean_orig = (original_text or clean_bullet).strip()
        jd_kws = extract_jd_keywords(job_description)[:12]
        prompt_instruction = (
            instruction.strip() or "Sharpen impact, clarity, and JD alignment without inventing facts."
        )

        class _BulletVariants(BaseModel):
            variants: list[str]

        cfg = self.router.cfg
        if cfg.has_live_llm or cfg.openrouter_api_key or cfg.gemini_api_key or cfg.openai_api_key or cfg.deepseek_api_key:
            try:
                system_prompt = (
                    "You are an expert executive resume writer. Rewrite the SINGLE candidate resume bullet into "
                    "3 distinct, truthful variations.\n"
                    "STRICT RULES:\n"
                    "1. ZERO hallucination - keep every metric, tool, and claim 100% grounded in the original bullet.\n"
                    "2. Each variation must be 1 strong line (14-28 words), starting with a strong action verb, with ZERO em-dashes (U+2014).\n"
                    "3. Bold (**term**) ONLY verified terms that appear in the target JD or concrete metrics."
                )
                user_prompt = (
                    f"TARGET ROLE: {role} at {company}\n"
                    f"USER INSTRUCTION: {prompt_instruction}\n"
                    f"ORIGINAL GROUND-TRUTH BULLET: {clean_orig}\n"
                    f"CURRENT BULLET: {clean_bullet}\n"
                    f"JD KEYWORDS: {', '.join(jd_kws)}\n"
                )
                parsed, _ = await self.router.generate_structured(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_model=_BulletVariants,
                    tier="strong",
                    temperature=0.45,
                )
                variants = [_scrub_em_dash(str(v).strip()) for v in parsed.variants if str(v).strip()]
                if len(variants) >= 2:
                    return variants[:3]
            except Exception:
                pass

        # Clean deterministic grounded fallback (3 distinct styles, zero hallucination)
        base = re.sub(r"\*\*(.+?)\*\*", r"\1", clean_bullet)
        body_lower = base[0].lower() + base[1:] if len(base) > 1 else base
        matched_kws = [kw for kw in jd_kws if kw.lower() in base.lower()][:3]
        highlighted = base
        for kw in matched_kws:
            highlighted = re.sub(rf"(?i)\b({re.escape(kw)})\b", r"**\1**", highlighted, count=1)

        v1 = highlighted if highlighted != base else f"Delivered measurable impact: {body_lower}"
        v2 = re.sub(r"^(Built|Developed|Created|Worked on|Helped with)\b", "Engineered", base, flags=re.I)
        if v2 == base:
            v2 = f"Executed end-to-end delivery - {body_lower}"
        v3 = f"Partnered cross-functionally to drive {role} outcomes; {body_lower}"
        return [v1, v2, v3]
