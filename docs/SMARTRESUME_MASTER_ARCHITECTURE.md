# SmartResume (`smartresume.dev`) — Clean-Slate Master Architecture & Greenfield Blueprint

**Product:** **SmartResume** — A transparent, fact-grounded, agent-native AI career automation SaaS engineered from scratch to outperform AIApply (`aiapply.co`) on trust, matching precision, resume quality, candidate ownership, and system architecture.  
**Strategy:** **Fresh Greenfield Build** — carry forward only the battle-tested *ideas & guardrails* learned from TitanSwarm, and drop every legacy bottleneck (Streamlit, SQLite hacks, PyTorch/FAISS container bloat, per-user duplicate scraping, DB BLOBs, and fragile markdown regexes).

---

## 1. Ruthless Audit: What We DROP from TitanSwarm -> What Better Option Replaces It

| # | Legacy TitanSwarm Component (DROP) | Why It Bottlenecks a SaaS Product | Clean-Slate **SmartResume** Choice |
| :--- | :--- | :--- | :--- |
| 1 | **Streamlit UI (`src/ui/`) + JS `document.cookie` Auth** | Cannot serve SEO pages, free tools, instant `<60s` onboarding, live split-pane resume editor, or real `HttpOnly` cookies; destroys event loops on every interaction. | **Next.js 15 (App Router, TypeScript) + Tailwind CSS v4 + shadcn/ui** + **FastAPI** API with true `HttpOnly` JWT/Session cookies + **Google & GitHub OAuth2**. |
| 2 | **SQLite + Manual `PRAGMA` / Table-Rebuild Migrations** | Brittle raw-SQL startup patches, zero rollback history, write-lock contention, no vector search, no Row-Level Security (RLS). | **PostgreSQL 16 + `pgvector` + SQLAlchemy 2.0 Async + Alembic** (clean greenfield `0001_initial_schema.py` + PostgreSQL RLS tenant policies). |
| 3 | **PyTorch + Local `MiniLM` + In-Memory CPU FAISS + Temp-File Ledger** | Bloats Docker images (~2.5 GB), slows cold starts, writes temp files per request, cannot share vector indexes across horizontal workers. | **`pgvector` (HNSW index inside Postgres)** + **API Embeddings** (`gemini-embedding-001` or `text-embedding-3-small`) — pennies per 1M tokens, ~250 MB API image, sub-10ms SQL+vector hybrid queries across all replicas. |
| 4 | **Fragile Markdown Ledger (`ledger.md`) + Regex Parsing** | Relies on `## Imported Resume:` / `## GitHub Projects:` string splitting, hardcoded SWE/SFU hints; breaks for non-tech roles (PM, Finance, Design, Sales). | **Structured `ExperienceGraph` (PostgreSQL JSONB + normalized child tables)** parsed once from CV/LinkedIn/GitHub + user-editable in UI -> **Domain-Adaptive Tailoring** with **Node-ID Grounding Citations** (every bullet cites the exact verified fact ID). |
| 5 | **Per-User Duplicated `jobs(id, user_id)` + `while True: sleep` Daemon** | Re-scrapes and stores the same job N times for N users; no retry policy, backpressure, or dead-letter queue; crashes lose state. | **Global Shared `global_jobs` Catalog** + **Redis + ARQ Distributed Workers** + **Direct ATS API Collectors** (Greenhouse, Lever, Ashby, SmartRecruiters) + JobSpy fallback + Ghost-Job Liveness Verifier. |
| 6 | **DB `LargeBinary` PDF BLOBs + Local `output/` Folder** | Bloats Postgres RAM/backups and prevents stateless horizontal scaling. | **Cloudflare R2 (S3-compatible, zero egress fees)** for uploaded CVs, tailored PDFs/DOCX, and Auto-Apply confirmation screenshots. Postgres stores only `r2_key` + checksum. |
| 7 | **Threaded `BrowserManager` Singleton Hack** | Only existed because Streamlit kept killing asyncio loops; fragile under multi-worker concurrency. | **Dedicated Async Render & Automation Workers** on native asyncio event loops: Playwright Chromium strictly for WYSIWYG HTML->PDF & Tier-2 ATS automation, plus `python-docx` for native DOCX export. |
| 8 | **Single God-Class `JobRepository` ABC** | Mixes auth, jobs, profiles, ledgers, tailored PDFs, and daemon targets into one monolithic class. | **Domain-Scoped Repositories + Service Layer** (`AuthService`, `JobCatalogService`, `MatchingService`, `TailorService`, `AnswerLibraryService`, `ApplyService`, `InboxService`, `BillingService`, `InterviewService`) with `AsyncSession` Unit-of-Work. |
| 9 | **Raw SDK Fallback Loops + Scattered `os.getenv()`** | Hard to route cheap vs. frontier models per task or track per-user LLM cost; inconsistent config loading. | **Typed `ModelRouter` (LiteLLM or clean multi-provider gateway)** routing Gemini Flash / GPT-4o-mini / Claude per task with structured Pydantic output, fallback cascade, and **per-user token/cost metering**. |
| 10 | **Synchronous `urllib.request` Enrichers + Plain Logging** | Blocks event loops; impossible to debug distributed worker pipelines. | **Async `httpx` (timeouts + retries)** + **`structlog` (JSON logs)** + **Sentry & OpenTelemetry** tracing. |

