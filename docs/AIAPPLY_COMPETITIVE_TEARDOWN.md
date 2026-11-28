# AIApply (`aiapply.co`) — Complete Live Product, UI/UX, Funnel & Business Teardown

> [!NOTE]
> **Verification Status:** Enriched with a **live Google Chrome DOM & visual crawl** across `https://aiapply.co/`, its public feature pages, `/app/jobs`, `/llms.txt`, `/terms-of-service`, `/partners`, `/coaches`, `/affiliates`, `/students`, `/tools`, and the full 46-step pre-auth onboarding quiz (`/product/auto-apply/form`, stopped cleanly at the Step 45 email/OAuth gate), combined with external user sentiment & pricing tier research.

---

## 1. Site Architecture & Product Ecosystem

AIApply is built as a **funnel-first, multi-channel SaaS machine**: programmatic SEO + 40+ free micro-tools + AI chat MCP distribution at the top, a 46-step Noom-style profiling quiz in the middle, an 11-module unified dashboard shell at the core, and B2B white-label / viral student / recurring affiliate loops for expansion.

```mermaid
flowchart TD
    A["Acquisition Layer (SEO, 13 Locales, Compare Pages, 40+ Free Tools)"] --> B["Homepage (aiapply.co) + Promo Banner"]
    A2["AI Chat Distribution (MCP Server /mcp: ChatGPT, Claude, Gemini)"] --> E
    B --> C["46-Step Narrative Onboarding Quiz (/product/auto-apply/form)"]
    C --> D["Step 45 Auth Gate (Google OAuth / Email) + Hidden Paywall (Stripe)"]
    D --> E["Core App Shell (11-Module Left Sidebar)"]

    subgraph CoreApp ["Core App Modules (Observed on /app/jobs)"]
        E --> M1["Auto Apply Dashboard + Preferences + Answer Library"]
        E --> M2["Job Search (1M+/mo scraper) + Saved Jobs"]
        E --> M3["Application Kits + Resumes + Cover Letters"]
        E --> M4["Interview Buddy (Desktop Stealth App) + Mock Interviews"]
        E --> M5["Dedicated AIApply Reply Inbox (Interview/Assessment/Rejection)"]
    end

    subgraph Expansion ["Distribution & B2B Sub-Brands"]
        G1["White-Label Partners (/partners) & Career Coaches (/coaches)"]
        G2["Affiliates (20%-30% Recurring) & Student Referral (40% Off)"]
        G3["Sub-Brands: hire.aiapply.co, labs.aiapply.co, download.ai"]
    end
```

### 1.1 Exact Navigation & Full Sitemap

* **Top Promo Banner (PostHog A/B experiment `exp-bfcm-homepage-banner`):** Full-width dark bar (`#0d0b14`, `40px` height) — **`BLACK FRIDAY`** (purple-pink-rose gradient) + `30% off your AiApply plan` -> `/product`.
* **Homepage Floating Pill Navbar (`#home-nav` / `#nav-inner`):**
  * Transitions to frosted glass on scroll (`rgba(255,255,255,0.5)`, `backdrop-filter: blur(12px)`, pill radius).
  * Left: `aiApply*` logo + live-ticking counter pill with 3 overlapping avatars & pulsing emerald dot (`751,482+ Interviews Landed`).
  * Right: **13-Locale Language Selector** (`EN`, `DE`, `ES`, `SK`, `PT`, `EN-GB`, `FR`, `CS`, `AR`, `RU`, `UK`, `SV-SE`, `IT`), `Log in` (`/signin?from=navbar`), `Sign up` (primary `#6850FA` pill -> `/product`).
