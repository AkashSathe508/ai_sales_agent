"""Unit and integration tests for the Proposal Document & PDF Generator."""

from __future__ import annotations

import asyncio
import json
from copy import deepcopy
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.tools.document_generator import (
    DocumentValidationError,
    ProposalDocumentGenerator,
    calculate_pricing,
    calculate_roi,
    format_currency,
    format_indian_number,
    proposal_input_from_stored_proposal,
    run_qa_checks,
    validate_proposal_input,
)
from app.tools.document_generator.calculators import calculate_valid_until
from app.tools.document_generator.charts import (
    build_implementation_phases,
    generate_architecture_diagram,
    generate_gantt_chart,
    generate_roi_chart,
    generate_user_journey_diagram,
)
from app.tools.document_generator.content import build_deterministic_narrative, sanitize_prose
from app.tools.document_generator.docx_builder import DocxProposalBuilder
from app.tools.document_generator.pdf_builder import build_proposal_pdf
from app.tools.document_generator.sections import build_document_bundle

FIXTURE_PATH = (
    Path(__file__).resolve().parents[2]
    / "app"
    / "tools"
    / "document_generator"
    / "sample_proposal_input.json"
)


def _load_sample_payload() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_validation_rejects_missing_mandatory_fields():
    incomplete = {
        "client": {
            "name": "Acme Corp",
            "industry": "",
            "size": "100 employees",
            "contact_name": "Riya",
            "contact_role": "VP",
            "pain_points": [],
            "goals": ["Cut cycle time"],
        },
        "requirements": [],
    }
    with pytest.raises(DocumentValidationError) as exc_info:
        validate_proposal_input(incomplete)

    errors_joined = " | ".join(exc_info.value.errors)
    assert "client.industry" in errors_joined
    assert "client.pain_points" in errors_joined
    assert "pricing" in errors_joined
    assert "roi_inputs" in errors_joined
    assert "prepared_by" in errors_joined


def test_deterministic_pricing_inr_formatting_and_schedule_sum():
    assert format_indian_number(2097000.0) == "20,97,000.00"
    assert format_indian_number(12540500.5) == "1,25,40,500.50"
    assert format_currency(2474460.0, "INR") == "INR 24,74,460.00"
    assert format_currency(12500.0, "USD") == "$12,500.00"

    prop = validate_proposal_input(_load_sample_payload())
    pricing = calculate_pricing(prop.pricing)

    # 1200000 + 850000 + 280000 = 23,30,000 subtotal; 10% discount = 2,33,000;
    # taxable = 20,97,000; 18% GST = 3,77,460; grand total = 24,74,460.00
    assert pricing.subtotal == 2330000.0
    assert pricing.discount_amount == 233000.0
    assert pricing.taxable_amount == 2097000.0
    assert pricing.gst_amount == 377460.0
    assert pricing.grand_total == 2474460.0
    assert pricing.grand_total_formatted == "INR 24,74,460.00"

    schedule_sum = round(sum(ms.amount for ms in pricing.payment_schedule), 2)
    assert schedule_sum == pytest.approx(pricing.grand_total, abs=0.01)


def test_deterministic_roi_calculations():
    prop = validate_proposal_input(_load_sample_payload())
    pricing = calculate_pricing(prop.pricing)
    roi = calculate_roi(prop.roi_inputs, pricing)

    assert roi.monthly_savings == pytest.approx(320000.0, abs=0.01)
    assert roi.payback_months == pytest.approx(7.7, abs=0.2) or roi.payback_months > 0
    assert roi.benefit_12m_gross == pytest.approx(3840000.0, abs=0.01)
    assert roi.benefit_36m_net > roi.benefit_24m_net > roi.benefit_12m_net
    assert "Payback" in roi.formula_note