### What Concepts We KEEP from TitanSwarm (Our Real Moat)
1. **Zero-Hallucination Fact Grounding:** Every tailored bullet must trace back to a verified `ExperienceGraph` node (enforced by prompt + post-generation grounding validator).
2. **GitHub & Portfolio Ground-Truth Verification:** Cross-checking project tech stacks against real repo code/READMEs (upgraded to async `httpx` + GitHub GraphQL/REST).
3. **1-Page Auto-Fit ATS PDF Rendering:** Automatic letter-page scaling so generated resumes never spill awkwardly onto 2 lines on page 2.
4. **Domain-Boundary Relevance Scoring:** Strict separation so irrelevant projects never pollute a targeted resume (generalized across all industries, not just SWE).

---

## 2. How SmartResume Decisively Beats AIApply

| Dimension | AIApply (`aiapply.co`) | **SmartResume (`smartresume.dev`)** |
| :--- | :--- | :--- |
| **Pricing & Conversion** | `/pricing` redirects behind a **46-step marathon quiz**; stacked subscriptions (`$68–$128+/mo`); marketing "guarantee" contradicted by strict no-refund ToS. | **Transparent public `/pricing`**, unified all-in tiers (`$0` / `$19` / `$49`), **Instant-Value `<60s` Onboarding** (drop CV -> see live scored matches + real resume diff *before* signing up), **automatic `+1` credit refund** on failed/expired submissions. |
| **Matching Precision** | Spray-and-pray bots burn credits on wrong salaries, locations, or closed jobs. | **Deterministic Hard-Filter Gate** (salary floor, granular US/CA/EU visa matrix, remote/timezone, company blocklist, excluded titles, live URL freshness check) **before** `pgvector` semantic scoring + transparent **`✓ / ✗` Match Evidence Card**. |
| **Resume Quality & Trust** | Generic AI-slop rewrites; opaque changes; users don't know what was sent. | **Verified ExperienceGraph + Side-by-Side Diff Viewer** showing exact changes with clickable evidence badges (`Verified via GitHub`), multi-template live editor (`LaTeX`, `Harvard`, `Modern`, `Classic`), PDF/DOCX/TXT + `/r/{slug}` hosted links. |
| **Auto-Apply & Lockouts** | Cloud bots silently create Workday/Greenhouse accounts that lock candidates out of OAs/assessments. | **3-Tier Hybrid Engine:** (1) Direct ATS APIs (Greenhouse/Lever/Ashby), (2) Paced Playwright runner with **R2 submission proof screenshots**, (3) Clean `NEEDS_USER_ACTION` handoff to our **Chrome Extension** for Workday/CAPTCHA/LinkedIn (zero wasted credits, zero lockouts). |
| **Reply Inbox & Data Ownership** | Cancelled accounts report losing dashboard tracking history & generated files. | **Dedicated Smart Reply Inbox (`*@mail.smartresume.dev`)** that **immediately forwards every email & verification code** to the user's real email while AI classifies replies (`Interview`, `Assessment`, `Offer`, `Rejection`) to auto-update Kanban. **Permanent free read & ZIP/CSV export** even after cancelling. |
| **UI & Developer Ecosystem** | Light-only UI; 14-tool MCP server bolted on. | **Light + Dark Mode** (`Outfit` + `Inter` + `JetBrains Mono`, Tailwind v4) + **Agent-Native OAuth 2.1 MCP Server (`/mcp`)** built directly over the core service layer for ChatGPT, Claude, Cursor, and Antigravity. |

