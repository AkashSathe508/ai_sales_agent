"""Shared canonical document structure, section metadata, and client-facing tables for DOCX and PDF builders."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.tools.document_generator.calculators import calculate_valid_until
from app.tools.document_generator.charts import PALETTE
from app.tools.document_generator.schemas import (
    DocumentROISummary,
    GeneratedNarrative,
    PricingBreakdown,
    ProposalInput,
)

SECTION_TITLES: list[str] = [
    "Executive Summary",
    "Understanding of Client Needs",
    "Proposed Solution",
    "How It Works & User Journey",
    "Implementation Plan",
    "Pricing & Commercials",
    "ROI & Business Case",
    "Why Us & Differentiators",
    "Verified Case Studies",
    "Security, Compliance & Support",
    "Risks & Mitigation",
    "Terms, Next Steps & Acceptance",
    "Appendix: Feature Catalog & Glossary",
]


@dataclass
class DocumentBundle:
    """Validated data, deterministic calculations, sanitized narrative, and chart assets."""

    proposal: ProposalInput
    pricing: PricingBreakdown
    roi: DocumentROISummary
    narrative: GeneratedNarrative
    phases: list[dict[str, Any]]
    valid_until_str: str
    chart_paths: dict[str, str]
    section_titles: list[str]
    security_rows: list[list[str]]
    risk_rows: list[list[str]]
    client_responsibilities: list[str]
    commercial_assumptions: list[str]
    terms_clauses: list[tuple[str, str]]
    cta_steps: list[tuple[str, str]]
    glossary_rows: list[list[str]]
    palette: dict[str, str]


def build_document_bundle(
    proposal: ProposalInput,
    pricing: PricingBreakdown,
    roi: DocumentROISummary,
    narrative: GeneratedNarrative,
    phases: list[dict[str, Any]],
    chart_paths: dict[str, str],
) -> DocumentBundle:
    """Assemble all client-facing sections, tables, and governance clauses from one single source of truth."""
    client_name = proposal.client.name
    valid_until = calculate_valid_until(proposal.proposal_date, proposal.validity_days)
    valid_until_str = valid_until.isoformat()

    security_rows = [
        [
            "Tenant & Data Isolation",
            f"{client_name} commercial data, pricing rules, and proposal records remain strictly isolated within dedicated tenant boundaries with AES-256 encryption at rest and TLS 1.3 in transit.",
        ],
        [
            "Role-Based Access Control (RBAC)",
            f"Granular role permissions separate draft authoring from pricing approval and executive sign-off across {client_name}'s sales, finance, and leadership teams.",
        ],
        [
            "Immutable Audit Trails",
            "Every requirement mapping, price modification, approval gate decision, and client document export is timestamped with user identity for compliance audits.",
        ],
        [
            "SLA & Enterprise Support",
            "99.9% platform availability SLA, 4-hour P1 incident response during business hours (Mon-Sat, 08:00-20:00 IST), and a named implementation lead through hypercare.",
        ],
    ]

    risk_rows = [
        [
            "R-01",
            "CRM field inconsistency delays automated deal context capture",
            "Medium",
            "Week 1 data quality audit + automated validation defaults before Phase 2 cutover.",
        ],
        [
            "R-02",
            "Commercial approval bottlenecks across finance and regional leads",
            "Low",
            f"Configure threshold-based approval routing aligned to {client_name}'s discount policy in Week 2.",
        ],
        [
            "R-03",
            "Slow sales rep adoption during live pipeline quarters",
            "Medium",
            "Role-tailored workshops, champion onboarding, and 2-week post-launch hypercare coaching.",
        ],
        [
            "R-04",
            "Security or procurement review delays go-live target",
            "Low",
            "Deliver complete security architecture pack and RBAC test report during Week 1 kickoff.",
        ],
    ]

    client_responsibilities = [
        f"Nominate an executive sponsor ({proposal.client.contact_name}) and CRM administrator within 5 business days of kickoff.",
        "Provide read/sync sandbox credentials and historical approved templates/case studies by end of Week 1.",
        "Complete User Acceptance Testing (UAT) sign-off within 4 business days of Phase 3 staging readiness.",
        "Attend weekly 30-minute governance checkpoints to keep deployment aligned with launch milestones.",
    ]

    commercial_assumptions = [
        f"All figures are quoted in {pricing.currency} and reflect the scoped modules for {client_name} ({proposal.client.size}).",
        f"Applicable GST at {pricing.gst_percent:.0f}% is itemized separately as {pricing.gst_amount_formatted} and invoiced at statutory rates prevailing on billing date.",
        f"Discount of {pricing.discount_percent:.1f}% ({pricing.discount_amount_formatted}) applies upon written confirmation on or before {valid_until_str}.",
        "Standard implementation covers up to 3 core workflow integrations; additional bespoke ERP connectors can be scoped via change request.",
    ]

    terms_clauses = [
        (
            "Proposal Validity",
            f"This proposal and commercial schedule remain valid for {proposal.validity_days} calendar days until {valid_until_str}.",
        ),
        (
            "Payment Terms",
            "Invoices are payable within 15 days (Net 15) from milestone sign-off per the Payment Schedule totaling "
            f"{pricing.grand_total_formatted} (inclusive of GST).",
        ),
        (
            "Intellectual Property",
            f"{client_name} retains 100% ownership of all uploaded client records, CRM data, and generated proposals; "
            f"{proposal.company_name} retains title to underlying platform software and standard connectors.",
        ),
        (
            "Confidentiality",
            f"Both parties agree to treat commercial rates, architectural documentation, and customer case evidence strictly as Confidential Information for 3 years.",
        ),
    ]

    cta_steps = [
        (
            "Step 1 — Sign & Confirm Scope",
            f"Return countersigned acceptance below to {proposal.prepared_by} ({proposal.prepared_by_email}) on or before {valid_until_str}.",
        ),
        (
            "Step 2 — Week 1 Kickoff & Sandbox Access",
            "Convene a 45-minute kickoff with sales operations and IT security to provision tenant RBAC and CRM sandbox sync.",
        ),
        (
            f"Step 3 — Launch within {proposal.selected_solution.timeline_weeks} Weeks",
            f"Execute phased milestones through pilot UAT so {client_name} achieves payback in {roi.payback_display}.",
        ),
    ]

    glossary_rows = [
        [
            "Deterministic Pricing Engine",
            "Code-enforced calculator that computes line totals, discounts, GST, and payment schedules with zero manual rounding drift.",
        ],
        [
            "Payback Period",
            "Number of months required for cumulative operational savings net of ongoing costs to recover initial implementation investment.",
        ],
        [
            "Approval Gate",
            "Mandatory governance checkpoint requiring authorized reviewer sign-off before commercial documents leave draft status.",
        ],
        [
            "RBAC",
            "Role-Based Access Control restricting data visibility and commercial approvals strictly by verified user role.",
        ],
    ]

    return DocumentBundle(
        proposal=proposal,
        pricing=pricing,
        roi=roi,
        narrative=narrative,
        phases=phases,
        valid_until_str=valid_until_str,
        chart_paths=chart_paths,
        section_titles=SECTION_TITLES,
        security_rows=security_rows,
        risk_rows=risk_rows,
        client_responsibilities=client_responsibilities,
        commercial_assumptions=commercial_assumptions,
        terms_clauses=terms_clauses,
        cta_steps=cta_steps,
        glossary_rows=glossary_rows,
        palette=PALETTE,
    )