* **Subpage Navbar:** Logo + Language Selector + **`AI Tools` dropdown (6 items)** (`Auto Apply`, `Interview Buddy`, `AI Resume Builder`, `AI Cover Letter Builder`, `AI Mock Interview`, `AI Resume Scanner`) + `Dashboard` (`/app`).
* **Complete 6-Column Footer Sitemap (`max-w-7xl`):**
  * **Col 1 — Brand, Legal & AI Chat Connectors:** Logo, locale selector, Privacy Policy, Terms of Service, Do Not Sell/Share, `Student discount` (`/students`), **Google Cloud Partner** badge, and **"Use AIApply in your AI chat"** icon links for **ChatGPT** (AIApply MCP), **Claude** (`claude.ai/customize/connectors/id/aiapply`), **Gemini**, **Grok**, and **Perplexity**.
  * **Col 2 — `TOOLS` (10):** `/auto-apply`, `/cover-letter-generator`, `/resume-builder`, `/ai-job-interview`, `/interview-answer-buddy`, `/resume-translator`, `/app/jobs`, `/resume-builder/from-linkedin`, `/ai-resume-scanner`, `/tools`.
  * **Col 3 — `RESOURCES` (3):** `/resume-examples`, `/careers`, `/llms.txt` (`AI Information`).
  * **Col 4 — `BUSINESSES` (5) & `COMPARE` (7):**
    * Businesses: `/partners` (White Label), `/coaches` (For Career Coaches), `/affiliates`, `hire.aiapply.co` (Hire Talent), `labs.aiapply.co` (Human Data Labs).
    * Programmatic Competitor SEO: `/compare/aiapply-vs-{careerflow,finalroundai,huntr,lazyapply,loopcv,sonara,teal}`.
  * **Col 5 — `COMPANY`:** `/is-aiapply-legit`, `/reviews`, `careers.aiapply.co`, `hello@aiapply.co`, UK entity block (`AIApply Ltd | Company No. 15200716 | Leicester, UK`).
  * **Col 6 — `BLOG`:** 5 featured SEO guides + `/blog`.
  * **Socials:** Facebook, Instagram (`@aiapply.co`), X (`@aiapplyco`), TikTok (`@aiapply.co`), LinkedIn (`/company/getaiapply`).

---

## 2. Homepage Anatomy (`https://aiapply.co/`, ~13,782px tall)

1. **Promo Strip (`y=0`, `40px`):** Dark `#0d0b14` Black Friday 30% off banner.
2. **Hero Section (`y=40`, `1000px`):**
   * Curved lavender-to-rose radial wash (`border-radius: 0 0 400px 400px`).
   * Pill badge: `🏆 76% of users get an interview in first 10 days`.
   * H1 (`48px`, `Outfit`): `Stop Applying for Weeks` (black 400) / `Start Interviewing in Days` (purple-pink-rose gradient 600).
   * Primary CTA: `Start now →` (`#6850FA` pill -> `/product`).
   * Trust marquee (`@keyframes logo-scroll`): FedEx, Amazon, Coinbase, Spotify, Microsoft (+ Meta, SpaceX).
   * **Interactive Split-Pane Match Card Widget:** Cycles through Salesforce (76/100 Good fit), Meta (92/100 Excellent fit), JPMorgan Chase (89/100), HubSpot CMO (95/100 Perfect fit). Left pane shows role/salary/location/seniority pills; right pane shows `✨ Why this is a good fit` with green `✓` / red `✗` checklist and score pill. Periodically overlays `⚡ It's an Interview! Meta wants to meet you.`, sitting above a live-scrolling ticker of fresh job cards (`Stripe · 2 min ago`, `Netflix · 8 min ago`, `Tesla · 15 min ago`).
3. **3-Pillar Bento Showcase (`y=1040`, `1134px`):** H2 `You are 80% more likely to get a job faster if you use AIApply`.
   * **PREPARE (AI Resume Creator):** `Loved by 2,064,348 users` + animated "Steve Jobs" resume card with glowing purple-pink prompt bar typing `"Make it less wordy|"`.
   * **APPLY (Auto Apply To Jobs):** `372,241+ roles applied to` + animated status feed (`Applying Now...`, `Applied`, `Pending`).
   * **SUCCEED (Interview Buddy, full-width):** `4.7 • 387 Ratings` + macOS wallpaper backdrop showing translucent floating desktop overlay (`Answer ⌘A`, `Reset ⌘R`, stop icon, live-streaming answer card).