---

## 3. Target System Architecture (Greenfield)

```mermaid
flowchart TB
    subgraph Surfaces ["Client & Agent Surfaces"]
        WEB["Next.js 15 App (smartresume.dev)\nMarketing · Free SEO Tools · <60s Onboarding · 11-Module Workspace"]
        EXT["Chrome Extension (Manifest V3)\nWorkday / LinkedIn / CAPTCHA 1-Click Autofill Bridge"]
        LIVE["Live Interview Coach\nBrowser Tab Audio / Optional Tauri Desktop Overlay"]
        AGENTS["AI Chat & IDE Agents\nChatGPT · Claude · Cursor · Antigravity"]
    end

    subgraph Edge ["API & Protocol Layer (FastAPI — apps/api)"]
        API["FastAPI REST + SSE/WebSocket Gateway\nHttpOnly JWT/Session · Google/GitHub OAuth2 · Redis Rate Limit"]
        MCP["Remote MCP Server (/mcp)\nStreamable HTTP + OAuth 2.1 PKCE"]
        WH["Webhook Receivers\nStripe (Idempotent) · Inbound Email (*@mail.smartresume.dev)"]
    end

    subgraph Workers ["Distributed Worker Fleet (Redis + ARQ — apps/workers)"]
        W_SCOUT["Scout Worker\nGreenhouse / Lever / Ashby APIs + JobSpy + Freshness Check"]
        W_MATCH["Match Worker\nDeterministic Hard-Filters + pgvector + MatchEvidence"]
        W_TAILOR["Tailor Worker\nModelRouter + ExperienceGraph Diff + PDF/DOCX -> R2"]
        W_APPLY["Auto-Apply Worker\nTier-1 ATS APIs · Tier-2 Playwright (+Proof) · Tier-3 Ext Handoff"]
        W_INBOX["Inbox Worker\nInstant Email Forward + Reply Classifier + Auto-Kanban"]
    end

    subgraph Infra ["Managed Data & Storage Plane"]
        PG[("PostgreSQL 16 + pgvector\nAlembic · RLS · Double-Entry Credit Ledger")]
        REDIS[("Redis 7\nARQ Queues · Rate Limits · SSE Pub/Sub · Cache")]
        R2[("Cloudflare R2 (S3)\nCV Uploads · PDF/DOCX Kits · Apply Proof Screenshots")]
        LLM["ModelRouter (Multi-LLM)\nGemini Flash / Pro · GPT-4o-mini · Claude · Embedding API"]
    end

    WEB --> API
    EXT --> API
    LIVE --> API
    AGENTS --> MCP

    API --> PG
    API --> REDIS
    API --> R2
    API --> LLM
    MCP --> PG
    MCP --> REDIS
    WH --> PG
    WH --> REDIS

    REDIS --> W_SCOUT
    REDIS --> W_MATCH
    REDIS --> W_TAILOR
    REDIS --> W_APPLY
    REDIS --> W_INBOX

    W_SCOUT --> PG
    W_SCOUT --> LLM
    W_MATCH --> PG
    W_TAILOR --> PG
    W_TAILOR --> R2
    W_TAILOR --> LLM
    W_APPLY --> PG
    W_APPLY --> R2
    W_INBOX --> PG
    W_INBOX --> LLM
```

---

## 4. Deep-Dive: Core Backend Subsystems

### 4.1 Identity, Auth & Multi-Tenant Workspaces (`AuthService`)
* **Auth Flows:** Email + Password (`argon2id` via `pwdlib`/`argon2-cffi`, upgrading from bcrypt), **Google OAuth2**, **GitHub OAuth2** (double win: auth + 1-click repo import!), magic-link email verification, and password reset.
* **Sessions:** Short-lived access token + rotating refresh token stored in **`HttpOnly; Secure; SameSite=Lax` cookies** (revokable in Redis/DB).
* **Built-In B2B Readiness:** `organizations` + `org_memberships` tables exist from Day 1 (`role`: `owner`, `coach`, `client`) so Career Coaches, Bootcamps, and Universities plug cleanly into the exact same permission layer later without a painful migration.

