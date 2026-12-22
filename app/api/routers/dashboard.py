"""Dashboard summary, global search, and activity log API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth.deps import AuthUser, get_current_user
from app.database.api_store import store
from app.services.crm_service import CRMService, get_default_crm_adapter

router = APIRouter(prefix="/api/v1", tags=["Dashboard"])


@router.get("/dashboard/summary")
async def dashboard_summary(current_user: AuthUser = Depends(get_current_user)):
    summary = store.dashboard_summary(current_user.organization_id)
    service = CRMService(get_default_crm_adapter())
    leads = await service.list_leads(current_user.organization_id)
    summary["open_leads"] = sum(
        1 for lead in leads if str(lead.status).lower() not in {"closed", "disqualified", "lost"}
    )
    summary["qualified_leads"] = sum(1 for lead in leads if str(lead.status).lower() == "qualified")
    industry_counts: dict[str, int] = {}
    for lead in leads:
        ind = (lead.industry or "Other").strip() or "Other"
        industry_counts[ind] = industry_counts.get(ind, 0) + 1
    summary["leads_by_industry"] = [
        {"industry": ind, "count": cnt}
        for ind, cnt in sorted(industry_counts.items(), key=lambda x: (-x[1], x[0]))
    ]
    return summary


@router.get("/search")
async def global_search(
    q: str = "",
    current_user: AuthUser = Depends(get_current_user),
):
    needle = q.strip().lower()
    service = CRMService(get_default_crm_adapter())
    leads = await service.list_leads(current_user.organization_id)
    matched_leads = []
    for lead in leads:
        hay = (
            f"{lead.lead_id} {lead.company_name} {lead.contact_name} {lead.industry or ''}".lower()
        )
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


@router.get("/activities")
async def get_activities(current_user: AuthUser = Depends(get_current_user)):
    activities = store.activities(current_user.organization_id)
    return {"activities": activities, "total": len(activities)}