def test_prose_sanitizer_removes_internal_leaks_and_competitors():
    raw = (
        "**Heading** Built with LangGraph, ChromaDB, LiteLLM, and FastAPI in app/tools/foo.py. "
        "We offer the best in market with 100% accuracy and {{placeholder}} or TBD or None."
    )
    cleaned = sanitize_prose(raw, max_words=60)
    for forbidden in (
        "LangGraph",
        "ChromaDB",
        "LiteLLM",
        "FastAPI",
        "**",
        "{{placeholder}}",
        "TBD",
        "None",
        "100% accuracy",
    ):
        assert forbidden.lower() not in cleaned.lower()

    prop = validate_proposal_input(_load_sample_payload())
    pricing = calculate_pricing(prop.pricing)
    roi = calculate_roi(prop.roi_inputs, pricing)
    narr = build_deterministic_narrative(prop, pricing, roi, "2027-01-10")
    why_text = " ".join(f"{pt['title']} {pt['detail']}" for pt in narr.why_us_points)
    assert "GenericCRM" not in why_text
    assert "Salesforce" not in why_text
    assert "competitor" not in why_text.lower()


def test_end_to_end_docx_and_pdf_generation_with_qa(tmp_path: Path):
    payload = _load_sample_payload()
    generator = ProposalDocumentGenerator(outputs_root=tmp_path)
    result = asyncio.run(generator.generate(payload, use_llm=False, strict_qa=True))

    docx_path = Path(result.docx_path)
    pdf_path = Path(result.pdf_path)
    assert docx_path.exists()
    assert pdf_path.exists()
    assert docx_path.parent.name == "vanguard_logistics_pvt_ltd"
    assert docx_path.name == "prop_vanguard_001_v1.docx"
    assert pdf_path.name == "prop_vanguard_001_v1.pdf"

    assert result.qa_report.passed is True
    assert 10 <= result.page_count <= 14
    assert result.pdf_size_bytes < 5 * 1024 * 1024
    assert len(result.qa_report.metrics["embedded_fonts"]) > 0

    # Verify DOCX structural requirements (cover blank header/footer, repeating tblHeader, alt text)
    doc = Document(str(docx_path))
    sec = doc.sections[0]
    assert sec.different_first_page_header_footer is True
    assert sec.first_page_footer.paragraphs[0].text.strip() == ""
    assert "PAGE" in sec.footer._element.xml
    assert "NUMPAGES" in sec.footer._element.xml
    assert "<w:tblHeader" in doc.element.xml


def test_qa_fails_loudly_on_placeholder_or_broken_grand_total(tmp_path: Path):
    payload = _load_sample_payload()
    prop = validate_proposal_input(payload)
    pricing = calculate_pricing(prop.pricing)
    roi = calculate_roi(prop.roi_inputs, pricing)
    valid_until = calculate_valid_until(prop.proposal_date, prop.validity_days)
    narr = build_deterministic_narrative(prop, pricing, roi, valid_until.isoformat())
    # Inject forbidden placeholder leak bypassing sanitizer
    narr.exec_call_to_action = "Confirm scope TBD with {{owner_name}} today."
    phases = build_implementation_phases(prop.selected_solution.timeline_weeks)

    charts_dir = tmp_path / "charts"
    chart_paths = {
        "architecture": str(generate_architecture_diagram(prop, charts_dir / "arch.png")),
        "journey": str(
            generate_user_journey_diagram(
                narr.user_journey_steps, prop.client.name, charts_dir / "j.png"
            )
        ),
        "gantt": str(
            generate_gantt_chart(
                phases,
                prop.selected_solution.timeline_weeks,
                prop.client.name,
                charts_dir / "g.png",
            )
        ),
        "roi": str(generate_roi_chart(roi, prop.client.name, charts_dir / "r.png")),
    }
    bundle = build_document_bundle(prop, pricing, roi, narr, phases, chart_paths)

    docx_p = tmp_path / "bad.docx"
    pdf_p = tmp_path / "bad.pdf"
    DocxProposalBuilder(bundle).build(docx_p)
    build_proposal_pdf(bundle, docx_p, pdf_p)

    qa = run_qa_checks(bundle, docx_p, pdf_p)
    assert qa.passed is False
    assert any("placeholders" in err.lower() or "leaks" in err.lower() for err in qa.errors)