### 4.2 Verified `ExperienceGraph` (Replacing `ledger.md`)
Instead of a flat markdown file split by regex, every candidate has a **structured, verified graph**:
* `profile_nodes`: Normalized JSONB / child rows with stable UUIDs (`node_id`) for:
  * `work_experiences[]` (company, title, dates, location, verified_bullets[], metrics[])
  * `projects[]` (name, dates, tech_stack[], verified_github_repo_url, github_verified_tech[], bullets[])
  * `educations[]` (institution, degree, dates, coursework[], gpa_optional)
  * `skills[]` (canonicalized skill tags + source: `resume` | `github` | `linkedin` | `user`)
  * `certifications[]`, `awards[]`, `publications[]`
* **Ingestion Pipelines:**
  1. **CV Upload (PDF/DOCX)** -> `pdfplumber` / `python-docx` -> structured LLM extraction into `ExperienceGraph` -> user confirms/edits in UI.
  2. **GitHub Async Enricher (`httpx`)** -> verifies repo languages, dependencies (`package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`), and READMEs -> tags verified skills on matching project nodes!
  3. **LinkedIn / Portfolio Enricher** -> extracts roles, education, and project facts cleanly.
* **Vector Indexing:** On graph save, embed summary + normalized node chunks via Embedding API -> upsert into `user_profile_embeddings (vector(1536) or vector(768))` in PostgreSQL `pgvector`.

### 4.3 Global Shared Job Catalog + Direct ATS Collectors (`JobCatalogService`)
* **Canonical `global_jobs` Table:** Deduplicated by normalized `(ats_provider, ats_external_id)` or canonical URL hash. Scraped **once** globally, never per user.
* **Collector Priority Order:**
  1. **Direct Public ATS APIs (Cleanest, Fast, Zero Captcha):**
     * **Greenhouse** (`boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true`)
     * **Lever** (`api.lever.co/v0/postings/{slug}?mode=json`)
     * **Ashby** (public job board GraphQL/JSON API)
     * **SmartRecruiters** (`api.smartrecruiters.com/v1/companies/{slug}/postings`)
     * Seeded from a curated, auto-growing `tracked_companies` directory (thousands of tech, finance, healthcare, and remote companies).
  2. **JobSpy Aggregator Worker:** Scheduled sweep for LinkedIn, Indeed, Glassdoor, ZipRecruiter — normalized into the exact same `global_jobs` schema.
* **Job Normalization & Embedding Pipeline:** On insert, extract structured `work_mode`, `country_code`, `salary_min/max` (normalized to annual USD equivalent for fair filtering), `seniority_level`, `requires_citizenship_or_clearance`, `ats_application_schema`, and compute `global_jobs.embedding` once.
* **Freshness Verifier:** Periodic liveness sweep + mandatory pre-apply HEAD/GET check marks closed/404 roles `is_active = false`.

### 4.4 Deterministic Hard-Filter Engine + Explainable `MatchEvidence` (`MatchingService`)
* **Stage 1 — Deterministic SQL + Rule Gate (Zero LLM cost):**
  * Evaluates `user_search_preferences` against `global_jobs`:
    * `company_blocklist` & `excluded_title_keywords` (hard exclude)
    * `min_salary` (with `include_unlisted_salary` toggle)
    * `work_modes` (`remote`, `hybrid`, `onsite`) & `allowed_countries` / `allowed_cities`
    * **Granular Work Authorization Matrix** (US: Citizen, GC, H-1B, OPT, CPT, TN, O-1, L-1, Sponsorship Needed; CA: Citizen, PR, PGWP, LMIA; UK/EU equivalents) matched against posting sponsorship/clearance flags
    * `max_job_age_days` & `is_active = true`
* **Stage 2 — Hybrid `pgvector` + Skill Overlap Scoring:**
  * Fast `pgvector` HNSW cosine similarity + structured skill taxonomy overlap + seniority fit -> produces `overall_score (0–100)` + structured **`MatchEvidence`** (`matched_skills[]`, `missing_skills[]`, `hard_filter_checks{}`) persisted in `user_job_matches`.

