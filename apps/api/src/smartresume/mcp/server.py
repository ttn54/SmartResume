"""Public Remote MCP Server (Streamable HTTP JSON-RPC 2025-03-26) + /llms.txt discovery endpoint."""

from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume import __version__
from smartresume.ai.router import ModelRouter
from smartresume.ai.tailor import scan_resume_ats
from smartresume.api.deps import get_app_settings, get_current_user, get_model_router, get_storage
from smartresume.config import Settings
from smartresume.db.models import ApplicationKit, User
from smartresume.db.session import get_db_session
from smartresume.integrations.storage import StorageBackend
from smartresume.services.apply_service import AnswerLibraryService, ApplyService
from smartresume.services.billing_service import BillingService, QuotaExceededError
from smartresume.services.inbox_service import InboxService
from smartresume.services.matching_service import JobCatalogService
from smartresume.services.studio_service import StudioService

router = APIRouter(tags=["mcp"])

MCP_PROTOCOL_VERSION = "2025-03-26"

_WRITE_TOOLS: set[str] = {
    "tailor_resume",
    "generate_cover_letter",
    "queue_job_for_review",
    "approve_and_submit",
    "upsert_answer",
}

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_experience_graph",
        "description": "Read the user's verified ExperienceGraph (skills, projects, work experience, education).",
        "annotations": {"readOnlyHint": True},
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_tailored_resumes",
        "description": "List the user's saved tailored resume kits with ATS scores, roles, companies, and IDs.",
        "annotations": {"readOnlyHint": True},
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 20}},
        },
    },
    {
        "name": "tailor_resume",
        "description": "[Write / Ultra] Generate a fact-grounded 1-page tailored resume kit for a role and job description.",
        "annotations": {"readOnlyHint": False},
        "inputSchema": {
            "type": "object",
            "properties": {
                "role": {"type": "string"},
                "company": {"type": "string"},
                "job_description": {"type": "string"},
                "template_name": {
                    "type": "string",
                    "enum": ["latex_swe", "harvard", "modern", "classic"],
                    "default": "latex_swe",
                },
                "tailor_mode": {
                    "type": "string",
                    "enum": ["grounded", "stretch"],
                    "default": "grounded",
                },
            },
            "required": ["role", "company", "job_description"],
        },
    },
    {
        "name": "generate_cover_letter",
        "description": "[Write / Ultra] Generate a formal 1-page cover letter attached to an existing tailored kit ID.",
        "annotations": {"readOnlyHint": False},
        "inputSchema": {
            "type": "object",
            "properties": {
                "kit_id": {"type": "string"},
                "tone": {
                    "type": "string",
                    "enum": ["professional", "friendly", "confident"],
                    "default": "confident",
                },
                "job_description": {"type": "string"},
            },
            "required": ["kit_id"],
        },
    },
    {
        "name": "search_jobs",
        "description": "Search global jobs with deterministic hard-filter checks and MatchEvidence.",
        "annotations": {"readOnlyHint": True},
        "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}}},
    },
    {
        "name": "list_review_queue",
        "description": "List tailored applications awaiting human approval with side-by-side diffs.",
        "annotations": {"readOnlyHint": True},
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "queue_job_for_review",
        "description": "[Write / Ultra] Generate a fact-grounded tailored resume kit and queue a job for review.",
        "annotations": {"readOnlyHint": False},
        "inputSchema": {"type": "object", "properties": {"job_id": {"type": "string"}}, "required": ["job_id"]},
    },
    {
        "name": "approve_and_submit",
        "description": "[Write / Ultra] Approve a reviewed application (reserves 1 credit; auto-refunds on failure or extension handoff).",
        "annotations": {"readOnlyHint": False},
        "inputSchema": {"type": "object", "properties": {"match_id": {"type": "string"}}, "required": ["match_id"]},
    },
    {
        "name": "list_inbox_replies",
        "description": "Read classified employer emails and AI draft replies from the user's Smart Reply Inbox.",
        "annotations": {"readOnlyHint": True},
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_credit_balance",
        "description": "Get the user's current plan, non-expiring credit balance, and double-entry credit audit trail.",
        "annotations": {"readOnlyHint": True},
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_answers",
        "description": "List saved reusable answers in the user's ATS Answer Library.",
        "annotations": {"readOnlyHint": True},
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "upsert_answer",
        "description": "[Write / Ultra] Save a reusable ATS screening question and answer into Answer Library.",
        "annotations": {"readOnlyHint": False},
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
        "annotations": {"readOnlyHint": True},
        "inputSchema": {
            "type": "object",
            "properties": {"resume_text": {"type": "string"}, "job_description": {"type": "string"}},
            "required": ["resume_text", "job_description"],
        },
    },
]


class MCPRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: str | int | None = None
    method: str
    params: dict[str, Any] = {}


