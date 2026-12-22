"""CRM leads and customers API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth.deps import AuthUser, get_current_user, require_role
from app.exceptions import CRMNotFoundError
from app.services.crm_service import CRMService, get_default_crm_adapter

router = APIRouter(prefix="/api/v1", tags=["CRM"])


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


class UpdateLeadRequest(BaseModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=256)
    industry: str | None = Field(default=None, max_length=120)
    company_size: str | None = Field(default=None, max_length=120)
    annual_revenue: float | int | str | None = Field(default=None)
    contact_name: str | None = Field(default=None, max_length=120)
    contact_email: str | None = Field(default=None, max_length=254)
    contact_title: str | None = Field(default=None, max_length=120)
    pain_points: list[str] | None = None
    budget_range: str | None = Field(default=None, max_length=120)
    timeline: str | None = Field(default=None, max_length=120)
    current_solution: str | None = Field(default=None, max_length=256)
    status: str | None = Field(default=None, max_length=60)
    score: int | None = Field(default=None, ge=0, le=100)
    assigned_rep: str | None = Field(default=None, max_length=120)
    source: str | None = Field(default=None, max_length=120)


@router.get("/leads")
async def get_leads(current_user: AuthUser = Depends(get_current_user)):
    service = CRMService(get_default_crm_adapter())
    leads = await service.list_leads(current_user.organization_id)
    return {"leads": [item.model_dump(mode="json") for item in leads], "total": len(leads)}


@router.post("/leads", status_code=201)
async def create_lead(
    payload: CreateLeadRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    service = CRMService(get_default_crm_adapter())
    lead = await service.create_lead(current_user.organization_id, payload.model_dump())
    return {"lead": lead.model_dump(mode="json")}


@router.get("/leads/{lead_id}")
async def get_lead_details(lead_id: str, current_user: AuthUser = Depends(get_current_user)):
    try:
        service = CRMService(get_default_crm_adapter())
        lead = await service.get_lead(lead_id, current_user.organization_id)
        interactions = await service.get_interactions(current_user.organization_id, lead_id=lead_id)
        return {
            "lead": lead.model_dump(mode="json"),
            "interactions": [x.model_dump(mode="json") for x in interactions],
        }
    except CRMNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Lead not found") from exc


@router.patch("/leads/{lead_id}")
async def update_lead_details(
    lead_id: str,
    payload: UpdateLeadRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    try:
        raw = CRMService.normalize_update_payload(payload.model_dump(exclude_unset=True))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if not raw:
        raise HTTPException(status_code=422, detail="No valid lead fields provided to update")

    service = CRMService(get_default_crm_adapter())
    try:
        updated = await service.update_lead(lead_id, current_user.organization_id, raw)
        return {"lead": updated.model_dump(mode="json")}
    except CRMNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Lead not found") from exc


@router.delete("/leads/{lead_id}")
async def delete_lead(
    lead_id: str,
    current_user: AuthUser = Depends(require_role("admin", "manager")),
):
    service = CRMService(get_default_crm_adapter())
    try:
        await service.delete_lead(lead_id, current_user.organization_id)
        return {"status": "deleted", "lead_id": lead_id}
    except CRMNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Lead not found") from exc


@router.get("/customers")
async def get_customers(current_user: AuthUser = Depends(get_current_user)):
    service = CRMService(get_default_crm_adapter())
    customers = await service.list_customers(current_user.organization_id)
    return {
        "customers": [item.model_dump(mode="json") for item in customers],
        "total": len(customers),
    }


@router.get("/customers/{customer_id}")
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
    except CRMNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Customer not found") from exc
