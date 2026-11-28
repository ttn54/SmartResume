# SmartResume Paid SaaS Master Plan (`PLAN.md`)

> **Target repo:** `/home/zen/my_project/SmartResume-ref` (live at `https://smartresume.dev/`)
> **Goal:** Upgrade SmartResume from a working prototype into a **monetization-ready, multi-industry AI Career SaaS** that job seekers happily pay \$19–\$49/month for.
>
> **Verification baseline before marking ANY item `[x]`:**
> - Backend lint & tests: `cd apps/api && .venv/bin/ruff check src tests && .venv/bin/pytest -q`
> - Frontend typecheck: `cd apps/web && npx tsc --noEmit`
> - At the end of each phase: `cd apps/web && npm run build`
> - **Branch hygiene:** Run autonomous `/goal` work on a feature branch (e.g. `git checkout -b saas-upgrade`), never directly on an untested `main`.

---

## Phase 0 — Production Data Persistence & Zero-Loss Deploys (Fix First!)
*Why this is P0: Losing a single paying user's account or resumes during a deploy is fatal to a SaaS.*

- [x] **0.1 Fail-Fast `JWT_SECRET_KEY` Validation & Multi-Worker Session Safety (`config.py`, `auth_service.py`, `.env.example`)**
  - Fail fast on startup when `APP_ENV=production` if `JWT_SECRET_KEY` is missing, empty, shorter than 32 chars, or still the `"change-me-..."` placeholder (prevents `uvicorn --workers 2` from generating two different random secrets per worker and wiping sessions on every restart/deploy).
  - Add a short grace window (e.g. 15 seconds) or idempotent handling for concurrent `/api/v1/auth/refresh` requests across multiple browser tabs so two tabs refreshing at once don't revoke each other's session.
  - **Pass condition:** `pytest` verifies production `Settings(app_env="production", jwt_secret_key="")` raises `ValidationError`, and two rapid/concurrent refresh requests do not falsely log the user out.

- [x] **0.2 Bulletproof Zero-Loss Deploy & Persistent Volume Pinning (`docker-compose.yml`, `.github/workflows/deploy.yml`)**
  - Pin explicit persistent volume names in `docker-compose.yml` matching the live server's active volumes (via configurable `${COMPOSE_PG_VOLUME:-app_smartresume_pgdata}` / `${COMPOSE_S3_VOLUME:-app_smartresume_s3data}` external/named volume pattern, or explicit compose project name `COMPOSE_PROJECT_NAME=app`) so deploys can NEVER accidentally mount a fresh empty Postgres or RustFS volume from a different working directory.
  - Upgrade `.github/workflows/deploy.yml` to:
    1. Verify `JWT_SECRET_KEY` and `POSTGRES_PASSWORD` are non-empty in `/home/zen/server-infra/app/.env` before deploying.
    2. Run an automatic pre-deploy `pg_dump` snapshot into `/home/zen/server-infra/backups/pre-deploy-<timestamp>.sql.gz` (keeping last 14 snapshots) and print the current `users` row count before & after deploy.
    3. Start stateful infra (`postgres`, `redis`, `rustfs`) without recreating them, and rebuild/restart ONLY stateless app containers (`docker compose up -d --build --no-deps api web gateway`) so Postgres is never disturbed by routine code pushes.
  - **Pass condition:** `docker compose config` validates cleanly, `bash -n` passes on deploy script logic, and every future schema change uses additive Alembic migrations (`0002_*`, etc.) — never `drop_all` or volume resets.

---

## Phase 1 — Core Data Hygiene & Master Profile Editor
*Why users pay: If uploading a new CV leaks old skills or users cannot fix a parsed bullet, they lose trust immediately.*

- [x] **1.1 Clean CV Replace & Reset (`studio_service.py`, `studio.py`, `resumes/page.tsx`)**
  - Update `StudioService.ingest_cv()` so uploading a new Master CV **cleanly replaces** old skills, work experiences, projects, summary, and educations instead of merging stale skills/projects from a prior candidate/CV (add optional `keep_github: bool = False` flag).
  - Refresh `UserProfile` contact fields (`full_name`, `phone`, `location`, `github_url`, `linkedin_url`, `portfolio_url`) whenever a new CV with parsed contact info is uploaded.
  - Add `DELETE /api/v1/experience-graph` endpoint and a **"Reset Master CV"** confirmation button in `/app/resumes`.
  - **Pass condition:** `pytest` verifies uploading CV B after CV A wipes 100% of CV A's skills & projects, updates contact info, and `DELETE /api/v1/experience-graph` resets the graph cleanly.

