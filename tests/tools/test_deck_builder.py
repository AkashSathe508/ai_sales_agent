"""Phase 4 unit and geometry tests for the 12-slide themed PPTX deck builder."""

from __future__ import annotations

import pytest
from pptx import Presentation

from app.mcp.adapters.presentation_adapter import LocalPresentationAdapter
from app.mcp.gateway import MCPGateway
from app.presentation.deck_builder import build_proposal_deck
from app.schemas import (
    Evidence,
    ImplementationMilestone,
    PricingResult,
    Proposal,
    RetrievalMethod,
    ROIInputs,
    ROIResult,
    SolutionComponent,
)


@pytest.mark.asyncio
async def test_12_slide_deck_builder_geometry_table_chart_and_notes(tmp_path):
    adapter = LocalPresentationAdapter(output_dir=tmp_path)
    gateway = MCPGateway(presentation_adapter=adapter)

    pricing = [
        PricingResult(
            product_id="PROD-REP-01",
            product_name="Sales Reporting Pro",
            quantity=50,
            unit_price=1200.0,
            discount_pct=0.15,
            total_price=51000.0,
            currency="USD",
            billing_frequency="annual",
            pricing_version="2026.1",
        ),
        PricingResult(
            product_id="PROD-IMP-01",
            product_name="Enterprise Implementation Package",
            quantity=1,
            unit_price=15000.0,
            discount_pct=0.0,
            total_price=15000.0,
            currency="USD",
            billing_frequency="one-time",
            pricing_version="2026.1",
        ),
    ]
    roi = ROIResult(
        inputs=ROIInputs(
            current_cost=600000.0,
            expected_savings_pct=0.30,
            implementation_cost=15000.0,
            time_period_years=3,
            ongoing_cost=51000.0,
        ),
        annual_savings=180000.0,
        net_benefit=372000.0,
        roi_percentage=221.4,
        payback_period_years=0.12,
        three_year_benefit=372000.0,
    )
    proposal = Proposal(
        proposal_id="prop_deck_001",
        customer_information={
            "company_name": "Tata Consultancy Services",
            "industry": "IT Services",
            "company_size": "10000+ employees",
            "pain_points": [
                "Manual reporting " + ("very long bullet text " * 12) for _ in range(8)
            ],
        },
        executive_summary="Modernize revenue reporting and executive pipeline forecasting across 50 seats.",
        customer_problem="Manual spreadsheets consume 10+ hours/rep/month.",
        proposed_solution="Deploy SalesPilot AI with Sales Reporting Pro across 50 seats.",
        solution_components=[
            SolutionComponent(
                product_id="PROD-REP-01",
                product_name="Sales Reporting Pro",
                description="Automated reporting & velocity analytics.",
                pricing=pricing[0],
            )
        ],
        implementation_plan=[
            ImplementationMilestone(
                milestone="Phase 1", duration_weeks=2, deliverables=["OAuth", "Schema"]
            ),
            ImplementationMilestone(
                milestone="Phase 2", duration_weeks=2, deliverables=["Dashboards"]
            ),
        ],
        expected_benefits=["Recover 10 hours/month per rep", "Payback in 1.4 months"],
        roi=roi,
        pricing=pricing,
        total_investment=66000.0,
        assumptions=["50 seats over 3-year horizon."],
        risks=["Security review timeline."],
        evidence=[
            Evidence(
                evidence_id="ev_tata_1",
                document_id="doc_tata",
                chunk_id="c0",
                source="Tata/case_study.md",
                title="Tata Case Study",
                content="Tata achieved 80% faster executive pipeline reviews.",
                relevance_score=0.95,
                retrieval_method=RetrievalMethod.HYBRID,
            )
        ],
    )

    result, slide_titles = await build_proposal_deck(
        proposal, gateway, prepared_by="Test Author", version=1
    )
    assert result.slide_count == 12
    assert len(slide_titles) == 12
    assert result.file_path is not None

    prs = Presentation(result.file_path)
    assert len(prs.slides) == 12

    has_table = False
    has_chart = False
    table_total_found = False

    for slide in prs.slides:
        # Every slide has speaker notes
        assert slide.has_notes_slide
        assert len(slide.notes_slide.notes_text_frame.text.strip()) > 0

        for shape in slide.shapes:
            # Verify no shape exceeds slide bounds (with 1-EMU tolerance)
            assert shape.left >= 0
            assert shape.top >= 0
            assert shape.left + shape.width <= prs.slide_width + 100
            assert shape.top + shape.height <= prs.slide_height + 100

            if shape.has_table:
                has_table = True
                for row in shape.table.rows:
                    row_text = " ".join(cell.text for cell in row.cells)
                    if "$66,000.00" in row_text:
                        table_total_found = True
            if shape.has_chart:
                has_chart = True

    assert has_table
    assert table_total_found
    assert has_chart
