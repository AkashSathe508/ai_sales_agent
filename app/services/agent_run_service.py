"""Business service for persisting and streaming agent workflow runs."""

from __future__ import annotations

import os
import time
from typing import Any

from fastapi.encoders import jsonable_encoder

from app.auth.deps import AuthUser
from app.database.api_store import store
from app.observability.logging import get_logger
from app.services.proposal_service import generate_and_record_presentation

logger = get_logger("agent_run_service")


async def persist_run_result(
    *,
    query: str,
    auto_approve: bool,
    current_user: AuthUser,
    result_raw: dict[str, Any],
    started: float,
) -> tuple[str, dict[str, Any]]:
    result = jsonable_encoder(result_raw)
    run_id = result.get("agent_run_id") or f"run_{os.urandom(6).hex()}"
    request_id = result.get("request_id") or run_id
    store.save_run(
        run_id=run_id,
        request_id=request_id,
        organization_id=current_user.organization_id,
        user_id=current_user.user_id,
        query=query,
        result=result,
        latency_ms=(time.perf_counter() - started) * 1000,
    )
    proposal = result.get("proposal")
    if isinstance(proposal, dict) and proposal.get("proposal_id"):
        proposal_id = str(proposal["proposal_id"])
        presentation = result.get("presentation_result") or {}
        store.upsert_proposal(
            proposal=proposal,
            organization_id=current_user.organization_id,
            run_id=run_id,
            status="Approved" if auto_approve else "Pending",
            lead_id=result.get("lead_id"),
            customer_id=result.get("customer_id"),
            presentation_path=presentation.get("file_path"),
        )
        if auto_approve and not result.get("errors"):
            existing_pres = store.list_presentations(proposal_id, current_user.organization_id)
            if not existing_pres:
                try:
                    await generate_and_record_presentation(
                        proposal_id=proposal_id,
                        proposal_data=proposal,
                        current_user=current_user,
                    )
                except Exception as exc:
                    logger.warning(
                        "Auto-approved presentation generation failed",
                        proposal_id=proposal_id,
                        error=str(exc),
                    )
    return run_id, result