- [x] **1.2 Interactive Master Profile / ExperienceGraph Editor (`studio.py`, `studio_service.py`, `resumes/page.tsx` or `components/ExperienceGraphEditor.tsx`)**
  - Add `PUT /api/v1/experience-graph` (validated via Pydantic `ExperienceGraphData`) so users can directly edit their verified Master Profile without re-uploading a PDF.
  - Build a clean **"Edit Master Profile"** drawer/tab in Resume Studio allowing users to add, edit, reorder, or delete individual **Work Experiences**, **Projects**, **Education** (with GPA & coursework), **Bullets**, and **Verified Skills** (tags).
  - **Pass condition:** `pytest` verifies `PUT /api/v1/experience-graph` persists edits and reflects them in subsequent tailored kits; `tsc --noEmit` passes.

---

## Phase 2 — Interactive Resume Studio, URL-to-Tailor & Application Packets
*Why users pay: Viewing an AI PDF is nice; being able to paste any job link, live-edit bullets with real-time ATS scoring, and download a complete Application Packet in 1 click is the #1 reason people subscribe.*

- [x] **2.1 Inline Tailored Resume Editor & Live ATS Re-Scoring (`studio.py`, `studio_service.py`, `renderer.py`, `ResumePreviewPane.tsx`)**
  - Add `PATCH /api/v1/kits/{id}/payload` allowing users to edit any tailored resume's `summary`, work/project bullets (edit text, add, delete, reorder), `skills_grouped`, section visibility toggles (e.g., show/hide Summary), and visual style options (`accent_color`, `font_scale`).
  - Re-run deterministic `scan_resume_ats()` against the kit's saved `job_description` on every save, returning updated `ats_score_after`, `matched_skills`, and `missing_skills`, and re-render the cached PDF/HTML/DOCX blobs.
  - Add an **"Edit Resume"** mode in `ResumePreviewPane.tsx` side-by-side with the live 1-page preview plus a **Live ATS Keyword Checklist** (green covered terms + clickable missing terms with honest coaching).
  - **Pass condition:** `pytest` verifies `PATCH /api/v1/kits/{id}/payload` updates the rendered PDF/HTML and recalculates ATS score; `tsc --noEmit` passes.

- [x] **2.2 Single-Bullet AI Rewriter & Regenerate Controls (`studio.py`, `studio_service.py`, `ai/tailor.py`, `ResumePreviewPane.tsx`)**
  - Add `POST /api/v1/kits/{id}/rewrite-bullet` taking `(section, item_index, bullet_index, instruction)` (e.g. *"More concise"*, *"Emphasize leadership"*, *"Highlight JD keywords without inventing facts"*).
  - Ground strictly in the original ExperienceGraph bullet + target JD and return 3 selectable fact-grounded variants in the UI editor.
  - **Pass condition:** `pytest` verifies `/rewrite-bullet` returns 3 grounded variants without mutating untouched bullets; `tsc --noEmit` passes.

- [x] **2.3 Paste Any Job URL → Auto-Scrape JD & Instant Tailor (`integrations/job_scraper.py`, `studio.py`, `resumes/page.tsx`, `jobs/page.tsx`)**
  - Build a safe SSRF-protected URL fetcher (`job_scraper.py`: blocks private/loopback IPs, enforces timeout + max body size) that extracts `title`, `company`, `location`, and clean `job_description` from Greenhouse, Lever, Ashby, Indeed, LinkedIn public pages, and generic career pages (JSON-LD `JobPosting` + HTML readability fallback).
  - Expose `POST /api/v1/jobs/extract-url` and add a prominent **"Paste Job URL"** input bar in Resume Studio & Job Search that auto-fills Company, Role, Location, and JD in 1 click.
  - **Pass condition:** `pytest` verifies JSON-LD + HTML extraction and verifies SSRF protection rejects `127.0.0.1` / `169.254.169.254` / `file://` URLs with HTTP `400`.