4. **6-Card Capabilities Grid (`y=2173`–`3349px`):** 3×2 grid — Auto Apply, AI Resume Builder, AI Cover Letter, AI Interview Practice, Interview Buddy, `20M+ Jobs. All in One Place.`
5. **Mid-Page Conversion Band (`y=3389`–`3725px`):** Decorative SVG divider + `We help job seekers succeed` + `Start now`.
6. **Trustpilot Masonry Wall (`y=3853`–`8897px`):** `2,064,348+ experienced job seekers` — 4-column CSS masonry (`lg:columns-4`) with **75 Trustpilot review cards**.
7. **Resume Examples Gallery (`y=8978`–`10142px`):** 6 pastel-gradient mini-resume cards (Django Dev, Performance Marketing, Revenue Analyst, HR Officer, Sales Exec, Fintech PM) -> `/resume-examples`.
8. **Free Tools Showcase (`y=10142`–`11184px`):** 6 featured free tools + `Explore all free tools` (`40+ free tools` -> `/tools`).
9. **Careers Exploration Card (`y=11184`–`11474px`):** `EXPLORE — Careers` -> `/careers`.
10. **FAQ Accordion (`y=11602`–`13082px`):** 20 DaisyUI `.collapse-arrow` Q&As covering GPT-4/GPT-5 engine, ATS safety, credit packs, cancellation/refunds, exports, and privacy.
11. **Mobile Sticky CTA (`#floatingCTA`):** Fixed bottom translucent white bar (`< lg`).

---

## 3. Exact UI & Design System Tokens (Computed from Live DOM)

| Token Category | Observed Live Value |
| :--- | :--- |
| **CSS Stack** | **Tailwind CSS v4** (`oklch`/`oklab` colors) + **DaisyUI** (`btn-primary`, `collapse-arrow`, `bg-base-200`) |
| **Theme** | **Light-only** consumer SaaS (single dark `#0d0b14` promo banner at top) |
| **Page Canvas / Surface** | Canvas: `oklch(0.96 0 0)` (`#f2f2f2`) · Cards: `#ffffff` and `oklch(0.98 0 0)` |
| **Primary Brand Purple** | **`#6850FA`** (`rgb(104, 80, 250)`) with 3D glossy inset shadow (`rgba(255,255,255,0.25) 0 2px 2px inset, rgba(87,67,209,0.66) 0 -2px 0 inset`) |
| **Brand Accent Gradient** | `linear-gradient(to right, purple-600, pink-500, rose-500)` (`oklch` 302° -> 354° -> 16°) |
| **Ink Hierarchy** | Primary: `#000000` (`oklch(0 0 0)`) · Secondary: `70%` black · Muted: `50%` black |
| **Semantic Accents** | Emerald (`oklch(0.723 0.219 149.579)`) for live dots/checkmarks/Search CTA · Soft mint pills · Amber (`Pending`) · Rose/Red (`✗` gap) |
| **Typography** | **`Outfit`** variable (`100–900`, headings & body) + `Caveat` (handwritten accents). H1 `48px/1.1`, H2 `36–48px`, Body `16px/24px`, CTA `18px/600` |
| **Layout & Radii** | Custom CSS subgrid (`75rem` / `1200px` centered; footer `1280px`). Pill buttons `400px`, bento cards `24–36px`, inner cards `12–16px` |
| **Motion Tokens** | `--anim-duration-fast: .15s` to `.5s`, spring easing `cubic-bezier(.68,-.55,.265,1.55)` |

### 3.1 Real In-App Shell (Observed Live on Public `/app/jobs`)
* **Left Collapsible Icon Sidebar (`#ffffff`) — 11 Modules:**
  1. `Dashboard` (`/app/auto-apply`)
  2. `Job Search` (`/app/jobs`)
  3. `Saved Jobs` (`/app/jobs/saved`)
  4. `Answer Library` (`/app/auto-apply/preferences?tab=answer-library`)
  5. `Preferences` (`/app/auto-apply/preferences`)
  6. `Application Kits` (`/app/job-hub`)
  7. `Resumes` (`/app/resumes`)
  8. `Cover Letters` (`/app/cover-letter`)
  9. `Interview Buddy` (`/app/interview-buddy`)
  10. `Mock Interviews` (`/app/interview`)
  11. `Help Center` (`support.aiapply.co/en/`)
* **Job Search Workspace (`/app/jobs`):** Rounded white container, pill search bar + emerald `Search` pill, filter dropdowns (`Work mode`, `Skills`, `Company`, `Seniority`, `Most Relevant`), light-gray job cards with `#6850FA` `✨ Auto Apply` pill or direct external ATS link (`jobs.lever.co`, company portals).
* **Auto Apply Dashboard Layout (from `/auto-apply`):** Status pill (`Applying Now`), 2 KPI cards (`Applications Submitted`, `Job Matches Found`), 4-column table (`Company Name` + `Applied`/`Review` badge, `Job Posting` + numeric Match Score `88–96`, `Updated At`, `Action: Open`).

---

