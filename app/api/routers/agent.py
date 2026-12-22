"""Agent workflow run and streaming API endpoints."""

from __future__ import annotations

import json
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.auth.deps import AuthUser, get_current_user
from app.database.api_store import store
from app.observability.logging import get_logger
from app.services.agent_run_service import persist_run_result

logger = get_logger("router.agent")
router = APIRouter(prefix="/api/v1/agent", tags=["Agent"])


class AgentRunRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=2000)
    auto_approve: bool = False
    requested_seats: int | None = Field(default=None, ge=1, le=10000)
    roi_assumptions: dict[str, Any] | None = None


@router.post("/run")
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
        run_id, result = await persist_run_result(
            query=req.query,
            auto_approve=req.auto_approve,
            current_user=current_user,
            result_raw=result_raw,
            started=started,
        )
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
        raise HTTPException(
            status_code=503, detail="Agent workflow is temporarily unavailable"
        ) from exc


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
                    run_id, result = await persist_run_result(
                        query=req.query,
                        auto_approve=req.auto_approve,
                        current_user=current_user,
                        result_raw=payload,
                        started=started,
                    )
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
                        yield _sse(
                            "result", {"run_id": run_id, "status": "completed", "result": result}
                        )
        except Exception as exc:
            logger.exception("Agent workflow stream invocation failed", error=str(exc))
            yield _sse("error", {"detail": "Agent workflow is temporarily unavailable"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/run/stream")
async def stream_agent(
    req: AgentRunRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    return await _stream_agent_impl(req, current_user)


@router.get("/run/stream")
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


@router.get("/runs")
async def list_agent_runs(current_user: AuthUser = Depends(get_current_user)):
    runs = store.list_runs(current_user.organization_id)
    return {"runs": runs, "total": len(runs)}


@router.get("/runs/{run_id}")
async def get_agent_run(run_id: str, current_user: AuthUser = Depends(get_current_user)):
    run = store.get_run(run_id, current_user.organization_id)
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return {"run_id": run_id, "result": run}