### 4.5 Fact-Grounded Tailoring, Diff Engine & Multi-Format Export (`TailorService`)
* **Domain-Adaptive Tailoring (`ModelRouter`):** Auto-detects role family (`SWE`, `Data/ML`, `Product`, `Design`, `Finance`, `Sales`, `Operations`, `General`) and applies domain-appropriate bullet framing without hardcoded school/SWE assumptions.
* **Citation-Enforced Zero Hallucination:** Every tailored bullet returned by the LLM includes `source_node_id` referencing a real `ExperienceGraph` node. A deterministic post-validator verifies:
  * Every `source_node_id` exists in the user's graph.
  * No skill in `skills_to_highlight` is absent from the user's verified skills.
  * No placeholder strings (`[X]`, `[Y]`, `[Z]`) survive.
* **Side-by-Side Diff Payload (`diff_json`):** Stores `{section, node_id, original_bullet, tailored_bullet, added_keywords[], citation_label}` so the UI renders an instant transparent diff.
* **Multi-Template & Multi-Format Export:**
  * **Templates:** `latex_swe`, `harvard`, `modern`, `classic` (shared Jinja2/HTML components matching the Next.js live preview 1:1).
  * **Formats:** **PDF** (1-page auto-scale via Playwright worker), **DOCX** (`python-docx` clean ATS XML), **TXT** (plain text).
  * **Hosted Resume Links:** `https://smartresume.dev/r/{slug}` with toggleable public/private switch, optional password/expiry, and recruiter view counter.
  * **Storage:** All files stored in **Cloudflare R2** with short-lived presigned download URLs.

### 4.6 Answer Library & 3-Tier Hybrid Auto-Apply (`AnswerLibraryService` + `ApplyService`)
* **Answer Library (`answer_library`):**
  * Canonical structured keys (`work_authorization`, `needs_sponsorship`, `relocation`, `start_date`, `notice_period`, `salary_expectation`, `linkedin_url`, `github_url`, `portfolio_url`, optional EEO fields) + freeform Q&A pairs embedded in `pgvector`.
  * When an ATS form asks a custom question: (1) Exact canonical key match -> (2) `pgvector` match (`cosine > 0.86`) -> (3) Grounded LLM draft from `ExperienceGraph` queued for 1-click user approval & save-to-library.
* **Automation Modes:** `MANUAL`, `REVIEW` (default — human approves diff + answers in Review Queue), `HYBRID` (auto-applies above `auto_apply_min_score`, queues borderline matches), `AUTO` (fully automated up to `daily_apply_cap` with natural pacing jitter).
* **3-Tier Submission Engine (`apply_worker`):**
  1. **Tier 1 — Direct ATS APIs:** Native submission handlers for Greenhouse, Lever, and Ashby boards using the candidate's Smart Inbox alias.
  2. **Tier 2 — Paced Playwright Worker:** Isolated context, human-like typing cadence, PDF upload, Answer Library fill, **mandatory confirmation screenshot uploaded to R2 (`proof_screenshot_r2_key`)**.
  3. **Tier 3 — Chrome Extension Handoff (`NEEDS_USER_ACTION`):** When Workday account creation, CAPTCHA, or LinkedIn login is detected, the cloud worker **immediately releases/refunds the credit reservation** and pushes a 1-click **"Autofill in Chrome"** task to the SmartResume Extension — zero lockouts, zero wasted credits.

### 4.7 Dedicated Smart Reply Inbox (`InboxService`)
* **Alias Provisioning:** Every user gets `{handle}@mail.smartresume.dev` (editable) used on applications.
* **Inbound Flow:** **Cloudflare Email Routing** or **Resend/Postmark Inbound** -> `POST /api/v1/webhooks/inbound-email` (HMAC-verified).
* **Two Simultaneous Actions:**
  1. **Instant Forwarding:** Immediately forwards the raw email (especially Workday/Greenhouse verification codes & OA invites) to the user's personal email — candidate always owns every portal account.
  2. **AI Classification & Auto-Kanban:** Matches sender/subject to `user_job_matches`, classifies via cheap fast model (`INTERVIEW_INVITE`, `ASSESSMENT`, `FOLLOW_UP`, `OFFER`, `REJECTION`, `CONFIRMATION`, `VERIFICATION_CODE`), extracts deadlines, updates Kanban status automatically, and pushes an SSE/email alert.

