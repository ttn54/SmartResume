"""Public Remote MCP Server (Streamable HTTP JSON-RPC) + /llms.txt discovery endpoint."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.ai.tailor import scan_resume_ats
from smartresume.api.deps import get_app_settings, get_current_user, get_model_router, get_storage
from smartresume.config import Settings
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.integrations.storage import StorageBackend
from smartresume.services.apply_service import AnswerLibraryService, ApplyService
from smartresume.services.billing_service import BillingService
from smartresume.services.inbox_service import InboxService
from smartresume.services.matching_service import JobCatalogService

router = APIRouter(tags=["mcp"])

MCP_TOOLS = [
    {
        "name": "search_jobs",
        "description": "Search global jobs with deterministic hard-filter checks and MatchEvidence.",
        "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}}},
    },
    {
        "name": "list_review_queue",
        "description": "List tailored applications awaiting human approval with side-by-side diffs.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "queue_job_for_review",
        "description": "Generate a fact-grounded tailored resume kit and queue a job for review.",
        "inputSchema": {"type": "object", "properties": {"job_id": {"type": "string"}}, "required": ["job_id"]},
    },
    {
        "name": "approve_and_submit",
        "description": "Approve a reviewed application (reserves 1 credit; auto-refunds on failure or extension handoff).",
        "inputSchema": {"type": "object", "properties": {"match_id": {"type": "string"}}, "required": ["match_id"]},
    },
    {
        "name": "list_inbox_replies",
        "description": "Read classified employer emails from the user's @mail.smartresume.dev Smart Reply Inbox.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_credit_balance",
        "description": "Get the user's current plan, non-expiring credit balance, and double-entry credit audit trail.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_answers",
        "description": "List saved reusable answers in the user's ATS Answer Library.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "upsert_answer",
        "description": "Save a reusable ATS screening question and answer into Answer Library.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "question_text": {"type": "string"},
                "answer_text": {"type": "string"},
                "canonical_key": {"type": "string"},
            },
            "required": ["question_text", "answer_text"],
        },
    },
    {
        "name": "ats_scan",
        "description": "Run a zero-hallucination ATS keyword and formatting audit against a job description.",
        "inputSchema": {
            "type": "object",
            "properties": {"resume_text": {"type": "string"}, "job_description": {"type": "string"}},
            "required": ["resume_text", "job_description"],
        },
    },
]


class MCPRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: str | int | None = 1
    method: str
    params: dict = {}


@router.get("/llms.txt", response_class=PlainTextResponse)
async def llms_txt() -> str:
    return (
        "# SmartResume (https://smartresume.dev)\n"
        "> Fact-grounded, agent-native AI career automation platform.\n\n"
        "## Remote MCP Server\n"
        "- Endpoint: https://smartresume.dev/mcp (Streamable HTTP JSON-RPC + Bearer/OAuth2)\n"
        "- Tools: search_jobs, list_review_queue, queue_job_for_review, approve_and_submit, "
        "list_inbox_replies, get_credit_balance, list_answers, upsert_answer, ats_scan\n\n"
        "## Guarantees\n"
        "- Zero hallucination: every tailored bullet cites a verified ExperienceGraph node.\n"
        "- Transparent public pricing: https://smartresume.dev/pricing\n"
        "- Automatic +1 credit refund on failed, expired, or Chrome-extension-handoff submissions.\n"
    )


@router.post("/mcp")
async def mcp_endpoint(
    body: MCPRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> dict:
    if body.method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": body.id,
            "result": {
                "protocolVersion": "2025-03-26",
                "serverInfo": {"name": "smartresume-mcp", "version": "0.1.0"},
                "capabilities": {"tools": {}},
            },
        }

    if body.method == "tools/list":
        return {"jsonrpc": "2.0", "id": body.id, "result": {"tools": MCP_TOOLS}}

    if body.method == "tools/call":
        name = body.params.get("name")
        args = body.params.get("arguments") or {}

        if name == "ats_scan":
            res = scan_resume_ats(args["resume_text"], args["job_description"])
            return {"jsonrpc": "2.0", "id": body.id, "result": {"content": [{"type": "json", "json": res.model_dump()}]}}

        # Authenticated tools require Bearer token or session cookie
        from fastapi.security import HTTPAuthorizationCredentials

        auth_header = request.headers.get("authorization", "")
        bearer = (
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=auth_header[7:].strip())
            if auth_header.lower().startswith("bearer ")
            else None
        )
        user: User = await get_current_user(request, bearer=bearer, session=session, cfg=cfg)

        if name == "search_jobs":
            out = await JobCatalogService(session).compute_user_matches(
                user.id, query=args.get("query", ""), limit=int(args.get("limit", 20))
            )
        elif name == "list_review_queue":
            out = await ApplyService(session, storage, router_ai).list_review_queue(user.id)
        elif name == "queue_job_for_review":
            out = await ApplyService(session, storage, router_ai).queue_for_review(
                user=user, job_id=uuid.UUID(args["job_id"])
            )
        elif name == "approve_and_submit":
            out = await ApplyService(session, storage, router_ai).approve_and_submit(
                user=user, match_id=uuid.UUID(args["match_id"])
            )
        elif name == "list_inbox_replies":
            out = await InboxService(session).list_inbox(user.id)
        elif name == "get_credit_balance":
            out = await BillingService(session).get_billing_summary(user.id)
        elif name == "list_answers":
            out = await AnswerLibraryService(session).list_entries(user.id)
        elif name == "upsert_answer":
            out = await AnswerLibraryService(session).upsert_entry(
                user_id=user.id,
                question_text=args["question_text"],
                answer_text=args["answer_text"],
                canonical_key=args.get("canonical_key"),
            )
        else:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown MCP tool: {name}")

        return {"jsonrpc": "2.0", "id": body.id, "result": {"content": [{"type": "json", "json": out}]}}

    return {
        "jsonrpc": "2.0",
        "id": body.id,
        "error": {"code": -32601, "message": f"Unsupported method: {body.method}"},
    }
