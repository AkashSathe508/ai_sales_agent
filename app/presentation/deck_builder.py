"""Deterministic 12-slide 16:9 PowerPoint deck builder routed through MCPGateway."""

from __future__ import annotations

from datetime import datetime, timezone

from app.config.settings import get_settings
from app.mcp.gateway import MCPGateway
from app.schemas import PresentationResult, Proposal


async def build_proposal_deck(
    proposal: Proposal,
    gateway: MCPGateway,
    *,
    prepared_by: str | None = None,
    version: int = 1,
) -> tuple[PresentationResult, list[str]]:
    """Build a 12-slide themed presentation deck through allowlisted MCP operations."""
    brand = get_settings().app.brand_name
    company = proposal.customer_information.get("company_name") or "Enterprise Client"
    pres_id = f"pres_{proposal.proposal_id.replace('prop_', '')}_v{version}"
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    slide_titles: list[str] = []

    async def _add_notes(slide_idx: int, notes: str) -> None:
        await gateway.call_tool(
            "add_notes",
            {"presentation_id": pres_id, "slide_index": slide_idx, "notes": notes},
            agent_name="proposal",
        )

    # 1. Title Slide
    title_str = f"{brand} Proposal for {company}"
    slide_titles.append(title_str)
    await gateway.call_tool(
        "create_presentation",
        {
            "presentation_id": pres_id,
            "title": title_str,
            "subtitle": proposal.executive_summary[:140],
            "company": company,
            "prepared_by": prepared_by or brand,
            "date": date_str,
        },
        agent_name="proposal",
    )
    await _add_notes(
        0, f"Open the executive briefing for {company}. Highlight {proposal.executive_summary}"
    )

    # 2. Agenda
    agenda_items = [
        "1. Customer Snapshot & Current Challenges",
        "2. Why Now & Cost of Status Quo",
        "3. Proposed Solution & Architecture",
        "4. Investment & Catalog Pricing Breakdown",
        "5. Deterministic ROI & Payback Forecast",
        "6. Implementation Roadmap, Case Study & Next Steps",
    ]
    slide_titles.append("Agenda")
    res = await gateway.call_tool(
        "add_slide",
        {"presentation_id": pres_id, "title": "Agenda", "content": agenda_items},
        agent_name="proposal",
    )
    await _add_notes(
        res["slide_index"], "Walk through today's discussion agenda and decision milestones."
    )

    # 3. Customer Snapshot & Challenges
    pain_points = proposal.customer_information.get("pain_points") or [proposal.customer_problem]
    profile_lines = [
        f"Organization: {company}",
        f"Industry: {proposal.customer_information.get('industry') or 'Not specified'}",
        f"Company Size: {proposal.customer_information.get('company_size') or 'Not specified'}",
        f"Primary Contact: {proposal.customer_information.get('contact_name') or 'Not specified'}",
        f"Current Solution: {proposal.customer_information.get('current_solution') or 'Manual spreadsheets'}",
    ]
    slide_titles.append("Customer Snapshot & Challenges")
    res = await gateway.call_tool(
        "add_slide",
        {
            "presentation_id": pres_id,
            "title": "Customer Snapshot & Challenges",
            "layout": "two_column",
            "left_title": "Account Profile",
            "left_items": profile_lines,
            "right_title": "Documented Pain Points",
            "right_items": [str(p) for p in pain_points],
        },
        agent_name="proposal",
    )
    await _add_notes(
        res["slide_index"],
        f"Confirm verified CRM pain points for {company} before presenting the solution.",
    )

    # 4. Why Now / Business Impact
    why_now = [proposal.customer_problem] + proposal.expected_benefits[:4]
    slide_titles.append("Why Now & Business Impact")
    res = await gateway.call_tool(
        "add_slide",
        {
            "presentation_id": pres_id,
            "title": "Why Now & Business Impact",
            "content": why_now,
        },
        agent_name="proposal",
    )
    await _add_notes(
        res["slide_index"], "Connect operational reporting delays to executive pipeline visibility."
    )

    # 5. Proposed Solution & Components
    comp_lines = [proposal.proposed_solution] + [
        f"{c.product_name} ({c.product_id}): {c.description}" for c in proposal.solution_components
    ]
    slide_titles.append("Proposed Solution & Components")
    res = await gateway.call_tool(
        "add_slide",
        {
            "presentation_id": pres_id,
            "title": "Proposed Solution & Components",
            "content": comp_lines,
        },
        agent_name="proposal",
    )
    await _add_notes(
        res["slide_index"], "Present the modular solution components mapped to catalog SKUs."
    )

    # 6. How It Works (Architecture Diagram)
    arch_steps = [
        "CRM & Knowledge Ingestion: Sync leads, interactions, and company playbooks.",
        "Multi-Agent Analysis: LangGraph Supervisor routes qualification, RAG intelligence & proposal.",
        "Deterministic Financial Engine: Catalog pricing + verified ROI calculations with zero guesswork.",
        "Approval & Deck Export: Human approval gate triggers branded PowerPoint generation.",
    ]
    slide_titles.append("How It Works — Architecture")
    res = await gateway.call_tool(
        "add_slide",
        {
            "presentation_id": pres_id,
            "title": "How It Works — Architecture",
            "layout": "architecture",
            "content": arch_steps,
        },
        agent_name="proposal",
    )
    await _add_notes(
        res["slide_index"],
        "Explain how deterministic tools isolate pricing and ROI from LLM prose.",
    )

    # 7. Pricing Table (Native Table)
    pricing_rows: list[list[str]] = []
    for p in proposal.pricing:
        unit_p = p.unit_price if p.unit_price is not None else 0.0
        tot_p = p.total_price if p.total_price is not None else 0.0
        pricing_rows.append(
            [
                p.product_id,
                p.product_name,
                str(p.quantity),
                f"${unit_p:,.2f}",
                f"${tot_p:,.2f}",
                getattr(p, "billing_frequency", None) or "Annual",
            ]
        )
    total_inv = (
        proposal.total_investment
        if proposal.total_investment is not None
        else (sum((p.total_price or 0.0) for p in proposal.pricing) if proposal.pricing else None)
    )
    total_inv_str = f"${total_inv:,.2f}" if total_inv is not None else "Not available"
    pricing_rows.append(
        [
            "Total",
            "Total First-Year Investment",
            "",
            "",
            total_inv_str,
            "USD",
        ]
    )
    slide_titles.append("Investment & Catalog Pricing")
    res = await gateway.call_tool(
        "add_table",
        {
            "presentation_id": pres_id,
            "title": "Investment & Catalog Pricing",
            "headers": ["SKU", "Product", "Qty", "Unit Price", "Total", "Billing"],
            "rows": pricing_rows,
            "footnote": "All line items are retrieved directly from the verified pricing catalog.",
        },
        agent_name="proposal",
    )
    await _add_notes(
        res["slide_index"],
        f"Total first-year investment is {total_inv_str} across {len(proposal.pricing)} line items.",
    )

    # 8. ROI & Native Chart
    roi = proposal.roi
    if roi:
        years = max(1, roi.inputs.time_period_years)
        categories = [f"Year {y}" for y in range(1, years + 1)]
        cum_cost = [
            round(roi.inputs.implementation_cost + roi.inputs.ongoing_cost * y, 2)
            for y in range(1, years + 1)
        ]
        cum_savings = [round(roi.annual_savings * y, 2) for y in range(1, years + 1)]
        payback_str = (
            f"{round(roi.payback_period_years * 12, 1)} mo"
            if roi.payback_period_years is not None
            else "N/A"
        )
        kpis = [
            {"label": "Annual Savings", "value": f"${roi.annual_savings:,.0f}"},
            {"label": "Net Benefit", "value": f"${roi.net_benefit:,.0f}"},
            {"label": "Verified ROI", "value": f"{roi.roi_percentage:.1f}%"},
            {"label": "Payback Period", "value": payback_str},
        ]
    else:
        categories = ["Year 1", "Year 2", "Year 3"]
        cum_cost = [0.0, 0.0, 0.0]
        cum_savings = [0.0, 0.0, 0.0]
        kpis = [{"label": "ROI", "value": "Not available"}]

    slide_titles.append("Deterministic ROI & Cumulative Value")
    res = await gateway.call_tool(
        "add_chart",
        {
            "presentation_id": pres_id,
            "title": "Deterministic ROI & Cumulative Value",
            "kpis": kpis,
            "categories": categories,
            "series": [
                {"name": "Cumulative Cost ($)", "values": cum_cost},
                {"name": "Cumulative Savings ($)", "values": cum_savings},
            ],
        },
        agent_name="proposal",
    )
    await _add_notes(
        res["slide_index"], "Review deterministic ROI metrics and cumulative cost vs. savings."
    )

    # 9. Implementation Roadmap
    roadmap_lines = [
        f"{m.milestone} ({m.duration_weeks} wks): {', '.join(m.deliverables)}"
        for m in proposal.implementation_plan
    ] or ["Phased 6-week onboarding and CRM integration rollout."]
    slide_titles.append("Implementation Roadmap")
    res = await gateway.call_tool(
        "add_slide",
        {
            "presentation_id": pres_id,
            "title": "Implementation Roadmap",
            "content": roadmap_lines,
        },
        agent_name="proposal",
    )
    await _add_notes(
        res["slide_index"],
        "Outline week-by-week implementation milestones and client prerequisites.",
    )

    # 10. Case Study (from company folder / RAG evidence)
    if proposal.evidence:
        case_lines = [
            f"[{ev.source}] {ev.title}: {ev.content[:220]}" for ev in proposal.evidence[:4]
        ]
    else:
        case_lines = ["No company-specific case study documents attached to this run."]
    slide_titles.append("Relevant Case Study & Evidence")
    res = await gateway.call_tool(
        "add_slide",
        {
            "presentation_id": pres_id,
            "title": "Relevant Case Study & Evidence",
            "content": case_lines,
        },
        agent_name="proposal",
    )
    await _add_notes(res["slide_index"], "Cite verified case studies and knowledge base sources.")

    # 11. Assumptions & Risks
    slide_titles.append("Key Assumptions & Risks")
    res = await gateway.call_tool(
        "add_slide",
        {
            "presentation_id": pres_id,
            "title": "Key Assumptions & Risks",
            "layout": "two_column",
            "left_title": "Modeling Assumptions",
            "left_items": proposal.assumptions or ["Standard enterprise licensing terms apply."],
            "right_title": "Risks & Mitigations",
            "right_items": proposal.risks or ["None identified."],
        },
        agent_name="proposal",
    )
    await _add_notes(
        res["slide_index"],
        "Align early on implementation assumptions and security review timelines.",
    )

    # 12. Next Steps & Sources
    sources = [f"Source: {ev.source} ({ev.title})" for ev in proposal.evidence[:4]]
    next_steps = [
        "1. Confirm license count and commercial terms.",
        "2. Schedule CRM OAuth & security review kickoff.",
        "3. Execute order form and initiate Week 1 onboarding.",
    ] + sources
    slide_titles.append("Next Steps & Verified Sources")
    res = await gateway.call_tool(
        "add_slide",
        {
            "presentation_id": pres_id,
            "title": "Next Steps & Verified Sources",
            "content": next_steps,
        },
        agent_name="proposal",
    )
    await _add_notes(res["slide_index"], "Confirm next meeting date and stakeholders for sign-off.")

    # Export PPTX
    safe_company = "".join(ch if ch.isalnum() else "_" for ch in company).strip("_") or "Client"
    filename = f"{safe_company}_Proposal_v{version}.pptx"
    export_res = await gateway.call_tool(
        "export_pptx",
        {"presentation_id": pres_id, "filename": filename},
        agent_name="proposal",
    )

    result = PresentationResult(
        presentation_id=pres_id,
        status=export_res.get("status", "exported"),
        file_path=export_res.get("file_path"),
        file_size_bytes=export_res.get("file_size_bytes"),
        slide_count=export_res.get("slide_count", len(slide_titles)),
    )
    return result, slide_titles