- [x] **2.4 1-Click Application Packet ZIP (`studio.py`, `studio_service.py`, `ResumePreviewPane.tsx`)**
  - Add `GET /api/v1/kits/{id}/packet.zip` that dynamically packages:
    1. `<Name>_<Company>_Resume.pdf` (1-page adaptive PDF)
    2. `<Name>_<Company>_Resume.docx`
    3. `<Name>_<Company>_Cover_Letter.pdf` (auto-generated if missing)
    4. `Screening_Answers.txt` (pre-filled answers from Answer Library + tailored "Why this role?" pitch)
  - Add a **"Download Application Packet (.zip)"** primary CTA in `ResumePreviewPane.tsx` and Review Queue.
  - **Pass condition:** `pytest` downloads the ZIP, validates it with `zipfile.ZipFile`, and asserts all 4 non-empty files are inside.

- [x] **2.5 Hosted Live Resume (`/r/{slug}`) Polish & Recruiter View Analytics (`studio.py`, `db/models.py`, `r/[slug]/page.tsx`, `ResumePreviewPane.tsx`)**
  - Add `PATCH /api/v1/kits/{id}/hosted` to customize slug, toggle public visibility (`is_active`), and enable/disable direct PDF download on `/r/{slug}`.
  - Track anonymized recruiter visit timestamps, referrers, and total views on `/r/{slug}` and display a **"Live Link Analytics"** badge (views + last viewed) in Resume Studio.
  - **Pass condition:** `pytest` verifies toggling `is_active=False` returns `404` on `/r/{slug}`, and visits increment view count & last-viewed timestamp.

---

## Phase 3 — Real Monetization, Stripe Billing & Usage Quotas
*Why users pay: You cannot generate revenue if buttons grant free credits without Stripe, or if free users have zero reason to upgrade.*

- [x] **3.1 Real Stripe Checkout, Customer Portal & Idempotent Webhooks (`billing_service.py`, `billing.py`, `config.py`)**
  - Wire real `stripe` SDK support for:
    - `POST /api/v1/billing/checkout/subscription` (Pro \$19/mo, Power \$49/mo, with `allow_promotion_codes=True` and annual toggle support)
    - `POST /api/v1/billing/checkout/credits` (one-time credit top-up packs)
    - `POST /api/v1/billing/portal` (Stripe Billing Portal for self-serve cancel, upgrade, card update, and invoices)
    - `POST /api/v1/billing/webhook` verifying `Stripe-Signature` and recording processed Stripe `event.id`s in DB for strict idempotency across `checkout.session.completed`, `customer.subscription.updated`, `customer.subscription.deleted`, and `invoice.payment_failed`.
  - Strictly block unauthenticated/free self-serve credit minting on `/billing/plan` and `/billing/packs` whenever `APP_ENV=production` or `STRIPE_SECRET_KEY` is unset (returning `402`/`501`).
  - **Pass condition:** `pytest` verifies Stripe webhook signature rejection on invalid signatures, idempotent double-delivery (credits granted once), subscription downgrade on `customer.subscription.deleted`, and blocked free credit minting in production mode.

- [x] **3.2 Enforceable Plan Quotas & Feature Gating (`billing_service.py`, `studio_service.py`, `interview_service.py`)**
  - Define clear monthly entitlements per tier in one central `PLAN_ENTITLEMENTS` table:
    - **Free:** 3 tailored resumes/mo, 2 cover letters/mo, 1 mock interview/mo, 2 templates (`latex_swe`, `classic`), basic ATS score.
    - **Pro (\$19/mo):** Unlimited tailored resumes & cover letters, all 4 templates + inline accent customization, Paste Job URL scraper, 1-Click Application Packet ZIP, Hosted Resume Analytics, unlimited Interview Coach.
    - **Power (\$49/mo):** Everything in Pro + priority flagship LLM routing, Chrome Extension unlimited autofill, Smart Reply Inbox forwarding, 500 bonus monthly credits.
  - Return structured HTTP `402 Payment Required` (`{code: "QUOTA_EXCEEDED", feature, limit, upgrade_url: "/app/billing"}`) when a free user hits a limit, and expose `GET /api/v1/billing/usage` with current month's usage counts vs limits.
  - **Pass condition:** `pytest` verifies a Free user succeeds for 3 tailored resumes and gets HTTP `402` with `QUOTA_EXCEEDED` on the 4th, while a Pro user succeeds without limit.