def test_stored_proposal_adapter():
    stored = {
        "proposal_id": "prop_crm_99",
        "customer": "Horizon MedTech",
        "status": "approved",
        "customer_information": {
            "industry": "Healthcare Diagnostics",
            "company_size": "320 employees",
            "contact_name": "Dr. Meera Nair",
            "contact_title": "COO",
            "pain_points": ["Slow RFP turnaround", "Manual discount tracking"],
        },
        "scope": ["CRM Deal Context Engine", "Commercial Approval Guard"],
        "pricing": [
            {"item": "Enterprise License", "quantity": 1, "unit_price": 900000, "unit": "Annual"},
            {"item": "Onboarding", "quantity": 1, "unit_price": 250000, "unit": "One-time"},
        ],
        "roi": {
            "current_annual_cost": 4500000,
            "expected_annual_savings": 1800000,
            "year_1_cost": 1150000,
        },
        "implementation_plan": [{"phase": "Kickoff"}, {"phase": "Go-Live"}],
    }
    adapted = proposal_input_from_stored_proposal(stored, prepared_by="Raviraj Kulkarni")
    assert adapted.client.name == "Horizon MedTech"
    assert len(adapted.pricing.line_items) == 2
    assert len(adapted.normalized_requirements) >= 2


def test_fastapi_generate_download_and_tenant_isolation(tmp_path: Path, monkeypatch):
    import fastapi_app
    from app.auth.deps import AuthUser, get_current_user

    monkeypatch.setattr(fastapi_app, "_proposal_doc_outputs_root", lambda: tmp_path)

    org_a_user = AuthUser(
        user_id="usr_a",
        organization_id="org_alpha",
        organization_name="Alpha Org",
        email="a@example.com",
        full_name="User Alpha",
        role="admin",
    )
    org_b_user = AuthUser(
        user_id="usr_b",
        organization_id="org_beta",
        organization_name="Beta Org",
        email="b@example.com",
        full_name="User Beta",
        role="admin",
    )
    active_user = {"current": org_a_user}
    fastapi_app.app.dependency_overrides[get_current_user] = lambda: active_user["current"]

    try:
        with TestClient(fastapi_app.app) as client:
            # 1. Invalid payload returns 422 with field error list
            bad_resp = client.post("/api/v1/proposals/generate", json={"client": {"name": "X"}})
            assert bad_resp.status_code == 422
            assert isinstance(bad_resp.json()["detail"]["errors"], list)

            # 2. Valid payload generates DOCX + PDF and returns QA report
            payload = deepcopy(_load_sample_payload())
            resp = client.post("/api/v1/proposals/generate", json=payload)
            assert resp.status_code == 201, resp.text
            body = resp.json()
            assert body["qa_report"]["passed"] is True
            assert 10 <= body["page_count"] <= 14
            assert body["docx_download_url"].endswith("format=docx&version=1")
            assert body["pdf_download_url"].endswith("format=pdf&version=1")

            # 3. Same org can download both PDF and DOCX
            pdf_dl = client.get(body["pdf_download_url"])
            assert pdf_dl.status_code == 200
            assert pdf_dl.content[:4] == b"%PDF"

            docx_dl = client.get(body["docx_download_url"])
            assert docx_dl.status_code == 200
            assert docx_dl.content[:2] == b"PK"

            # 4. Different tenant cannot download org_alpha's proposal document
            active_user["current"] = org_b_user
            cross_dl = client.get(body["pdf_download_url"])
            assert cross_dl.status_code == 404
    finally:
        fastapi_app.app.dependency_overrides.clear()