### 4.8 Transparent Stripe Billing & Double-Entry Credit Ledger (`BillingService`)
* **Public `/pricing` Page (No Hidden Redirects):**
  * **Free (`$0`):** Unlimited Job Search + Match Evidence, ATS Scanner, 3 Tailored Resumes/mo, Cover Letter Generator, 2 Mock Interviews, permanent Kanban & export.
  * **Pro (`$19/mo` or `$149/yr`):** Unlimited Tailored Resumes/Cover Letters/Kits (PDF/DOCX/TXT + Hosted Links), Answer Library, Smart Reply Inbox, Unlimited Mock Interviews, **50 Auto-Apply Credits/mo** (Manual/Review mode).
  * **Power (`$49/mo` or `$399/yr`):** Everything in Pro + **250 Auto-Apply Credits/mo**, Hybrid & Auto Modes, Live Interview Coach, Priority Queue, Full MCP Read+Write Access.
  * **Non-Expiring Credit Top-Ups:** `$25` (100 credits) / `$60` (300 credits).
* **Transactional Integrity:**
  * `stripe_events(event_id PK)` enforces strict webhook idempotency.
  * `user_credit_wallets` + append-only `credit_ledger` (`GRANT_SUB`, `GRANT_PACK`, `RESERVE_APPLY`, `REFUND_FAILED_APPLY`, `REFUND_EXPIRED_JOB`) wrapped in `SELECT ... FOR UPDATE` row locks.
  * **Auto-Refund Guarantee:** Any failed ATS submission, ghost/404 job, or `NEEDS_USER_ACTION` handoff automatically inserts a `+1` refund entry with a visible reason in `/app/billing`.
  * **Zero Hostage Data:** Downgrading/cancelling via 1-click Stripe Billing Portal retains permanent read/export access to all historical applications, inbox threads, and generated resumes.

### 4.9 Mock Interviews, Live Coach & Public OAuth 2.1 MCP Server
* **Mock Interviewer (`InterviewService`):** Grounded in target JD + `TailoredApplication` + `ExperienceGraph`; streams questions via WebSocket/SSE, grades on STAR + technical depth rubric, suggests grounded improvements.
* **Live Interview Coach:** Browser tab audio capture (or optional Tauri desktop app) -> streaming STT (Deepgram) -> ultra-fast RAG talking points over `ExperienceGraph` + JD; raw audio discarded immediately post-transcription.
* **Public Remote MCP Server (`https://smartresume.dev/mcp` + `/llms.txt`):**
  * Streamable HTTP + OAuth 2.1 PKCE server exposing full SmartResume tools (`search_jobs`, `get_match_evidence`, `tailor_resume`, `preview_diff`, `list_review_queue`, `approve_application`, `list_inbox_replies`, `upsert_answer`, `get_credit_balance`, `pause_automation`) for ChatGPT, Claude, Cursor, and Antigravity.

---

## 5. Clean-Slate PostgreSQL Schema (17 Tables, Greenfield Alembic `0001`)

```mermaid
erDiagram
    users ||--o| user_profiles : has
    users ||--o| experience_graphs : owns
    users ||--o{ user_profile_embeddings : indexes
    users ||--o| user_search_preferences : configures
    users ||--o{ answer_library : maintains
    users ||--o{ user_job_matches : tracks
    users ||--o{ application_kits : generates
    users ||--o{ inbound_emails : receives
    users ||--o| subscriptions : subscribes
    users ||--o| user_credit_wallets : holds
    users ||--o{ credit_ledger : audits
    users ||--o{ interview_sessions : practices
    users ||--o{ llm_usage_logs : meters
    organizations ||--o{ org_memberships : contains
    users ||--o{ org_memberships : joins
    global_jobs ||--o{ user_job_matches : matched_to
    user_job_matches ||--o| application_kits : uses
    user_job_matches ||--o{ application_runs : executes
    application_kits ||--o| hosted_resumes : publishes
    user_job_matches ||--o{ inbound_emails : links
```

| Domain | Tables |
| :--- | :--- |
| **Auth & Tenancy** | `users`, `oauth_accounts`, `refresh_tokens`, `organizations`, `org_memberships` |
| **Candidate Truth** | `user_profiles`, `experience_graphs`, `user_profile_embeddings (pgvector)`, `user_search_preferences`, `answer_library (pgvector)` |
| **Global Jobs & Matching** | `tracked_companies`, `global_jobs (pgvector)`, `user_job_matches` |
| **Tailoring & Export** | `application_kits`, `hosted_resumes` |
| **Automation & Inbox** | `application_runs`, `inbound_emails` |
| **Billing & Telemetry** | `subscriptions`, `user_credit_wallets`, `credit_ledger`, `stripe_events`, `interview_sessions`, `llm_usage_logs` |