- [x] **3.3 Billing Page, Usage Meters & Upgrade Paywall Modal (`billing/page.tsx`, `pricing/page.tsx`, `components/UpgradeModal.tsx`, `app/layout.tsx`)**
  - Build a reusable `UpgradeModal` that catches HTTP `402` errors across the app and shows the exact feature unlocked + 1-click Stripe Checkout CTA (or clean Beta Waitlist/Contact state if Stripe is not yet configured).
  - Upgrade `/app/billing` with live monthly usage progress bars (Resumes Tailored, Cover Letters, Mock Interviews), Monthly/Annual toggle (save 20%), "Manage Subscription & Invoices" Stripe Portal button, and credit ledger history.
  - **Pass condition:** `npx tsc --noEmit` and `npm run build` pass with 0 errors.

---

## Phase 4 — Auth, OAuth, Transactional Email & Security Hardening
*Why users pay: Frictionless Google/GitHub 1-click signup doubles conversion; forgot-password, rate limits, and GDPR delete/export protect your wallet and earn trust.*

- [x] **4.1 Redis Sliding-Window IP Rate Limiting (`api/rate_limit.py`, `tools.py`, `auth.py`, `studio.py`)**
  - Implement a Redis-backed sliding-window rate limiter dependency (with in-memory fallback for local/SQLite tests) returning HTTP `429 Too Many Requests` + `Retry-After` header.
  - Protect all public LLM routes (`/api/v1/tools/*`), auth brute-force endpoints (`/api/v1/auth/login`, `/register`, `/forgot-password`), and URL scraping (`/api/v1/jobs/extract-url`).
  - **Pass condition:** `pytest` verifies requests within quota return `200` and exceeding the threshold returns `429` with `Retry-After`.

- [x] **4.2 Transactional Email, Forgot/Reset Password & Email Verification (`integrations/mailer.py`, `auth_service.py`, `auth.py`, `forgot-password/page.tsx`, `reset-password/page.tsx`)**
  - Add a pluggable mailer (`mailer.py`) supporting **Resend API** (`RESEND_API_KEY`) and **SMTP**, with safe dev-mode logging when unconfigured.
  - Implement token-hashed (SHA-256) expiring flows:
    - `POST /api/v1/auth/forgot-password` + `POST /api/v1/auth/reset-password` (revokes all old refresh tokens)
    - `POST /api/v1/auth/verify-email` + resend verification button in `/app/settings`
  - Add `/forgot-password` and `/reset-password` Next.js pages and link *"Forgot password?"* from `/login`.
  - **Pass condition:** `pytest` verifies full forgot → reset password flow invalidates old password & old refresh tokens and allows login with the new password.

- [x] **4.3 Google & GitHub OAuth 1-Click Login (`auth.py`, `auth_service.py`, `config.py`, `login/page.tsx`, `signup/page.tsx`)**
  - Implement OAuth2 PKCE / `state`-verified callback endpoints (`GET /api/v1/auth/oauth/{provider}/start` and `/callback` for `google` and `github`), linking cleanly by verified email or creating a new `User` + `UserProfile` + `ExperienceGraph`.
  - Add **"Continue with Google"** and **"Continue with GitHub"** buttons on `/login` and `/signup` (gracefully hidden/disabled when OAuth env vars are not set, so local dev never breaks).
  - **Pass condition:** `pytest` mocks the OAuth provider token/userinfo exchange and verifies new user creation, existing email linking, invalid `state` rejection (`400`), and issued JWT session.