def _mcp_result(req_id: str | int | None, out: Any) -> dict[str, Any]:
    text = json.dumps(out, indent=2, default=str)
    structured = out if isinstance(out, dict) else {"items": out}
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "content": [{"type": "text", "text": text, "json": out}],
            "structuredContent": structured,
            "isError": False,
        },
    }


def _mcp_error(req_id: str | int | None, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": code, "message": message},
    }


@router.get("/llms.txt", response_class=PlainTextResponse)
async def llms_txt() -> str:
    tool_names = ", ".join(t["name"] for t in MCP_TOOLS)
    return (
        "# SmartResume (https://smartresume.dev)\n"
        "> Fact-grounded, agent-native AI career automation platform.\n\n"
        "## Remote MCP Server\n"
        f"- Endpoint: https://smartresume.dev/mcp (Streamable HTTP JSON-RPC {MCP_PROTOCOL_VERSION} + Bearer sr_ext_... token)\n"
        f"- Tools ({len(MCP_TOOLS)}): {tool_names}\n"
        "- Access: Read tools available on authenticated accounts; read+write tools enabled on Ultra ($25/mo).\n\n"
        "## Guarantees\n"
        "- Zero hallucination: every tailored bullet cites a verified ExperienceGraph node.\n"
        "- Transparent public pricing: https://smartresume.dev/pricing\n"
        "- Automatic +1 credit refund on failed, expired, or Chrome-extension-handoff submissions.\n"
    )


@router.get("/mcp")
async def mcp_discovery() -> dict[str, Any]:
    """Streamable HTTP discovery metadata for MCP clients and health checks."""
    return {
        "name": "smartresume-mcp",
        "version": __version__,
        "protocolVersion": MCP_PROTOCOL_VERSION,
        "transport": "streamable-http",
        "auth": "Authorization: Bearer <sr_ext_token_or_jwt>",
        "tools_count": len(MCP_TOOLS),
        "read_tools": [t["name"] for t in MCP_TOOLS if t["name"] not in _WRITE_TOOLS],
        "write_tools": sorted(_WRITE_TOOLS),
    }