---

## 6. Clean-Slate Monorepo Layout (`SmartResume/`)

```text
SmartResume/
├── apps/
│   ├── api/                         # FastAPI Backend (REST + SSE/WS + MCP + Webhooks)
│   │   ├── alembic/                 # Clean greenfield PostgreSQL + pgvector migrations
│   │   ├── src/smartresume/
│   │   │   ├── config.py            # Typed Pydantic Settings singleton
│   │   │   ├── db/                  # Async SQLAlchemy engine, ORM models, UnitOfWork
│   │   │   ├── domain/              # Pure Pydantic v2 models, enums, ExperienceGraph
│   │   │   ├── ai/                  # ModelRouter, grounding validator, prompts, embeddings
│   │   │   ├── services/            # Auth, Profile, JobCatalog, Matching, Tailor,
│   │   │   │                        # Answers, Apply, Inbox, Billing, Interview, Tools
│   │   │   ├── integrations/        # R2 Storage, Stripe, Email Inbound, GitHub, ATS APIs
│   │   │   ├── documents/           # Templates (LaTeX/Harvard/Modern/Classic), PDF/DOCX/TXT
│   │   │   ├── api/v1/              # FastAPI routers + dependencies + OpenAPI
│   │   │   └── mcp/                 # OAuth 2.1 PKCE Remote MCP Server (/mcp)
│   │   └── tests/                   # Unit + Integration (Postgres/SQLite) + API tests
│   ├── workers/                     # Redis + ARQ Distributed Worker Processes
│   │   ├── scout_worker.py          # Greenhouse/Lever/Ashby + JobSpy + freshness checks
│   │   ├── match_worker.py          # Hard-filter gate + pgvector fan-out
│   │   ├── tailor_worker.py         # Fact-grounded tailoring + PDF/DOCX -> R2
│   │   ├── apply_worker.py          # 3-Tier ATS submission + proof screenshot + auto-refund
│   │   └── inbox_worker.py          # Forwarding + reply classification + Kanban sync
│   ├── web/                         # Next.js 15 (App Router) + TS + Tailwind v4 + shadcn
│   │   └── src/app/
│   │       ├── (marketing)/         # Landing page, transparent /pricing, /tools/*, /r/[slug]
│   │       ├── (onboarding)/start/  # Instant-Value <60s CV Drop -> Live Matches + Diff
│   │       └── (app)/app/           # 11-Module Workspace (Dashboard, Jobs, Review Queue,
│   │                                # Applications, Inbox, Resumes, Cover Letters,
│   │                                # Answer Library, Interview, Preferences, Billing)
│   └── extension/                   # Chrome Extension (Manifest V3) for Workday/LinkedIn/CAPTCHA
├── infra/
│   ├── docker-compose.yml           # postgres(pgvector), redis, api, workers, web, nginx
│   ├── docker-compose.dev.yml       # Local Postgres+pgvector, Redis, MinIO(R2-compat)
│   └── nginx/smartresume.dev.conf
└── docs/
    └── SMARTRESUME_MASTER_ARCHITECTURE.md
```

---

## 7. Step-by-Step Greenfield Build Roadmap (8 Clean Phases)

Every phase delivers a **working, tested vertical slice** with zero dead code:

1. **Phase 1 — Clean Foundation & Backend Skeleton (`apps/api` + Infra):**
   * Scaffold `apps/api/` + `infra/docker-compose.dev.yml` (PostgreSQL 16 with `pgvector`, Redis 7, local R2/MinIO).
   * Greenfield Alembic `0001_initial_schema.py` (core tables), `Settings`, `structlog`, `ModelRouter` (Gemini + OpenAI + Embeddings), and `AuthService` (Argon2id + `HttpOnly` JWT cookies + Google/GitHub OAuth2).
   * **Exit Gate:** `docker compose up` boots cleanly; auth + health + OpenAPI tests 100% green.