- [x] **4.4 GDPR Data Export, Delete Account & Production Security Headers (`profile.py`, `auth.py`, `settings/page.tsx`, `infra/nginx.gateway.conf`)**
  - Add `GET /api/v1/account/export` (returns a downloadable JSON/ZIP archive of the user's profile, ExperienceGraph, tailored kits, applications, answers, and interviews).
  - Add `DELETE /api/v1/account` (requires password or explicit `"DELETE"` confirmation; purges DB records, S3/RustFS objects, and cancels any active Stripe subscription).
  - Add **"Export My Data"** and **"Danger Zone: Delete Account"** sections to `/app/settings`.
  - Harden `infra/nginx.gateway.conf` with `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and `client_max_body_size 15m`.
  - **Pass condition:** `pytest` verifies export returns all user data and `DELETE /api/v1/account` removes the user + invalidates tokens so subsequent API calls return `401`.

---

## Phase 5 — High-Converting Public Demo, Free SEO Tools & Multi-Industry Landing Page
*Why users pay: Users who experience an "aha!" moment in 60 seconds without creating an account convert at 3–5× higher rates.*

- [x] **5.1 Real 60-Second Public Demo (`/start` + `POST /api/v1/tools/instant-preview-file`)**
  - Add `POST /api/v1/tools/instant-preview-file` accepting real PDF/DOCX/TXT upload + target Job Description (or preset).
  - Replace hardcoded `"Zen Nguyen"` defaults with a **Multi-Industry Sample Switcher** (*Software Engineer*, *Retail & Store Operations*, *Healthcare / Nursing*, *Sales & Marketing*).
  - Render a **real 1-page tailored resume preview iframe**, **real side-by-side bullet diffs**, and **honest ATS matched/missing skills** (removing the fake Stripe/Vercel match cards).
  - Persist uploaded CV text + JD in `sessionStorage` so clicking **"Save & Unlock Full Workspace"** carries them seamlessly through `/signup` and auto-populates Resume Studio.
  - **Pass condition:** `pytest` verifies `/instant-preview-file` with an uploaded PDF/TXT returns valid tailored HTML + bullet diffs + honest ATS scores; `tsc --noEmit` passes.

- [x] **5.2 Upgrade Public Free SEO Tools (`/tools` + `tools.py`)**
  - Wire real `ModelRouter` LLM rewriting (with clean offline fallback) into `POST /api/v1/tools/bullet-rewriter` for any industry/role.
  - Upgrade the `/tools` Cover Letter tab with Candidate Name, Target Role, Target Company, Tone selector, and a real **Download 1-Page Formal PDF** button.
  - Upgrade the `/tools` ATS Keyword Checker to accept PDF/DOCX upload in addition to pasted text, displaying missing vs matched skills cleanly.
  - **Pass condition:** `pytest` verifies all `/api/v1/tools/*` routes including cover-letter PDF output and file-based ATS scan; `tsc --noEmit` passes.

- [x] **5.3 Multi-Industry Landing Page, Legal Pages & SEO (`page.tsx`, `pricing/page.tsx`, `privacy/page.tsx`, `terms/page.tsx`, `sitemap.ts`, `robots.ts`)**
  - Rewrite `/` landing page copy to highlight **Multi-Industry Fact-Grounded Tailoring** (Tech, Retail/Ops, Finance, Healthcare, Internships), **1-Page Auto-Fit PDF + Formal Cover Letters**, **Guided 1-Click Apply + Chrome Extension**, and an interactive Before/After Resume comparison visual (removing IT-only Stripe copy & fake Auto-Apply promises).
  - Add real `/privacy` (Privacy Policy) and `/terms` (Terms of Service) pages (mandatory for Stripe & Google OAuth verification) linked from the footer, `/signup`, and `/pricing`.
  - Add Next.js `app/sitemap.ts`, `app/robots.ts`, and rich OpenGraph/Twitter metadata in `app/layout.tsx`.
  - **Pass condition:** `npx tsc --noEmit` and `npm run build` succeed and generate static routes for `/`, `/pricing`, `/start`, `/tools`, `/privacy`, `/terms`, `/sitemap.xml`, `/robots.txt`.

---

## Phase 6 — Multi-Industry Job Discovery, Guided 1-Click Apply & Production Chrome Extension
*Why users pay: Saving hours every week finding jobs and filling repetitive Workday/Greenhouse forms turns SmartResume from a one-time resume tool into a recurring monthly habit.*

- [x] **6.1 Multi-Industry Job Search, Bookmarks & Saved Searches (`jobs.py`, `matching_service.py`, `db/models.py`, `jobs/page.tsx`)**
  - Add job bookmarking (`POST /api/v1/jobs/{match_id}/bookmark`, filter tab **Saved Jobs**) and **Saved Searches** (`GET/POST/DELETE /api/v1/jobs/saved-searches` storing query, location, remote flag, industry preset).
  - Add multi-industry Quick Search Presets (*Software & Data*, *Retail & Operations*, *Customer Support & Sales*, *Finance & Accounting*, *Healthcare*, *Co-op & Internships*) and clean work-mode/salary badges on job cards.
  - **Pass condition:** `pytest` verifies bookmarking and CRUD on saved searches; `tsc --noEmit` passes.

- [x] **6.2 Transparent Guided 1-Click Apply Workflow (`apply_service.py`, `jobs.py`, `review-queue/page.tsx`)**
  - Replace fabricated `"SUBMITTED"` local text receipts for unconfigured external ATS portals with a transparent **Guided Apply** flow:
    - Generates pre-filled **Copyable Screening Answers** (Work Auth, Location, Salary, *"Why this company?"*, *"Tell me about a relevant project"*) grounded in the user's Answer Library + ExperienceGraph + JD.
    - Provides a clean 3-step Apply Drawer in `/app/review-queue`: **1) Download Tailored Resume & Cover Letter PDFs → 2) Open Job Portal & Copy Answers → 3) Mark as Applied** (records `APPLIED` application linked to the exact tailored kit & timestamp).
  - **Pass condition:** `pytest` verifies `approve_and_submit` does not fabricate external ATS submission receipts unless real ATS credentials exist, and `mark-applied` links the kit & job cleanly to `Application`.

- [x] **6.3 Production Chrome Extension (`apps/extension/`, `auth.py`, `settings/page.tsx`)**
  - Add **Personal Extension API Token** generation/revocation (`POST /api/v1/auth/extension-token`) in `/app/settings` so users connect the Chrome Extension with one click (instead of copying raw short-lived JWTs).
  - Update `apps/extension/manifest.json` host permissions for `https://smartresume.dev/*`, `*.myworkdayjobs.com`, `*.greenhouse.io`, `jobs.lever.co`, `jobs.ashbyhq.com`, `linkedin.com/jobs/*`, and `indeed.com/*`.
  - Upgrade `apps/extension/content.js` & `popup.js` with:
    1. Smart form autofill (Name, Email, Phone, LinkedIn, GitHub, Portfolio, Location, Work Authorization, and fuzzy-matched Answer Library questions).
    2. **"Send This Job to SmartResume"** button that extracts the active tab's JD and opens `/app/resumes?import=...` for instant 1-click tailoring.
  - **Pass condition:** `pytest` verifies extension token creation, auth acceptance on `/api/v1/profile` & `/api/v1/answers`, and revocation; `manifest.json` validates as valid JSON MV3.

---

## Phase 7 — Real Smart Reply Inbox, Interview Coach v2 & Application Analytics
*Why users pay: Supporting the entire funnel — from tailoring → applying → tracking replies → acing the interview — justifies a higher tier and keeps retention high.*

- [x] **7.1 Real Inbound Email Webhook & Forwarding (`inbox_service.py`, `inbox.py`, `inbox/page.tsx`)**
  - Add `POST /api/v1/inbox/webhook/inbound` supporting Cloudflare Email Routing Workers / Resend Inbound payloads verified via `X-SmartResume-Webhook-Secret` HMAC signature.
  - Automatically classify inbound recruiter emails (`INTERVIEW`, `ASSESSMENT`, `OFFER`, `REJECTION`, `FOLLOW_UP`), update the matching `Application` status on the Kanban board, forward the original message to the user's personal email via `mailer.py`, and generate a 1-click **AI Draft Reply** (e.g. confirming interview times or thanking the recruiter).
  - Move the existing *"Simulate Stripe Invite"* button into a clearly labeled collapsible **Sandbox / Test Mode** panel in `/app/inbox`.
  - **Pass condition:** `pytest` verifies valid HMAC inbound payload classifies an interview email, updates the `Application` stage, and creates an AI reply draft; invalid HMAC returns `401`.

- [x] **7.2 Interview Coach v2: History, Job-Linked Prep, Voice & Thank-You Emails (`interview_service.py`, `interview.py`, `interview/page.tsx`)**
  - Load and switch between past sessions from `GET /api/v1/interviews` on page load + add **"New Mock Interview"** with an optional **Tailored Kit Picker** (tailors technical & behavioral questions directly to the real JD & candidate's tailored resume).
  - Render `evaluation.strengths`, `evaluation.improvements`, and a concise **Model STAR Answer** on every graded turn.
  - Add optional **Voice Input** (browser Web Speech API mic toggle) for realistic spoken practice, plus a **"Generate Post-Interview Thank-You Email"** button grounded in the session transcript.
  - **Pass condition:** `pytest` verifies creating a kit-linked interview session + thank-you email generation; `tsc --noEmit` passes.

- [x] **7.3 Applications Kanban v2 & Dashboard Conversion Analytics (`jobs.py`, `apply_service.py`, `applications/page.tsx`, `app/page.tsx`)**
  - Upgrade `GET /api/v1/applications` to include `kit_id`, `apply_url`, `notes`, `next_followup_at`, and `has_cover_letter`, plus `PATCH /api/v1/applications/{id}` (notes, follow-up date, stage) and `DELETE /api/v1/applications/{id}`.
  - Add **Export CSV**, direct **Open Portal**, **Download Tailored PDF**, **Notes & Follow-Up Date**, and **Delete/Archive** on `/app/applications`.
  - Upgrade `/app` Dashboard with a visual **Job Search Conversion Funnel** (Tailored → Applied → Interview → Offer), upcoming follow-up reminders, and a real onboarding progress checklist (Master CV uploaded → First Job Tailored → First Cover Letter → First Application Tracked).
  - **Pass condition:** `pytest` verifies application CRUD + `kit_id`/`apply_url`/`notes` fields + CSV export endpoint; `tsc --noEmit` passes.

---

## Phase 8 — Mobile UX, Background Jobs, Production Ops & Full Regression Suite
*Why users pay: Fast mobile access, zero silent outages, automated backups, and rock-solid CI keep churn near zero.*

- [x] **8.1 Mobile-Responsive Workspace & Split-View Polish (`app/layout.tsx`, `jobs/page.tsx`, `resumes/page.tsx`, `cover-letters/page.tsx`)**
  - Add a responsive mobile top header bar + slide-over navigation drawer (`< lg`) with all 12 workspace links, credit/plan meter, theme toggle, and logout.
  - Ensure Jobs Split View, Resume Studio, and Cover Letters stack cleanly on mobile viewports (`375px`–`768px`) with tab toggles between list and preview.
  - **Pass condition:** `npx tsc --noEmit` and `npm run build` pass across all routes with zero layout/hydration errors.

- [x] **8.2 Background Worker Jobs & Daily Job/Follow-Up Digests (`apps/workers/worker.py`, `docker-compose.yml`)**
  - Wire real `arq` + Redis scheduled background jobs in `apps/workers/worker.py` for:
    1. Daily Saved-Search Job Digest email (sends top new matches via `mailer.py` when enabled in Preferences).
    2. Application Follow-Up Reminders (notifies users when `next_followup_at <= today`).
    3. Nightly cleanup of expired password-reset tokens & orphaned temporary files.
  - Add an optional `worker` service to `docker-compose.yml` sharing the `smartresume-api` image.
  - **Pass condition:** `pytest` unit-tests the worker job functions directly against SQLite + mock mailer, and `docker compose config` validates cleanly.

- [x] **8.3 Production Observability, Deep Readiness & Automated Legion 5 Backups (`api/v1/health.py`, `main.py`, `infra/scripts/backup.sh`)**
  - Upgrade `/api/v1/health/ready` to check PostgreSQL, Redis, RustFS/S3 connectivity, and configured AI provider readiness (without exposing secrets).
  - Add structured request logging middleware (`method`, `path`, `status`, `duration_ms`, `request_id` header `X-Request-ID`).
  - Create `infra/scripts/backup.sh` (automated `pg_dump` + RustFS snapshot tarball with 14-day rotation + optional rclone/offsite sync instructions) and document the 1-line Legion 5 `cron` setup.
  - **Pass condition:** `pytest` verifies `/api/v1/health/ready` and `X-Request-ID` header; `bash -n infra/scripts/backup.sh` exits `0`.

- [x] **8.4 Comprehensive SaaS Regression Test Suite (`apps/api/tests/`)**
  - Ensure automated `pytest` coverage across every critical paid-SaaS path:
    1. Clean CV replace + `DELETE /experience-graph` + `PUT /experience-graph` editor.
    2. Inline tailored resume edit (`PATCH /payload`) + live ATS rescore + Application Packet `.zip`.
    3. Multi-industry (`swe`, `retail_ops`, `healthcare`) tailoring & zero noisy stopword missing skills.
    4. Formal 1-page Cover Letter PDF/DOCX/HTML & Hosted Resume toggle/analytics.
    5. Stripe webhook signature/idempotency + Free vs Pro quota enforcement (`402`).
    6. Redis rate limiter (`429`), Forgot/Reset password, OAuth mock callback, GDPR export & account deletion.
    7. SSRF-safe Job URL extractor & Inbound Email HMAC webhook.
  - **Pass condition:** `cd apps/api && .venv/bin/ruff check src tests && .venv/bin/pytest -q` AND `cd apps/web && npx tsc --noEmit && npm run build` all pass with **0 errors**.
