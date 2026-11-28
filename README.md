# SmartResume (`smartresume.dev`)

A transparent, fact-grounded, agent-native AI career automation platform engineered from scratch to outperform AIApply — built with **FastAPI**, **PostgreSQL 16 + `pgvector`**, **Redis + ARQ**, **RustFS / Cloudflare R2**, **Next.js 15 (React + Tailwind v4)**, a **Remote MCP Server (`/mcp`)**, and a **Manifest V3 Chrome Extension**.

## Documentation
- Master Architecture & Roadmap: [`docs/SMARTRESUME_MASTER_ARCHITECTURE.md`](docs/SMARTRESUME_MASTER_ARCHITECTURE.md)
- Competitive Teardown: [`docs/AIAPPLY_COMPETITIVE_TEARDOWN.md`](docs/AIAPPLY_COMPETITIVE_TEARDOWN.md)

## Quick Start (Full Stack Locally)

```bash
# 1. Copy environment template (add GEMINI_API_KEY or OPENAI_API_KEY when ready — works offline too!)
cp .env.example .env

# 2. Boot PostgreSQL 16 (pgvector), Redis 7, and RustFS (S3/R2-compatible)
make dev-infra

# 3. Run Alembic migrations
make migrate

# 4. Terminal 1 — Start FastAPI backend (Swagger: http://localhost:8000/docs, MCP: /mcp, /llms.txt)
make api

# 5. Terminal 2 — Start Next.js 15 React frontend (http://localhost:3000)
make web

# 6. Optional Terminal 3 — Start Redis + ARQ distributed workers
make worker
```

## Loading the Chrome Extension (Tier-3 Workday / LinkedIn Handoff)
1. Open `chrome://extensions` and enable **Developer mode**.
2. Click **Load unpacked** and select `apps/extension/`.

## Verification
```bash
make lint   # ruff check
make test   # pytest (full end-to-end backend suite, zero network required)
cd apps/web && npm run build
```
