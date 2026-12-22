"""Proposal, approval, presentation, document generation, and email API endpoints."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.auth.deps import AuthUser, get_current_user, require_role
from app.config.settings import get_settings
from app.database.api_store import store
from app.observability.logging import get_logger
from app.services.proposal_service import (
    dispatch_proposal_email,
    generate_and_record_presentation,
    generate_proposal_documents_from_payload,
    generate_stored_proposal_documents,
    resolve_proposal_document_download,
)

logger = get_logger("router.proposals")
router = APIRouter(prefix="/api/v1/proposals", tags=["Proposals"])


class ApprovalActionRequest(BaseModel):
    reason: str | None = None


class SendProposalEmailRequest(BaseModel):
    to_email: str | None = Field(default=None, max_length=254)
    cc: list[str] = Field(default_factory=list, max_length=10)
    subject: str | None = Field(default=None, max_length=200)
    message: str | None = Field(default=None, max_length=10000)
    attach_presentation: bool = True
    attach_pdf: bool = False
    attach_docx: bool = False
    presentation_version: int | None = Field(default=None, ge=1)
    document_version: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, max_length=128)


class UpdateProposalPricingItem(BaseModel):
    product_id: str | None = None
    product_name: str = Field(..., min_length=1, max_length=200)
    quantity: int = Field(default=1, ge=1, le=100000)
    unit_price: float = Field(default=0.0, ge=0.0)
    discount_pct: float = Field(default=0.0, ge=0.0, le=100.0)


class UpdateProposalMilestoneItem(BaseModel):
    phase: str = Field(..., min_length=1, max_length=160)
    duration: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=600)


class UpdateProposalROIInputs(BaseModel):
    current_cost: float | None = Field(default=None, gt=0.0)
    expected_savings_pct: float | None = Field(default=None, ge=0.0, le=1.0)
    ongoing_cost: float | None = Field(default=None, ge=0.0)
    time_period_years: int | None = Field(default=None, ge=1, le=10)
    additional_revenue: float | None = Field(default=None, ge=0.0)


class UpdateProposalRequest(BaseModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=256)
    industry: str | None = Field(default=None, max_length=120)
    company_size: str | None = Field(default=None, max_length=120)
    contact_name: str | None = Field(default=None, max_length=120)
    contact_title: str | None = Field(default=None, max_length=120)
    contact_email: str | None = Field(default=None, max_length=254)
    executive_summary: str | None = Field(default=None, max_length=4000)
    customer_problem: str | None = Field(default=None, max_length=4000)
    proposed_solution: str | None = Field(default=None, max_length=4000)
    expected_benefits: list[str] | None = None
    pricing: list[UpdateProposalPricingItem] | None = None
    implementation_plan: list[UpdateProposalMilestoneItem] | None = None
    roi_inputs: UpdateProposalROIInputs | None = None


@router.get("")
async def get_proposals(current_user: AuthUser = Depends(get_current_user)):
    proposals = store.list_proposals(current_user.organization_id)
    return {"proposals": proposals, "total": len(proposals)}


@router.post("/generate", status_code=201)
async def generate_proposal_documents(
    request: Request,
    use_llm: bool = Query(default=False),
    strict_qa: bool = Query(default=True),
    current_user: AuthUser = Depends(get_current_user),
):
    try:
        payload = await request.json()
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail={"message": "Invalid JSON request body", "errors": [str(exc)]},
        ) from exc

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Request body must be a JSON object",
                "errors": ["body: expected JSON object"],
            },
        )

    return await generate_proposal_documents_from_payload(
        payload=payload,
        current_user=current_user,
        use_llm=use_llm,
        strict_qa=strict_qa,
    )


@router.get("/{proposal_id}")
async def get_proposal(proposal_id: str, current_user: AuthUser = Depends(get_current_user)):
    proposal = store.get_proposal(proposal_id, current_user.organization_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return proposal


@router.patch("/{proposal_id}")
async def update_proposal_details(
    proposal_id: str,
    payload: UpdateProposalRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    raw = payload.model_dump(exclude_unset=True)
    if not raw:
        raise HTTPException(status_code=422, detail="No valid proposal fields provided to update")

    customer_updates: dict[str, Any] = {}
    for cust_key in (
        "company_name",
        "industry",
        "company_size",
        "contact_name",
        "contact_title",
        "contact_email",
    ):
        if cust_key in raw:
            val = raw.pop(cust_key)
            customer_updates[cust_key] = val.strip() if isinstance(val, str) else val
    if customer_updates:
        raw["customer_information"] = customer_updates

    updated = store.update_proposal(proposal_id, current_user.organization_id, raw)
    if not updated:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {"proposal": updated}


@router.post("/{proposal_id}/approve")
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
        pres_record, pres_data = await generate_and_record_presentation(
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
        logger.exception(
            "Proposal approval or presentation failed", proposal_id=proposal_id, error=str(exc)
        )
        raise HTTPException(
            status_code=503,
            detail="Approval is recorded, but presentation generation failed; retry after resolving the presentation error",
        ) from exc


@router.post("/{proposal_id}/reject")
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


@router.post("/{proposal_id}/request-changes")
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


@router.post("/{proposal_id}/presentation", status_code=201)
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
    pres_record, _ = await generate_and_record_presentation(
        proposal_id=proposal_id,
        proposal_data=proposal_data,
        current_user=current_user,
    )
    return {"presentation": pres_record}


@router.get("/{proposal_id}/presentation")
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


@router.get("/{proposal_id}/presentation/download")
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


@router.post("/{proposal_id}/documents", status_code=201)
async def generate_stored_proposal_documents_endpoint(
    proposal_id: str,
    use_llm: bool = Query(default=False),
    current_user: AuthUser = Depends(get_current_user),
):
    return await generate_stored_proposal_documents(
        proposal_id=proposal_id,
        current_user=current_user,
        use_llm=use_llm,
    )


@router.get("/{proposal_id}/document/download")
async def download_proposal_document(
    proposal_id: str,
    format: str = Query(default="pdf"),
    version: int | None = Query(default=None, ge=1),
    current_user: AuthUser = Depends(get_current_user),
):
    path, media_type = resolve_proposal_document_download(
        proposal_id=proposal_id,
        doc_format=format,
        version=version,
        current_user=current_user,
    )
    return FileResponse(path, media_type=media_type, filename=path.name)


@router.post("/{proposal_id}/send-email")
async def send_proposal_email(
    proposal_id: str,
    req: SendProposalEmailRequest,
    request: Request,
    current_user: AuthUser = Depends(get_current_user),
):
    return await dispatch_proposal_email(
        proposal_id=proposal_id,
        current_user=current_user,
        to_email=req.to_email,
        cc=req.cc,
        subject=req.subject,
        message=req.message,
        attach_presentation=req.attach_presentation,
        attach_pdf=req.attach_pdf,
        attach_docx=req.attach_docx,
        presentation_version=req.presentation_version,
        document_version=req.document_version,
        idempotency_key=req.idempotency_key,
        header_idempotency_key=request.headers.get("Idempotency-Key"),
        request_id=getattr(request.state, "request_id", None),
    )
