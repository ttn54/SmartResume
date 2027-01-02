# SmartResume

**Fact-grounded AI resume tailoring, ATS job discovery, and career workspace — built to tailor 1-page resumes without fabricating skills.**

[Live Demo (`smartresume.dev`)](https://smartresume.dev) · [Try Without Signing Up (`/start`)](https://smartresume.dev/start) · [Free ATS & Bullet Tools (`/tools`)](https://smartresume.dev/tools)

> **Reviewer note:** The live deployment runs in free `beta_mode` (no credit card required). You can test the instant resume preview at `/start` or the ATS scanner at `/tools` without creating an account, or sign up to explore the full workspace.

---

## Product Preview

![SmartResume interactive 1-page resume showcase and fact-checked ATS scoring](assets/homepage-preview.png)

![SmartResume authenticated workspace and live ATS job matching](assets/workspace-jobs.png)

---

## Why I Built This

Most AI resume tools take a job description and rewrite a candidate's CV by inventing skills and metrics the person never had—creating resumes that fail technical interviews and break into messy 2-page PDFs.

SmartResume treats a candidate's background as **structured, verifiable data** (`ExperienceGraph`) instead of raw text. Every tailored resume and cover letter is generated strictly from verified experience, projects, education, and skills, rendered into a clean 1-page ATS-selectable PDF, and paired with job matching, application tracking, and interview prep in one workspace.

---

## What It Does

1. **Structured CV Ingestion & 2-Step Autofill Onboarding (`ExperienceGraph`)** — Upload a PDF, DOCX, or photo of a resume once right after signup. SmartResume extracts contact details, work history, projects, education, and verified skills into an editable master profile.
2. **Fact-Grounded Resume & Matching Cover Letter Studio** — Paste any job description to generate a tailored 1-page resume and formal cover letter sharing the exact same candidate letterhead, with matched/missing skill breakdowns, live multi-template preview, and ATS-selectable PDF, DOCX, or hosted recruiter link (`/r/{slug}`) exports.
3. **Live Job Discovery & Honest Match Scoring** — Ingests jobs directly from public ATS boards (Greenhouse, Lever, Ashby), normalizes salaries and sponsorship/clearance flags, and scores fit against verified candidate skills.
4. **Application Tracker, Inbox & Interview Prep** — Tracks application status, surfaces follow-up reminders, and generates role-specific STAR interview practice sessions.
5. **Zero-Signup Public Tools** — Includes standalone ATS keyword scanning, bullet rewriting, cover letter drafting, and a 60-second instant preview at `/start` and `/tools`.

---

## System Architecture

```mermaid
flowchart LR
    user["Candidate / Recruiter Browser"] --> web["Next.js 15 Frontend (React, TypeScript, Tailwind v4)"]
    web -->|"REST /api/v1 (JWT + OAuth)"| api["FastAPI Backend (Async Python)"]

    api --> pg["PostgreSQL 16 + pgvector"]
    api --> s3["RustFS / Cloudflare R2 (CVs & PDFs)"]
    api --> redis["Redis (Rate Limits & Job Queue)"]
    redis --> worker["ARQ Async Workers (ATS Scout, Matching, Crons)"]
    worker --> pg

    api --> llm["Hybrid LLM Router (DeepSeek Flash + Free Gemini)"]
    api --> stripe["Stripe Checkout, Portal & Webhooks"]
    worker --> ats["Direct ATS APIs (Greenhouse, Lever, Ashby)"]
```

---

## Key Engineering Decisions

- **Hybrid Cost-Optimized LLM Router (`apps/api/src/smartresume/ai/router.py`):** Routes core resume-quality tasks (CV parsing, GitHub bullet synthesis, tailoring, single-bullet rewrites, and formal cover letters) to **DeepSeek Flash**, while routing high-frequency helpers (Interview Coach, Reply Assistant, Answer Library, Vision OCR, embeddings, and no-login public tools) to free **Gemini** keys—backed by Pydantic schema validation, round-robin key rotation, automatic cross-provider failover, and **Redis-shared `429`/`504` cooldowns** across workers.
- **Deterministic Document Pipeline (`apps/api/src/smartresume/documents/renderer.py`):** Renders the same structured resume and matching cover-letter letterhead into multi-template HTML previews, ATS-selectable 1-page PDFs (`fpdf2`), native DOCX (`python-docx`), and plain text—avoiding fragile browser-print screenshots.
- **Production-Grade Billing & Quotas (`apps/api/src/smartresume/services/billing_service.py`):** Integrates Stripe Checkout and Customer Portal with HMAC webhook signature verification, idempotent event deduplication (`stripe_events` table), an immutable double-entry credit ledger (`credit_ledger_entries`), and strict server-side `402 Payment Required` quota gating (5 tailored resumes/month on Free Beta; unlimited on Pro).
- **Direct ATS Ingestion & Normalization (`apps/api/src/smartresume/integrations/ats_collectors.py`):** Pulls structured postings directly from Greenhouse, Lever, and Ashby APIs with URL-hash deduplication, multi-currency salary normalization, and visa/clearance requirement extraction.
- **Async Background Processing (`apps/api/src/smartresume/worker.py`):** Offloads board scouting, job matching, daily digests, follow-up reminders, and expired token cleanup to Redis + ARQ workers so API requests stay fast.
- **Auth, Observability & Offline Test Suite:** Uses JWT access tokens with rotating refresh sessions and Google/GitHub OAuth, `structlog` JSON logging with `X-Request-ID` latency middleware, and **70 passing automated `pytest` tests** that run completely offline without external API keys.

---

## Tech Stack & Repository Layout

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router), React, TypeScript, Tailwind CSS v4 |
| **Backend API** | FastAPI, Python, SQLAlchemy 2.0 (Async), Pydantic v2, Alembic, `structlog` |
| **Data & Queue** | PostgreSQL 16 + `pgvector`, Redis 7 + ARQ workers, RustFS / Cloudflare R2 (S3) |
| **Documents & Integrations** | `fpdf2`, `python-docx`, Jinja2, Stripe API & Webhooks, Google/GitHub OAuth |
| **Quality** | `pytest` (70 offline backend tests), `ruff`, TypeScript `tsc --noEmit` |

```text
apps/
├── api/       # FastAPI routes, domain services, LLM router, PDF/DOCX renderer, Alembic, pytest suite
├── web/       # Next.js 15 App Router frontend (marketing, /start, /tools, /app workspace, /r/{slug})
└── workers/   # ARQ background worker entry point
infra/         # Local Docker Compose (Postgres + pgvector, Redis, RustFS) and backup scripts
```

---

<details>
<summary><strong>Run Locally & Verify Tests</strong> (optional for local development)</summary>

```bash
# 1. Copy environment template (works offline; add GEMINI_API_KEY / OPENROUTER_API_KEY / OPENAI_API_KEY for live LLM calls)
cp .env.example .env

# 2. Install backend and frontend dependencies
make api-install
make web-install

# 3. Start PostgreSQL 16 (pgvector), Redis 7, and RustFS (S3-compatible)
make dev-infra

# 4. Run Alembic migrations
make migrate

# 5. Start backend API (Swagger at http://localhost:8000/docs), frontend (http://localhost:3000), and optional worker
make api
make web
make worker
```

**Verification checks:**
```bash
make lint                       # ruff lint check
make test                       # 70 offline pytest backend tests
cd apps/web && npx tsc --noEmit # TypeScript typecheck
cd apps/web && npm run build    # Next.js production build
```

</details>