@router.post("/mcp")
async def mcp_endpoint(
    body: MCPRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    router_ai: ModelRouter = Depends(get_model_router),
    cfg: Settings = Depends(get_app_settings),
) -> Any:
    if body.method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": body.id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "serverInfo": {"name": "smartresume-mcp", "version": __version__},
                "capabilities": {"tools": {"listChanged": False}},
            },
        }

    if body.method == "notifications/initialized":
        return Response(status_code=status.HTTP_202_ACCEPTED)

    if body.method == "ping":
        return {"jsonrpc": "2.0", "id": body.id, "result": {}}

    if body.method == "tools/list":
        return {"jsonrpc": "2.0", "id": body.id, "result": {"tools": MCP_TOOLS}}

    if body.method == "tools/call":
        name = str(body.params.get("name") or "")
        args = body.params.get("arguments") or {}

        if name == "ats_scan":
            if not args.get("resume_text") or not args.get("job_description"):
                return _mcp_error(body.id, -32602, "ats_scan requires resume_text and job_description.")
            res = scan_resume_ats(str(args["resume_text"]), str(args["job_description"]))
            return _mcp_result(body.id, res.model_dump())

        known_names = {t["name"] for t in MCP_TOOLS}
        if name not in known_names:
            return _mcp_error(body.id, -32601, f"Unknown MCP tool: {name}")

        # Authenticated tools require Bearer token (sr_ext_... or JWT) or session cookie
        from fastapi.security import HTTPAuthorizationCredentials

        auth_header = request.headers.get("authorization", "")
        bearer = (
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=auth_header[7:].strip())
            if auth_header.lower().startswith("bearer ")
            else None
        )
        try:
            user: User = await get_current_user(request, bearer=bearer, session=session, cfg=cfg)
        except HTTPException as exc:
            return _mcp_error(body.id, -32001, str(exc.detail))

        # Write tools require Ultra (power_*) or admin account
        if name in _WRITE_TOOLS:
            plan_code = await BillingService(session).get_plan_code(user.id, cfg=cfg)
            if not plan_code.startswith("power"):
                return _mcp_error(
                    body.id,
                    -32003,
                    f"MCP write tool '{name}' requires Ultra ($25/mo) read+write access. Current plan: {plan_code}. Upgrade at /app/billing.",
                )

        try:
            if name == "get_experience_graph":
                graph = await StudioService(session, storage, router_ai).get_graph(user.id)
                out: Any = graph.model_dump()
            elif name == "list_tailored_resumes":
                lim = max(1, min(50, int(args.get("limit", 20))))
                res_k = await session.execute(
                    select(ApplicationKit)
                    .where(ApplicationKit.user_id == user.id)
                    .order_by(desc(ApplicationKit.created_at))
                    .limit(lim)
                )
                out = [
                    {
                        "id": str(k.id),
                        "role": (k.ai_json or {}).get("role", ""),
                        "company": (k.ai_json or {}).get("company", ""),
                        "template_name": k.template_name,
                        "ats_score_before": ((k.ai_json or {}).get("payload") or {}).get("ats_score_before", 0),
                        "ats_score_after": ((k.ai_json or {}).get("payload") or {}).get("ats_score_after", 0),
                        "tailor_mode": ((k.ai_json or {}).get("payload") or {}).get("tailor_mode", "grounded"),
                        "has_cover_letter": bool(k.cover_letter_text),
                        "created_at": k.created_at.isoformat(),
                    }
                    for k in res_k.scalars().all()
                ]
            elif name == "tailor_resume":
                role = str(args.get("role") or "").strip()
                company = str(args.get("company") or "").strip()
                jd = str(args.get("job_description") or "").strip()
                if not role or not company or len(jd) < 20:
                    return _mcp_error(body.id, -32602, "tailor_resume requires role, company, and job_description (>= 20 chars).")
                tpl = str(args.get("template_name") or "latex_swe")
                if tpl not in {"latex_swe", "harvard", "modern", "classic"}:
                    tpl = "latex_swe"
                tmode = "stretch" if str(args.get("tailor_mode") or "grounded") == "stretch" else "grounded"
                await BillingService(session).enforce_quota(user.id, "tailor")
                kit = await StudioService(session, storage, router_ai).create_tailored_kit(
                    user=user,
                    role=role,
                    company=company,
                    job_description=jd,
                    template_name=tpl,
                    tailor_mode=tmode,
                )
                out = {
                    "kit_id": str(kit.id),
                    "role": role,
                    "company": company,
                    "template_name": kit.template_name,
                    "model_used": (kit.ai_json or {}).get("model_used"),
                    "payload": (kit.ai_json or {}).get("payload", {}),
                    "download_pdf_path": f"/api/v1/kits/{kit.id}/download?format=pdf",
                    "packet_zip_path": f"/api/v1/kits/{kit.id}/packet.zip",
                }
            elif name == "generate_cover_letter":
                kit_id_raw = str(args.get("kit_id") or "")
                kit_res = await session.execute(
                    select(ApplicationKit).where(
                        ApplicationKit.id == uuid.UUID(kit_id_raw),
                        ApplicationKit.user_id == user.id,
                    )
                )
                kit_obj = kit_res.scalar_one_or_none()
                if kit_obj is None:
                    return _mcp_error(body.id, -32602, f"Application kit not found: {kit_id_raw}")
                tone_val = str(args.get("tone") or "confident")
                if tone_val not in {"professional", "friendly", "confident"}:
                    tone_val = "confident"
                await BillingService(session).enforce_quota(user.id, "cover_letter")
                cl = await StudioService(session, storage, router_ai).attach_cover_letter(
                    user=user,
                    kit=kit_obj,
                    job_description=args.get("job_description"),
                    tone=tone_val,  # type: ignore[arg-type]
                )
                out = {
                    "kit_id": str(kit_obj.id),
                    "subject_line": cl.subject_line,
                    "tone": cl.tone,
                    "body": cl.body,
                    "download_pdf_path": f"/api/v1/kits/{kit_obj.id}/cover-letter/download?format=pdf",
                }
            elif name == "search_jobs":
                out = await JobCatalogService(session, router_ai).compute_user_matches(
                    user.id, query=str(args.get("query", "")), limit=int(args.get("limit", 20))
                )
            elif name == "list_review_queue":
                out = await ApplyService(session, storage, router_ai).list_review_queue(user.id)
            elif name == "queue_job_for_review":
                out = await ApplyService(session, storage, router_ai).queue_for_review(
                    user=user, job_id=uuid.UUID(str(args["job_id"]))
                )
            elif name == "approve_and_submit":
                out = await ApplyService(session, storage, router_ai).approve_and_submit(
                    user=user, match_id=uuid.UUID(str(args["match_id"]))
                )
            elif name == "list_inbox_replies":
                out = await InboxService(session, router_ai, cfg=cfg).list_inbox(user.id)
            elif name == "get_credit_balance":
                out = await BillingService(session).get_billing_summary(user.id, cfg=cfg)
            elif name == "list_answers":
                out = await AnswerLibraryService(session, router_ai).list_entries(user.id)
            elif name == "upsert_answer":
                out = await AnswerLibraryService(session, router_ai).upsert_entry(
                    user_id=user.id,
                    question_text=str(args["question_text"]),
                    answer_text=str(args["answer_text"]),
                    canonical_key=args.get("canonical_key"),
                )
            else:
                return _mcp_error(body.id, -32601, f"Unknown MCP tool: {name}")
        except QuotaExceededError as exc:
            return _mcp_error(body.id, -32002, str(exc))
        except (ValueError, KeyError) as exc:
            return _mcp_error(body.id, -32602, f"Invalid tool arguments: {exc}")

        return _mcp_result(body.id, out)

    return _mcp_error(body.id, -32601, f"Unsupported method: {body.method}")