2. **Phase 2 — Verified `ExperienceGraph`, Enrichers & Fact-Grounded Tailoring Studio:**
   * Build `ExperienceGraph` ingestion (CV PDF/DOCX parser + async `httpx` GitHub repo verifier + portfolio enricher + `pgvector` embeddings).
   * Port & upgrade TitanSwarm's zero-hallucination tailoring rules into domain-adaptive `TailorService` with **Node-ID Grounding Citations** and **Side-by-Side `diff_json`**.
   * Build multi-template document renderer (`LaTeX`, `Harvard`, `Modern`, `Classic`) exporting **PDF (1-page auto-scale) + DOCX + TXT** to Cloudflare R2 + **Hosted Links (`/r/{slug}`)**.
   * **Exit Gate:** End-to-end API test: upload CV + GitHub -> tailor for JD -> verify zero hallucinated skills + diff JSON + valid PDF/DOCX in R2.

3. **Phase 3 — Global Job Catalog, Direct ATS Ingestion & Deterministic Hard-Filter Engine:**
   * Implement `tracked_companies` + direct async collectors for **Greenhouse, Lever, Ashby** + JobSpy supplemental worker running on **Redis + ARQ** (`scout_worker`).
   * Implement `user_search_preferences` (salary floor, granular US/CA/EU work-auth matrix, company blocklist, excluded keywords, freshness window) + `MatchingService` producing `MatchEvidence` (`✓ / ✗`) cards (`match_worker`).
   * **Exit Gate:** Multi-user match tests prove zero duplicate `global_jobs`, 100% deterministic hard-filter rejection accuracy, and sub-50ms `pgvector` ranking.

4. **Phase 4 — Next.js 15 Web App (`smartresume.dev`) & `<60s` Instant-Value Onboarding:**
   * Build Tailwind v4 + `Outfit` design system (Light + Dark mode) and 11-module workspace shell.
   * Ship **Instant-Value Onboarding (`/start`)**: drop CV -> see real `✓/✗` matched jobs + live Side-by-Side Resume Diff *before* signup.
   * Ship Job Feed, Live Split-Pane Resume Studio, Cover Letter Studio, Kanban Tracker, Preferences (Visa Matrix & Blocklists), and transparent public `/pricing`.
   * **Exit Gate:** Full Playwright E2E test covering anonymous CV drop -> signup -> match feed -> tailor diff -> PDF/DOCX download -> hosted resume view.

5. **Phase 5 — Answer Library, Swarm Review Queue & 3-Tier Hybrid Auto-Apply + Extension:**
   * Build `answer_library` (`pgvector` Q&A resolver) + **Review Queue UI** (side-by-side diff + pre-filled ATS answers + 1-click Approve/Edit/Skip).
   * Ship `apply_worker` (Tier 1 Greenhouse/Lever/Ashby direct submit, Tier 2 paced Playwright runner + R2 proof screenshot, Tier 3 `NEEDS_USER_ACTION` handoff).
   * Build **SmartResume Chrome Extension (Manifest V3)** syncing Workday/LinkedIn/CAPTCHA autofill completions back to FastAPI.
   * **Exit Gate:** Mocked ATS integration suite verifying submission proof capture, extension handoff, and automatic credit rollback on failure.

6. **Phase 6 — Dedicated Smart Reply Inbox (`*@mail.smartresume.dev`):**
   * Wire Cloudflare Email Routing / Resend Inbound webhook -> `inbox_worker`.
   * Instant pass-through forwarding of all emails & verification codes to user's personal email + AI reply classifier auto-advancing Kanban (`INTERVIEW`, `ASSESSMENT`, `OFFER`, `REJECTION`) + Inbox UI.

7. **Phase 7 — Stripe Billing & Double-Entry Credit Ledger:**
   * Integrate Stripe Checkout, 1-click Billing Portal, idempotent `stripe_events`, and `SELECT ... FOR UPDATE` double-entry `credit_ledger` with automatic `+1` refund on failed/expired applies and visible Billing Audit Trail.

8. **Phase 8 — Mock/Live Interview Coach, Public MCP Server (`/mcp`), Free SEO Tools & B2B Coaches:**
   * Ship ledger-grounded Web Mock Interviewer (STAR rubric) + Live Interview Coach (streaming STT -> fast RAG bullets).
   * Ship **Public OAuth 2.1 PKCE MCP Server (`https://smartresume.dev/mcp` + `/llms.txt`)** for ChatGPT, Claude, and IDE agents.
   * Launch SSR Free SEO Tools Hub (`/tools/*`), `.edu` Student Discount, Recurring Affiliates, and Multi-Tenant Career Coach Workspaces (`organizations`).