## 4. Core Features, Free Tools & Technical Differentiators

### 4.1 Core Product Suite
* **Auto Apply (`/auto-apply`):**
  * **3 Operation Modes (ToS §15):** *Manual / Review Mode* (approve each match), *Hybrid Mode* (auto-applies to high-fit roles, queues lower-fit for review), and *Auto Mode* (continuous automated submissions).
  * **Dedicated AIApply Reply Inbox:** Receives employer responses and auto-classifies them into **Interview invitation**, **Assessment**, and **Rejection**.
  * **Answer Library:** Pre-fills recurring ATS screening questions (visa, relocation, notice period, demographic/custom prompts).
  * **Credit Mechanics:** 1 credit = 1 tailored application; **credits never expire**.
* **AI Resume Builder (`/resume-builder`):** Live interactive split-pane editor right on the landing page with **3 ATS templates** (`Harvard`, `Modern`, `Classic`), LinkedIn import (`/resume-builder/from-linkedin`), JD-tailoring, Resume Translator (`/resume-translator`), export to **PDF / DOCX / TXT**, and shareable hosted resume URLs.
* **AI Cover Letter Generator (`/cover-letter-generator`):** Live no-signup generator right on the page (JD up to 6,000 chars, experience up to 2,000 chars, Tone selector: `Professional`, `Friendly`, `Confident`; sign up required only to save/download).
* **Interview Buddy (`/interview-answer-buddy`):** Standalone **Windows & macOS desktop co-pilot** for Zoom, Google Meet, and Teams. Features **Stealth Mode** (hidden during screen sharing), hotkeys (`⌘A` Answer, `⌘R` Reset), and raw audio discarded post-transcription. Uses its own quiz funnel (`/product/interview-buddy/form`).
* **Mock Job Interview (`/ai-job-interview`):** Interactive lead-gen preview ("Question 1 of 10") + role-specific AI mock interviews with STAR framework feedback.
* **Job Board (`/app/jobs`):** Live scraper claiming **1M+ jobs indexed/month** (marketing cites 20M+ listings across 8,000+ sources).
* **AI Resume Scanner (`/ai-resume-scanner`):** Free ATS compatibility checker (claims 50+ ATS systems; uploaded scan data purged within 24 hours).

### 4.2 Major Technical Differentiator: Public Remote MCP Server (`/mcp` & `/llms.txt`)
AIApply exposes a **public remote Model Context Protocol (MCP) server** at `https://aiapply.co/mcp` (**Streamable HTTP + OAuth 2.1 PKCE**) with official **ChatGPT** and **Claude** connectors and **14 callable tools**:
* *Read / Discovery:* `search_jobs`, `list_review_jobs`, `list_applications`, `preview_application`, `get_auto_apply_preferences`, `open_auto_apply_preferences`, `get_credits_summary`, `get_setup_status`, `list_unread_mail`
* *Write / Action:* `apply_to_job`, `submit_application`, `pause_resume_applications`, `add_resume`, `save_auto_apply_setup`

### 4.3 Programmatic SEO Free Tools Hub (`/tools`, powered by Outrank.so)
40+ zero-signup utilities driving organic top-of-funnel traffic:
* *Core Career Tools:* Resume ATS Checker, AI Resume Optimizer, Cover Letter Checker, Follow Up Email Generator, Interview Question Generator, STAR Method Generator, Salary Estimate Calculator, Freelance Rate Calculator, Job Offer Comparison Calculator, Skills Gap Analysis, LinkedIn Headline & Summary Writers, Readability/Tone/Grammar Checkers, Browser-Local Job Tracker.
* *Niche Vertical Builders:* Programmatic industry pages (HVAC, Pilot, Bartender, HHA, Dental, Landscaping, etc.).

---

## 5. Complete 46-Step Pre-Auth Onboarding Quiz (`/product/auto-apply/form`)

Every homepage CTA (`Start now`, `Sign up`, `BLACK FRIDAY 30% off`) routes to this **46-step Noom-style persuasion + profiling funnel** (`?step=0` to `?step=45`, centered white option cards on off-white canvas with a 5-node segmented progress bar):

