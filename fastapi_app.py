"""FastAPI adapter for the SalesPilot AI Sales Intelligence & Proposal Platform."""
from __future__ import annotations

import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.auth.deps import AuthUser, get_current_user, require_role
from app.auth.router import router as auth_router
from app.knowledge.router import router as knowledge_router
from app.config.settings import get_settings
from app.database.api_store import get_session_factory, store
from app.mcp.adapters.presentation_adapter import LocalPresentationAdapter
from app.mcp.gateway import MCPGateway
from app.observability.logging import get_logger
from app.schemas import Proposal
from app.services.crm_service import CRMService, get_default_crm_adapter
from app.tools.presentation.tool import PresentationTool

logger = get_logger("fastapi_app")
BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.is_production and settings.app.secret_key in {
        "change_this_in_production",
        "change_this_secret_key_in_production",
        "",
    }:
        raise RuntimeError("SECRET_KEY must be set to a strong non-default value in production")
    get_session_factory()
    from app.graph.graph import get_workflow_engine
    get_workflow_engine()
    yield


app = FastAPI(
    title="SalesPilot AI — Sales Intelligence & Proposal Automation API",
    version="2.0.0",
    description="Tenant-scoped API for the LangGraph multi-agent sales platform.",
    lifespan=lifespan,
)

@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or f"req_{os.urandom(6).hex()}"
    request.state.request_id = req_id
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    response.headers["X-Request-ID"] = req_id
    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=duration_ms,
        request_id=req_id,
    )
    return response


cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(auth_router)
app.include_router(knowledge_router)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    req_id = getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID") or "req_api"
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "error": {
                "code": f"http_{exc.status_code}",
                "message": str(exc.detail),
                "request_id": req_id,
            },
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    req_id = getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID") or "req_api"
    return JSONResponse(
        status_code=422,
        content={
            "detail": exc.errors(),
            "error": {
                "code": "validation_error",
                "message": "Request validation failed",
                "request_id": req_id,
            },
        },
    )


class AgentRunRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=2000)
    auto_approve: bool = False
    requested_seats: int | None = Field(default=None, ge=1, le=10000)
    roi_assumptions: dict[str, Any] | None = None


class ApprovalActionRequest(BaseModel):
    reason: str | None = None


class CreateLeadRequest(BaseModel):
    lead_id: str | None = None
    company_name: str = Field(..., min_length=2, max_length=256)
    industry: str | None = None
    company_size: str | None = None
    contact_name: str | None = None
    contact_email: str | None = None
    contact_title: str | None = None
    pain_points: list[str] = Field(default_factory=list)
    budget_range: str | None = None
    timeline: str | None = None
    current_solution: str | None = None
    status: str = "new"
    score: int | None = None


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "brand": get_settings().app.brand_name,
        "agent_backend": "LangGraph StateGraph",
    }


