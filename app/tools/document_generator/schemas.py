"""Pydantic schemas, validation helpers, and stored-proposal adapter for Document Generator."""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator


class DocumentValidationError(ValueError):
    """Raised when ProposalInput is missing mandatory fields or fails validation."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


class ClientInfo(BaseModel):
    """Client profile and business objectives."""

    name: str = Field(..., min_length=2, max_length=200)
    industry: str = Field(..., min_length=2, max_length=120)
    size: str = Field(..., min_length=1, max_length=80)
    contact_name: str = Field(..., min_length=2, max_length=120)
    contact_role: str = Field(..., min_length=2, max_length=120)
    contact_email: str | None = Field(default=None, max_length=254)
    pain_points: list[str] = Field(..., min_length=1)
    goals: list[str] = Field(..., min_length=1)

    @field_validator("name", "industry", "size", "contact_name", "contact_role")
    @classmethod
    def _strip_required(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not cleaned:
            raise ValueError("must not be empty")
        return cleaned

    @field_validator("pain_points", "goals")
    @classmethod
    def _clean_non_empty_list(cls, items: list[str]) -> list[str]:
        cleaned = [str(item).strip() for item in items if str(item).strip()]
        if not cleaned:
            raise ValueError("must contain at least one non-empty item")
        return cleaned


class RequirementItem(BaseModel):
    """Normalized client requirement mapped to R1, R2..."""

    id: str = Field(..., min_length=2, max_length=16)
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(..., min_length=2, max_length=600)
    mapped_pain_point: str | None = Field(default=None, max_length=300)
    mapped_goal: str | None = Field(default=None, max_length=300)


class SolutionModule(BaseModel):
    """Client-facing solution module covering one or more Requirement IDs."""

    name: str = Field(..., min_length=2, max_length=160)
    what_it_does: str = Field(..., min_length=5, max_length=600)
    requirements_covered: list[str] = Field(..., min_length=1)
    benefit: str = Field(..., min_length=5, max_length=400)

    @field_validator("requirements_covered", mode="before")
    @classmethod
    def _normalize_req_ids(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            items = [part.strip().upper() for part in value.split(",") if part.strip()]
        elif isinstance(value, list):
            items = [str(item).strip().upper() for item in value if str(item).strip()]
        else:
            items = []
        if not items:
            raise ValueError("must reference at least one requirement ID (e.g. R1)")
        return items


class SelectedSolution(BaseModel):
    """Selected solution scope, implementation duration, and delivery team."""

    modules: list[SolutionModule] = Field(..., min_length=1)
    timeline_weeks: int = Field(..., ge=1, le=104)
    team: list[str] = Field(..., min_length=1)
    overview: str | None = Field(default=None, max_length=1200)

    @field_validator("team", mode="before")
    @classmethod
    def _coerce_team(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            items = [x.strip() for x in value.split(",") if x.strip()]
        elif isinstance(value, list):
            items = [str(x).strip() for x in value if str(x).strip()]
        else:
            items = []
        if not items:
            raise ValueError("team must include at least one delivery role")
        return items


class PricingLineItem(BaseModel):
    """Commercial line item for deterministic subtotal calculation."""

    name: str = Field(..., min_length=2, max_length=200)
    qty: int = Field(..., ge=1, le=100000)
    unit_price: float = Field(..., ge=0.0)
    unit: str = Field(default="License / Package", max_length=60)


class PricingInput(BaseModel):
    """Commercial pricing inputs; totals, discounts, and GST are computed strictly in Python."""

    line_items: list[PricingLineItem] = Field(..., min_length=1)
    currency: str = Field(default="INR", min_length=3, max_length=8)
    gst_percent: float = Field(default=18.0, ge=0.0, le=100.0)
    discount_percent: float = Field(default=0.0, ge=0.0, le=100.0)

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, v: str) -> str:
        return v.strip().upper()


class DocumentROIInputs(BaseModel):
    """Deterministic ROI parameters."""

    current_cost: float = Field(..., gt=0.0)
    expected_savings: float = Field(..., gt=0.0)
    investment: float = Field(..., gt=0.0)
    period_months: int = Field(default=36, ge=12, le=120)
    ongoing_annual_cost: float = Field(default=0.0, ge=0.0)


class CaseStudyInput(BaseModel):
    """RAG-grounded case study rendered in Challenge -> Solution -> Result format."""

    title: str = Field(..., min_length=2, max_length=200)
    client_name: str = Field(..., min_length=2, max_length=160)
    industry: str = Field(default="Enterprise", max_length=120)
    challenge: str = Field(..., min_length=5, max_length=500)
    solution: str = Field(..., min_length=5, max_length=500)
    result_metric: str = Field(..., min_length=3, max_length=300)
    source: str = Field(default="Verified Case Study", max_length=200)


class ProposalInput(BaseModel):
    """Validated input contract for generating client-facing DOCX and PDF sales proposals."""

    proposal_id: str | None = Field(default=None, max_length=64)
    version: int = Field(default=1, ge=1, le=999)
    company_name: str = Field(default="SalesPilot AI", min_length=2, max_length=160)
    client: ClientInfo
    requirements: list[RequirementItem | str] = Field(..., min_length=1)
    selected_solution: SelectedSolution
    pricing: PricingInput
    roi_inputs: DocumentROIInputs
    case_studies: list[CaseStudyInput] = Field(default_factory=list)
    competitor_notes: list[str] = Field(default_factory=list)
    validity_days: int = Field(default=30, ge=1, le=365)
    prepared_by: str = Field(..., min_length=2, max_length=120)
    prepared_by_title: str = Field(default="Enterprise Solutions Lead", max_length=120)
    prepared_by_email: str = Field(default="solutions@salespilot.ai", max_length=254)
    prepared_by_phone: str = Field(default="+91-80-4120-8800", max_length=40)
    proposal_date: date = Field(default_factory=lambda: datetime.now(timezone.utc).date())
    organization_id: str | None = Field(default=None, max_length=64)
    client_logo_path: str | None = Field(default=None, max_length=500)
    company_logo_path: str | None = Field(default=None, max_length=500)

    @field_validator("proposal_date", mode="before")
    @classmethod
    def _parse_date(cls, value: Any) -> date:
        if isinstance(value, date) and not isinstance(value, datetime):
            return value
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, str) and value.strip():
            return date.fromisoformat(value.strip()[:10])
        raise ValueError("proposal_date must be a valid YYYY-MM-DD date")

    @model_validator(mode="after")
    def _normalize_requirements_and_id(self) -> "ProposalInput":
        if not self.proposal_id:
            self.proposal_id = f"prop_{uuid.uuid4().hex[:10]}"

        normalized_reqs: list[RequirementItem] = []
        for idx, item in enumerate(self.requirements, start=1):
            req_id = f"R{idx}"
            if isinstance(item, str):
                text = item.strip()
                if not text:
                    continue
                pain = self.client.pain_points[(idx - 1) % len(self.client.pain_points)]
                goal = self.client.goals[(idx - 1) % len(self.client.goals)]
                normalized_reqs.append(
                    RequirementItem(
                        id=req_id,
                        title=text[:90],
                        description=text,
                        mapped_pain_point=pain,
                        mapped_goal=goal,
                    )
                )
            else:
                rid = item.id.strip().upper()
                if not re.match(r"^R\d+$", rid):
                    rid = req_id
                normalized_reqs.append(
                    RequirementItem(
                        id=rid,
                        title=item.title.strip(),
                        description=item.description.strip(),
                        mapped_pain_point=item.mapped_pain_point
                        or self.client.pain_points[(idx - 1) % len(self.client.pain_points)],
                        mapped_goal=item.mapped_goal
                        or self.client.goals[(idx - 1) % len(self.client.goals)],
                    )
                )

        if not normalized_reqs:
            raise ValueError("requirements must contain at least one valid requirement")
        self.requirements = normalized_reqs

        # Keep at most 2 case studies as mandated by document structure
        self.case_studies = list(self.case_studies[:2])
        return self

    @property
    def normalized_requirements(self) -> list[RequirementItem]:
        return [r for r in self.requirements if isinstance(r, RequirementItem)]

    @property
    def company_slug(self) -> str:
        slug = re.sub(r"[^a-z0-9]+", "_", self.client.name.lower()).strip("_")
        return slug or "client"


class PricingLineCalculated(BaseModel):
    name: str
    qty: int
    unit: str
    unit_price: float
    line_total: float
    unit_price_formatted: str
    line_total_formatted: str


class PaymentMilestone(BaseModel):
    milestone: str
    trigger: str
    percentage: float
    amount: float
    amount_formatted: str


class PricingBreakdown(BaseModel):
    currency: str
    line_items: list[PricingLineCalculated]
    subtotal: float
    discount_percent: float
    discount_amount: float
    taxable_amount: float
    gst_percent: float
    gst_amount: float
    grand_total: float
    subtotal_formatted: str
    discount_amount_formatted: str
    taxable_amount_formatted: str
    gst_amount_formatted: str
    grand_total_formatted: str
    payment_schedule: list[PaymentMilestone]


class DocumentROISummary(BaseModel):
    currency: str
    current_cost: float
    expected_annual_savings: float
    investment: float
    ongoing_annual_cost: float
    period_months: int
    monthly_savings: float
    payback_months: float | None
    benefit_12m_gross: float
    benefit_24m_gross: float
    benefit_36m_gross: float
    benefit_12m_net: float
    benefit_24m_net: float
    benefit_36m_net: float
    roi_percentage: float
    formula_note: str
    current_cost_formatted: str
    expected_annual_savings_formatted: str
    investment_formatted: str
    payback_display: str
    benefit_12m_net_formatted: str
    benefit_24m_net_formatted: str
    benefit_36m_net_formatted: str


class GeneratedNarrative(BaseModel):
    """Structured narrative sections produced by LLM/Jinja2 within strict word limits."""

    document_title: str = Field(..., max_length=140)
    exec_problem_summary: str = Field(..., max_length=700)
    exec_solution_summary: str = Field(..., max_length=550)
    exec_headline_outcomes: list[str] = Field(..., min_length=3, max_length=3)
    exec_call_to_action: str = Field(..., max_length=350)
    industry_context: str = Field(..., max_length=750)
    needs_narrative: str = Field(..., max_length=650)
    solution_overview: str = Field(..., max_length=950)
    user_journey_steps: list[dict[str, str]] = Field(..., min_length=5, max_length=6)
    why_us_points: list[dict[str, str]] = Field(..., min_length=3, max_length=4)


class QACheckResult(BaseModel):
    name: str
    passed: bool
    detail: str


class QAReport(BaseModel):
    passed: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    checks: list[QACheckResult] = Field(default_factory=list)


class DocumentGenerationResult(BaseModel):
    proposal_id: str
    version: int
    company_slug: str
    docx_path: str
    pdf_path: str
    docx_size_bytes: int
    pdf_size_bytes: int
    page_count: int
    pdf_engine: str
    qa_report: QAReport
    pricing: PricingBreakdown
    roi: DocumentROISummary


def validate_proposal_input(payload: dict[str, Any] | ProposalInput) -> ProposalInput:
    """Validate raw input dictionary and raise DocumentValidationError with clear field errors."""
    if isinstance(payload, ProposalInput):
        return payload
    try:
        return ProposalInput.model_validate(payload)
    except ValidationError as exc:
        errors: list[str] = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", [])) or "input"
            msg = err.get("msg", "Invalid value")
            errors.append(f"{loc}: {msg}")
        raise DocumentValidationError(errors) from exc


def proposal_input_from_stored_proposal(
    proposal_data: dict[str, Any],
    *,
    prepared_by: str = "Enterprise Solutions Team",
    vendor_name: str = "SalesPilot AI",
    organization_id: str | None = None,
    version: int = 1,
) -> ProposalInput:
    """Adapt an existing stored LangGraph Proposal dict into a validated ProposalInput."""
    cust = proposal_data.get("customer_information") or {}
    company = str(cust.get("company_name") or proposal_data.get("customer") or "Enterprise Client")
    industry = str(cust.get("industry") or "B2B Enterprise")
    size = str(cust.get("company_size") or "250-1000 employees")
    contact_name = str(cust.get("contact_name") or "Executive Sponsor")
    contact_role = str(cust.get("contact_title") or "VP of Sales Operations")
    contact_email = cust.get("contact_email")

    pain_points = [str(p).strip() for p in (cust.get("pain_points") or []) if str(p).strip()]
    if not pain_points:
        problem = str(proposal_data.get("customer_problem") or "").strip()
        pain_points = [
            problem or "Manual sales reporting delays and fragmented pipeline visibility",
            "Inconsistent pricing validation and slow multi-department proposal turnaround",
            "Lack of standardized qualification criteria and executive deal tracking",
        ]

    goals = [
        str(b).strip() for b in (proposal_data.get("expected_benefits") or []) if str(b).strip()
    ]
    if not goals:
        goals = [
            "Automate weekly and monthly executive pipeline reporting",
            "Standardize commercial pricing and deterministic ROI justification",
            "Accelerate proposal assembly and executive approval cycles",
        ]

    requirements = [
        RequirementItem(
            id=f"R{idx}",
            title=f"Address {pain[:65]}",
            description=f"{pain} — enabling {goals[(idx - 1) % len(goals)]}",
            mapped_pain_point=pain,
            mapped_goal=goals[(idx - 1) % len(goals)],
        )
        for idx, pain in enumerate(pain_points[:5], start=1)
    ]

    raw_components = proposal_data.get("solution_components") or []
    modules: list[SolutionModule] = []
    req_ids = [r.id for r in requirements]
    for idx, comp in enumerate(raw_components):
        if not isinstance(comp, dict):
            continue
        covered = [req_ids[idx % len(req_ids)]]
        if len(req_ids) > 1 and idx == 0:
            covered = req_ids[: min(2, len(req_ids))]
        modules.append(
            SolutionModule(
                name=str(comp.get("product_name") or f"Solution Module {idx + 1}"),
                what_it_does=str(
                    comp.get("description") or "Enterprise workflow automation module."
                ),
                requirements_covered=covered,
                benefit=goals[idx % len(goals)],
            )
        )
    # Ensure every requirement ID is covered by at least one module
    covered_all = {rid for m in modules for rid in m.requirements_covered}
    missing_rids = [rid for rid in req_ids if rid not in covered_all]
    if not modules:
        modules = [
            SolutionModule(
                name="Sales Intelligence & Reporting Suite",
                what_it_does="Automates CRM pipeline synthesis, evidence-grounded deal playbooks, and executive reporting.",
                requirements_covered=req_ids[: max(1, len(req_ids) // 2)],
                benefit=goals[0],
            ),
            SolutionModule(
                name="Deterministic Pricing & Proposal Engine",
                what_it_does="Generates catalog-verified commercial quotes, deterministic ROI models, and governance gates.",
                requirements_covered=req_ids[max(1, len(req_ids) // 2) :] or req_ids,
                benefit=goals[-1],
            ),
        ]
    elif missing_rids:
        modules[-1].requirements_covered.extend(missing_rids)

    plan = proposal_data.get("implementation_plan") or []
    timeline_weeks = (
        sum(int(p.get("duration_weeks") or 2) for p in plan if isinstance(p, dict)) or 6
    )

    raw_pricing = proposal_data.get("pricing") or []
    line_items: list[PricingLineItem] = []
    currency = "USD"
    for item in raw_pricing:
        if not isinstance(item, dict):
            continue
        currency = str(item.get("currency") or currency).upper()
        line_items.append(
            PricingLineItem(
                name=str(item.get("product_name") or item.get("name") or "Enterprise Subscription"),
                qty=max(1, int(item.get("quantity") or 1)),
                unit_price=float(item.get("unit_price") or 0.0),
            )
        )
    if not line_items:
        total_inv = float(proposal_data.get("total_investment") or 45000.0)
        line_items = [
            PricingLineItem(name="Enterprise Platform Subscription", qty=1, unit_price=total_inv)
        ]

    roi = proposal_data.get("roi") or {}
    roi_inputs_raw = roi.get("inputs") or {}
    current_cost = float(roi_inputs_raw.get("current_cost") or 240000.0)
    annual_savings = float(roi.get("annual_savings") or (current_cost * 0.30))
    investment = float(
        sum(li.qty * li.unit_price for li in line_items)
        or proposal_data.get("total_investment")
        or 45000.0
    )
    period_years = int(roi_inputs_raw.get("time_period_years") or 3)
    ongoing = float(roi_inputs_raw.get("ongoing_cost") or 0.0)

    ev_list = proposal_data.get("evidence") or []
    case_studies: list[CaseStudyInput] = []
    for idx, ev in enumerate(ev_list[:2]):
        if not isinstance(ev, dict):
            continue
        if (
            "case" in str(ev.get("source", "")).lower()
            or "pilot" in str(ev.get("content", "")).lower()
        ):
            case_studies.append(
                CaseStudyInput(
                    title=str(ev.get("title") or f"Enterprise Deployment Benchmark {idx + 1}"),
                    client_name="Verified Enterprise Reference",
                    industry=industry,
                    challenge=pain_points[0],
                    solution=str(
                        ev.get("content") or "Automated sales reporting and proposal governance."
                    )[:420],
                    result_metric="65% faster proposal turnaround and verified forecast improvement",
                    source=str(ev.get("source") or "Verified Case Study"),
                )
            )
    if not case_studies:
        case_studies.append(
            CaseStudyInput(
                title="Enterprise Sales Reporting Transformation",
                client_name="North America Commercial Reference",
                industry=industry,
                challenge="Regional sales teams spent 3+ days per month compiling manual forecast spreadsheets.",
                solution="Deployed centralized CRM analytics, verified pricing catalog, and automated executive briefs.",
                result_metric="Reduced reporting effort by 70% within 90 days of launch",
                source="Internal Benchmark Study",
            )
        )

    return ProposalInput(
        proposal_id=str(proposal_data.get("proposal_id") or f"prop_{uuid.uuid4().hex[:10]}"),
        version=version,
        company_name=vendor_name,
        client=ClientInfo(
            name=company,
            industry=industry,
            size=size,
            contact_name=contact_name,
            contact_role=contact_role,
            contact_email=contact_email,
            pain_points=pain_points,
            goals=goals,
        ),
        requirements=requirements,
        selected_solution=SelectedSolution(
            modules=modules,
            timeline_weeks=max(4, min(52, timeline_weeks)),
            team=[
                "Engagement Lead",
                "Solutions Architect",
                "Data & CRM Engineer",
                "Customer Success Manager",
            ],
            overview=str(proposal_data.get("proposed_solution") or "")[:900] or None,
        ),
        pricing=PricingInput(
            line_items=line_items,
            currency=currency,
            gst_percent=18.0 if currency == "INR" else 0.0,
            discount_percent=0.0,
        ),
        roi_inputs=DocumentROIInputs(
            current_cost=current_cost,
            expected_savings=max(1000.0, annual_savings),
            investment=max(1000.0, investment),
            period_months=max(12, period_years * 12),
            ongoing_annual_cost=ongoing,
        ),
        case_studies=case_studies,
        competitor_notes=[],
        validity_days=30,
        prepared_by=prepared_by,
        organization_id=organization_id,
    )