1. **Phase 1 — Status & Urgency (`step=0`–`4`, 0–14%):** Work status, search urgency, hunt duration -> Social-proof chart interstitial (*"65% find a job in month 1"*) -> *"200M jobs analyzed for 2,064,348 users"*.
2. **Phase 2 — CV & AI Framing (`step=5`–`7`, 17–28%):** Upload CV or build later, career goals multi-select, prior AI tool usage -> 4-bullet AI value interstitial.
3. **Phase 3 — Hard Matching Filters (`step=8`–`14`, 31–50%):**
   * Work type (Full-time / Part-time / Contract / Internship).
   * **Minimum Annual Salary** (IP-localized currency selector `USD/GBP/EUR/CAD/AUD/INR` + slider).
   * Work mode (Remote / Hybrid / In-office) + branching emotional question (*"What do you like most about remote?"*).
   * **Remote Countries** (up to 50 countries grouped by timezone + quick region chips).
   * **Granular Work Authorization Matrix** (14 US visa statuses: H-1B, H-4 EAD, OPT, TN, O-1, L-1, L-2S, DACA, EAD C09, E-3, etc.; 7 Canada statuses incl. PGWP, LMIA; with bulk apply or per-country overrides).
4. **Phase 4 — Candidate Background (`step=15`–`22`, 50–72%):** Target job titles with **live title validation** (`"Checking 'Software Engineer'..."`), education level (7 tiers), years of experience (`0–1` to `20+`), seniority (`Entry` -> `VP/C-level`), openness to lower-level roles (+ `"2x more opportunities"` nudge), prior hunt recency & strategies tried.
5. **Phase 5 — Pain Amplification & "Yes-Ladder" (`step=23`–`44`, 75–100%):** Alternates emotional *"Do you relate?"* Yes/No questions (`"Every LinkedIn job already has 200+ applicants"`, `"90% of applying is repetitive data entry"`) with market-anxiety stat cards (`"57% of remote jobs get 300+ apps in 24h"`, `"80% of listings aren't active"`, `"We scan 8,000+ sources daily"`), plus culture/team/company-size preferences and an animated *"Matching you with jobs..."* loading screen (`step=44`).
6. **Phase 6 — Lead Capture Gate (`step=45`, 100%):** *"Where should employers reach you?"* -> `Continue with Google` or `Email address` + Terms checkbox -> **Paywall & Stripe Checkout hidden behind auth.**

---

## 6. Pricing, Payments, Legal Gaps & Growth Loops

### 6.1 Pricing & Monetization Architecture
* **Hidden Public Pricing:** `https://aiapply.co/pricing` **redirects to `/`**. Exact live checkout prices are shown only after completing the 46-step quiz + registration (enabling dynamic/geo pricing and promo experiments).
* **Observed Modular Pricing Structure (from ToS, FAQ, Partner mockups & user reports):**
  * **Free Tier:** Limited job board, ATS scanner, free tools, sample cover letters (sign up to save/download). No free trial for paid tiers.
  * **Job Scout** *(formerly Search Only)*: ~\$12/mo — keeps job matching & dashboard active without Auto-Apply credits.
  * **Toolkit / Premium Subscription:** ~\$29/mo or \$144/yr (partner mockups also show \$19/mo Basic & \$39/mo Pro tiers) — Resume Builder, Cover Letter, Application Kit, Mock Interviews.
  * **Auto-Apply Credits / Subscriptions:** Sold separately or in bundles (1 credit = 1 submission; packs of 100 / 250 / up to 750/qtr, roughly \$49–\$99/mo or \$199/qtr; tailoring add-ons reported at +\$12/mo each). **Credits never expire.**
  * **Interview Buddy (Desktop):** ~\$19/mo or \$99/yr (standalone or bundled in top tiers).
  * **Blended Real Cost (ARPU):** Affiliate calculator implies **~\$56–\$67/mo blended**, while stacked power users report **\$68–\$128+/mo**.
* **Payment Rails & Infrastructure:** **Stripe** checkout (PayPal for affiliate payouts); hosted on **Google Cloud (UK & Finland, EU GDPR)**; **PostHog EU Cloud** analytics.

### 6.2 Notable Marketing vs. Legal Discrepancies
* **Guarantee Gap:** Competitor comparison pages mention a *"hire-or-money-back guarantee on Pro"*, whereas binding **Terms of Service (§10 & §18)** explicitly state *"We do not guarantee interviews, offers, outcomes or timelines"*, waive the UK 14-day digital cooling-off period, classify Auto-Apply as **strictly non-refundable**, and limit refunds to verified technical bugs or accidental purchases reported within **30 minutes** with zero usage. Subscriptions auto-renew unless cancelled **24+ hours** beforehand.
* **Review Score Gap:** Hero/cards display `4.7/5` or `4.8/5 from 500,000+ reviews`, while `/is-aiapply-legit` cites their actual Trustpilot score: **4.3/5 from 1,965 reviews** (66% 5★, 11% 1★).