@app.get("/ready")
async def readiness_check():
    from sqlalchemy import text

    settings = get_settings()
    checks: dict[str, Any] = {
        "database": "ok",
        "storage": "ok",
        "llm_mode": "live"
        if (settings.llm.has_valid_google_key or settings.llm.has_valid_groq_key)
        else "offline_fallback",
    }
    ok = True
    try:
        factory = get_session_factory()
        with factory() as session:
            session.execute(text("SELECT 1"))
    except Exception as exc:
        checks["database"] = f"error: {exc}"
        ok = False

    try:
        upload_dir = Path(settings.app.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        checks["storage"] = f"error: {exc}"
        ok = False

    status_code = 200 if ok else 503
    return JSONResponse(
        status_code=status_code,
        content={"status": "ready" if ok else "degraded", "checks": checks},
    )


def _persist_run_result(
    req: AgentRunRequest,
    current_user: AuthUser,
    result_raw: dict[str, Any],
    started: float,
) -> tuple[str, dict[str, Any]]:
    from fastapi.encoders import jsonable_encoder

    result = jsonable_encoder(result_raw)
    run_id = result.get("agent_run_id") or f"run_{os.urandom(6).hex()}"
    request_id = result.get("request_id") or run_id
    store.save_run(
        run_id=run_id,
        request_id=request_id,
        organization_id=current_user.organization_id,
        user_id=current_user.user_id,
        query=req.query,
        result=result,
        latency_ms=(time.perf_counter() - started) * 1000,
    )
    proposal = result.get("proposal")
    if isinstance(proposal, dict) and proposal.get("proposal_id"):
        presentation = result.get("presentation_result") or {}
        store.upsert_proposal(
            proposal=proposal,
            organization_id=current_user.organization_id,
            run_id=run_id,
            status="Approved" if req.auto_approve else "Pending",
            lead_id=result.get("lead_id"),
            customer_id=result.get("customer_id"),
            presentation_path=presentation.get("file_path"),
        )
    return run_id, result


@app.post("/api/v1/agent/run")
async def run_agent(
    req: AgentRunRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    started = time.perf_counter()
    try:
        from app.main import run_agent_workflow

        result_raw = await run_agent_workflow(
            query=req.query,
            organization_id=current_user.organization_id,
            user_id=current_user.user_id,
            approve_automatically=req.auto_approve,
            requested_seats=req.requested_seats,
            roi_assumptions=req.roi_assumptions,
        )
        run_id, result = _persist_run_result(req, current_user, result_raw, started)
        if result.get("errors"):
            logger.error(
                "Agent workflow returned errors",
                errors=result["errors"],
                run_id=run_id,
            )
            raise HTTPException(
                status_code=503,
                detail="Agent workflow failed. Check backend logs and dependencies.",
            )
        return {"run_id": run_id, "status": "completed", "result": result}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Agent workflow invocation failed", error=str(exc))
        raise HTTPException(status_code=503, detail="Agent workflow is temporarily unavailable") from exc


@app.post("/api/v1/agent/run/stream")
async def stream_agent(
    req: AgentRunRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    return await _stream_agent_impl(req, current_user)


@app.get("/api/v1/agent/run/stream")
async def stream_agent_get(
    query: str = Query(..., min_length=3, max_length=2000),
    auto_approve: bool = Query(default=False),
    requested_seats: int | None = Query(default=None, ge=1, le=10000),
    current_user: AuthUser = Depends(get_current_user),
):
    req = AgentRunRequest(
        query=query,
        auto_approve=auto_approve,
        requested_seats=requested_seats,
    )
    return await _stream_agent_impl(req, current_user)


async def _stream_agent_impl(req: AgentRunRequest, current_user: AuthUser):
    started = time.perf_counter()

    def _sse(event: str, payload: dict[str, Any]) -> str:
        return f"event: {event}\ndata: {json.dumps(payload)}\n\n"

    async def event_generator():
        try:
            from app.main import stream_agent_workflow

            async for event_type, payload in stream_agent_workflow(
                query=req.query,
                organization_id=current_user.organization_id,
                user_id=current_user.user_id,
                approve_automatically=req.auto_approve,
                requested_seats=req.requested_seats,
                roi_assumptions=req.roi_assumptions,
            ):
                if event_type == "stage":
                    yield _sse("stage", payload)
                elif event_type == "complete":
                    run_id, result = _persist_run_result(req, current_user, payload, started)
                    if result.get("errors"):
                        logger.error(
                            "Agent workflow stream returned errors",
                            errors=result["errors"],
                            run_id=run_id,
                        )
                        yield _sse(
                            "error",
                            {
                                "detail": "Agent workflow failed. Check backend logs and dependencies.",
                                "run_id": run_id,
                            },
                        )
                    else:
                        yield _sse("result", {"run_id": run_id, "status": "completed", "result": result})
        except Exception as exc:
            logger.exception("Agent workflow stream invocation failed", error=str(exc))
            yield _sse("error", {"detail": "Agent workflow is temporarily unavailable"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/v1/agent/runs")
async def list_agent_runs(current_user: AuthUser = Depends(get_current_user)):
    runs = store.list_runs(current_user.organization_id)
    return {"runs": runs, "total": len(runs)}


@app.get("/api/v1/agent/runs/{run_id}")
async def get_agent_run(run_id: str, current_user: AuthUser = Depends(get_current_user)):
    run = store.get_run(run_id, current_user.organization_id)
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return {"run_id": run_id, "result": run}


@app.get("/api/v1/leads")
async def get_leads(current_user: AuthUser = Depends(get_current_user)):
    service = CRMService(get_default_crm_adapter())
    leads = await service.list_leads(current_user.organization_id)
    return {"leads": [item.model_dump(mode="json") for item in leads], "total": len(leads)}


@app.post("/api/v1/leads", status_code=201)
async def create_lead(
    payload: CreateLeadRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    service = CRMService(get_default_crm_adapter())
    lead = await service.create_lead(current_user.organization_id, payload.model_dump())
    return {"lead": lead.model_dump(mode="json")}


@app.get("/api/v1/leads/{lead_id}")
async def get_lead_details(lead_id: str, current_user: AuthUser = Depends(get_current_user)):
    try:
        service = CRMService(get_default_crm_adapter())
        lead = await service.get_lead(lead_id, current_user.organization_id)
        interactions = await service.get_interactions(current_user.organization_id, lead_id=lead_id)
        return {
            "lead": lead.model_dump(mode="json"),
            "interactions": [x.model_dump(mode="json") for x in interactions],
        }
    except Exception as exc:
        raise HTTPException(status_code=404, detail="Lead not found") from exc


@app.get("/api/v1/customers")
async def get_customers(current_user: AuthUser = Depends(get_current_user)):
    service = CRMService(get_default_crm_adapter())
    customers = await service.list_customers(current_user.organization_id)
    return {"customers": [item.model_dump(mode="json") for item in customers], "total": len(customers)}


@app.get("/api/v1/customers/{customer_id}")
async def get_customer_details(
    customer_id: str,
    current_user: AuthUser = Depends(get_current_user),
):
    try:
        service = CRMService(get_default_crm_adapter())
        customer = await service.get_customer(customer_id, current_user.organization_id)
        interactions = await service.get_interactions(
            current_user.organization_id, customer_id=customer_id
        )
        return {
            "customer": customer.model_dump(mode="json"),
            "interactions": [x.model_dump(mode="json") for x in interactions],
        }
    except Exception as exc:
        raise HTTPException(status_code=404, detail="Customer not found") from exc


@app.get("/api/v1/proposals")
async def get_proposals(current_user: AuthUser = Depends(get_current_user)):
    proposals = store.list_proposals(current_user.organization_id)
    return {"proposals": proposals, "total": len(proposals)}


@app.get("/api/v1/proposals/{proposal_id}")
async def get_proposal(proposal_id: str, current_user: AuthUser = Depends(get_current_user)):
    proposal = store.get_proposal(proposal_id, current_user.organization_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return proposal


def _presentation_tool(organization_id: str | None = None) -> PresentationTool:
    output_dir = BASE_DIR / "data" / "presentations"
    if organization_id:
        output_dir = output_dir / organization_id
    return PresentationTool(MCPGateway(presentation_adapter=LocalPresentationAdapter(output_dir)))


async def _generate_and_record_presentation(
    *,
    proposal_id: str,
    proposal_data: dict[str, Any],
    current_user: AuthUser,
) -> tuple[dict[str, Any], dict[str, Any]]:
    existing_versions = store.list_presentations(proposal_id, current_user.organization_id)
    next_version = (existing_versions[0]["version"] + 1) if existing_versions else 1
    proposal = Proposal.model_validate(proposal_data)
    result = await _presentation_tool(current_user.organization_id).create_presentation_from_proposal(
        proposal,
        prepared_by=current_user.full_name,
        version=next_version,
    )
    if not result.success or not result.data or not result.data.file_path:
        raise RuntimeError(result.error or "Presentation was not generated")

    pres_record = store.save_presentation_version(
        proposal_id=proposal_id,
        organization_id=current_user.organization_id,
        storage_path=result.data.file_path,
        slide_count=result.data.slide_count,
        size_bytes=result.data.file_size_bytes or 0,
        slide_titles=(result.metadata or {}).get("slide_titles", []),
        created_by=current_user.user_id,
    )
    return pres_record, result.data.model_dump(mode="json")


@app.post("/api/v1/proposals/{proposal_id}/approve")
async def approve_proposal(
    proposal_id: str,
    req: ApprovalActionRequest,
    current_user: AuthUser = Depends(require_role("admin", "manager")),
):
    organization_id = current_user.organization_id
    proposal_data = store.get_proposal(proposal_id, organization_id)
    if not proposal_data:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if proposal_data["status"].lower() == "rejected":
        raise HTTPException(status_code=409, detail="A rejected proposal cannot be approved")
    store.decide(
        proposal_id,
        organization_id,
        current_user.user_id,
        req.reason,
        "approved",
    )
    try:
        pres_record, pres_data = await _generate_and_record_presentation(
            proposal_id=proposal_id,
            proposal_data=proposal_data,
            current_user=current_user,
        )
        updated = store.get_proposal(proposal_id, organization_id)
        return {
            "status": "success",
            "proposal": updated,
            "presentation": {**pres_data, **pres_record},
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Proposal approval or presentation failed", proposal_id=proposal_id, error=str(exc))
        raise HTTPException(
            status_code=503,
            detail="Approval is recorded, but presentation generation failed; retry after resolving the presentation error",
        ) from exc


@app.post("/api/v1/proposals/{proposal_id}/reject")
async def reject_proposal(
    proposal_id: str,
    req: ApprovalActionRequest,
    current_user: AuthUser = Depends(require_role("admin", "manager")),
):
    proposal = store.decide(
        proposal_id,
        current_user.organization_id,
        current_user.user_id,
        req.reason,
        "rejected",
    )
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {"status": "success", "proposal": proposal}


@app.post("/api/v1/proposals/{proposal_id}/request-changes")
async def request_changes_proposal(
    proposal_id: str,
    req: ApprovalActionRequest,
    current_user: AuthUser = Depends(require_role("admin", "manager")),
):
    proposal = store.decide(
        proposal_id,
        current_user.organization_id,
        current_user.user_id,
        req.reason,
        "changes_requested",
    )
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {"status": "success", "proposal": proposal}


@app.post("/api/v1/proposals/{proposal_id}/presentation", status_code=201)
async def generate_presentation(
    proposal_id: str,
    current_user: AuthUser = Depends(get_current_user),
):
    proposal_data = store.get_proposal(proposal_id, current_user.organization_id)
    if not proposal_data:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if get_settings().app.approval_required and proposal_data["status"].lower() != "approved":
        raise HTTPException(
            status_code=409,
            detail="Proposal must be approved before generating a presentation",
        )
    pres_record, _ = await _generate_and_record_presentation(
        proposal_id=proposal_id,
        proposal_data=proposal_data,
        current_user=current_user,
    )
    return {"presentation": pres_record}


@app.get("/api/v1/proposals/{proposal_id}/presentation")
async def get_presentation_metadata(
    proposal_id: str,
    current_user: AuthUser = Depends(get_current_user),
):
    proposal = store.get_proposal(proposal_id, current_user.organization_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    versions = store.list_presentations(proposal_id, current_user.organization_id)
    if not versions:
        raise HTTPException(status_code=404, detail="Presentation has not been generated yet")
    return {"latest": versions[0], "versions": versions}


@app.get("/api/v1/proposals/{proposal_id}/presentation/download")
async def download_presentation(
    proposal_id: str,
    version: int | None = Query(default=None),
    current_user: AuthUser = Depends(get_current_user),
):
    proposal = store.get_proposal(proposal_id, current_user.organization_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if get_settings().app.approval_required and proposal["status"].lower() != "approved":
        raise HTTPException(status_code=404, detail="Approved presentation not found")
    versions = store.list_presentations(proposal_id, current_user.organization_id)
    target = (
        next((v for v in versions if v["version"] == version), None)
        if version is not None
        else (versions[0] if versions else None)
    )
    path_str = target["storage_path"] if target else (proposal.get("presentation_path") or "")
    path = Path(path_str) if path_str else None
    if not path or not path.is_file():
        raise HTTPException(status_code=404, detail="Presentation file not found")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=path.name,
    )


@app.get("/api/v1/dashboard/summary")
async def dashboard_summary(current_user: AuthUser = Depends(get_current_user)):
    summary = store.dashboard_summary(current_user.organization_id)
    service = CRMService(get_default_crm_adapter())
    leads = await service.list_leads(current_user.organization_id)
    summary["open_leads"] = sum(
        1 for lead in leads if str(lead.status).lower() not in {"closed", "disqualified", "lost"}
    )
    summary["qualified_leads"] = sum(
        1 for lead in leads if str(lead.status).lower() == "qualified"
    )
    industry_counts: dict[str, int] = {}
    for lead in leads:
        ind = (lead.industry or "Other").strip() or "Other"
        industry_counts[ind] = industry_counts.get(ind, 0) + 1
    summary["leads_by_industry"] = [
        {"industry": ind, "count": cnt}
        for ind, cnt in sorted(industry_counts.items(), key=lambda x: (-x[1], x[0]))
    ]
    return summary


@app.get("/api/v1/search")
async def global_search(
    q: str = "",
    current_user: AuthUser = Depends(get_current_user),
):
    needle = q.strip().lower()
    service = CRMService(get_default_crm_adapter())
    leads = await service.list_leads(current_user.organization_id)
    matched_leads = []
    for lead in leads:
        hay = f"{lead.lead_id} {lead.company_name} {lead.contact_name} {lead.industry or ''}".lower()
        if not needle or needle in hay:
            matched_leads.append(
                {
                    "lead_id": lead.lead_id,
                    "company_name": lead.company_name,
                    "contact_name": lead.contact_name,
                    "industry": lead.industry,
                    "status": lead.status,
                }
            )
            if len(matched_leads) >= 5:
                break
    org_results = store.search_org_resources(current_user.organization_id, needle, limit=5)
    return {
        "query": q,
        "leads": matched_leads,
        "proposals": org_results["proposals"],
        "documents": org_results["documents"],
    }


@app.get("/api/v1/activities")
async def get_activities(current_user: AuthUser = Depends(get_current_user)):
    activities = store.activities(current_user.organization_id)
    return {"activities": activities, "total": len(activities)}


def _chunk_markdown_file(path: Path) -> list[dict[str, Any]]:
    from app.rag.ingestion.chunker import MarkdownSectionChunker

    text = path.read_text(encoding="utf-8")
    chunker = MarkdownSectionChunker()
    chunks = chunker.chunk_document(
        document_id=path.stem,
        document_version_id="v1",
        source=path.name,
        title=path.stem.replace("_", " ").title(),
        text=text,
    )
    return [
        {
            "chunk_id": chunk.chunk_id,
            "section": chunk.section,
            "content": chunk.content,
            "char_count": len(chunk.content),
        }
        for chunk in chunks
    ]


@app.get("/api/v1/documents")
async def get_documents(current_user: AuthUser = Depends(get_current_user)):
    _ = current_user
    documents_path = BASE_DIR / "data" / "sample_documents"
    docs = []
    if documents_path.exists():
        for path in sorted(documents_path.glob("*.md")):
            docs.append(
                {
                    "name": path.name,
                    "type": "Markdown (.md)",
                    "size_bytes": path.stat().st_size,
                    "chunks": len(_chunk_markdown_file(path)),
                    "indexed": True,
                    "store": "InMemoryDocumentStore + BM25",
                }
            )
    return {"documents": docs, "total": len(docs)}


@app.get("/api/v1/documents/{doc_name}/chunks")
async def get_document_chunks(
    doc_name: str,
    current_user: AuthUser = Depends(get_current_user),
):
    _ = current_user
    documents_path = (BASE_DIR / "data" / "sample_documents").resolve()
    target = (documents_path / doc_name).resolve()
    if target.parent != documents_path or target.suffix != ".md" or not target.is_file():
        raise HTTPException(status_code=404, detail="Document not found")
    chunks = _chunk_markdown_file(target)
    return {"name": target.name, "chunks": chunks, "total": len(chunks)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("fastapi_app:app", host="0.0.0.0", port=8000, reload=True)