### 6.3 Growth Loops & B2B Revenue Streams
* **White-Label Partners (`/partners`):** Reseller dashboard (`\$2,840/mo` across 24 active licenses shown in mockup), custom branding, custom client tiers.
* **Career Coaches (`/coaches`):** Multi-client coach workspace with per-client monthly application allowances + top-ups, labeled reply inbox, re-application cooldown tracking, Answer Library pre-fill, and follow-up drafting.
* **Recurring Affiliate Program (`/affiliates`):** **20%** base -> **25%** (3+ paying referrals) -> **30% Elite** (10 new paying customers/mo for 2 consecutive months) + **\$25 activation bonus**. PayPal payouts (\$50 / \$100 min, 30-day hold).
* **Viral Student Discount (`/students`):** **40% off**, unlocked only by entering **3 friends' student emails** + your own.
* **Ecosystem Sub-brands:** `hire.aiapply.co` (recruiter/hiring side), `labs.aiapply.co` (Human Data Labs / RLHF contributor network), `download.ai` (newsletter).

---

## 7. How **TitanSwarm** Can Beat AIApply

Combining AIApply's real strengths with its documented user complaints (Reddit `r/jobs`, `r/cscareerquestions`, Trustpilot 1★ reviews, and ToS gaps), here is the blueprint for **TitanSwarm** to decisively beat it:

| Dimension | AIApply's Approach / Weakness | How **TitanSwarm** Wins |
| :--- | :--- | :--- |
| **Pricing & Trust** | `/pricing` redirects behind a 46-step quiz; unbundled subscriptions + credit add-ons (\$68–\$128/mo); marketing "guarantee" contradicted by strict no-refund ToS. | **100% transparent public pricing** on day 1, unified all-in tiers with clear non-expiring credits, one-click pause/cancel, and **automatic credit refund on failed/bounced/dead-link submissions**. |
| **Matching Precision** | Users complain of "spray-and-pray" mismatches burning credits on wrong salaries, locations, or expired postings. | **Deterministic Hard-Constraint Engine first** (salary floor, visa/work-auth matrix, remote/timezone, company blocklist, freshness check) **before** LLM scoring — plus a visible **Match Evidence Card** explaining every `✓` and `✗`. |
| **Human-in-the-Loop Control** | Low visibility into what the bot actually changed on the resume or submitted to employers. | **Swarm Review Queue with Side-by-Side Diff:** Show exact tailored resume diff vs. master profile, custom ATS answers pulled from Answer Library, confidence score, and 1-click *Approve / Edit / Skip* (plus Auto-Approve threshold slider). |
| **Anti-Slop Tailoring** | Generic rapid-fire LLM rewrites trigger ATS/recruiter AI-slop detection. | **Fact-Grounded Experience Graph:** Tailor bullets strictly by selecting/re-framing verified accomplishments & metrics from the user's structured graph (zero hallucinated skills) with natural submission pacing. |
| **ATS & Reply Ownership** | Cloud bots create employer accounts (Workday/Greenhouse) that lock candidates out of assessments; cancelled users lose history. | **Candidate-Owned Identity & Dedicated Smart Inbox:** Transparent credential/alias handoff for employer portals, automated reply classification (*Interview / OA / Follow-up / Rejection*) synced with the tracker, and **permanent free export/read access** to all history & resumes even after cancelling. |
| **Agent-Native Architecture** | Exposes a 14-tool MCP server (`aiapply.co/mcp`) as a bolt-on channel. | **Swarm-Native Multi-Agent Core from the ground up:** Specialized coordinated agents (Scout, Verifier/Freshness Checker, Tailor, ATS Form Filler, Inbox Classifier, Interview Coach) exposed cleanly via Web UI, CLI, **and** MCP/API. |
| **Onboarding UX** | 46-step marathon quiz creates friction/distrust before showing product value. | **Instant Value in <60 Seconds:** Drop a CV -> immediately see live scored job matches + a real tailored resume diff *before* asking for payment, while collecting detailed work-auth/Answer Library data progressively. |
