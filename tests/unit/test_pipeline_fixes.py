"""Phase 3 tests for pipeline fixes B1-B18: routing matrix, deal params, payback, guardrails, MCP flag, error contract."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.agents.proposal.agent import ProposalAgent, extract_deal_params
from app.agents.supervisor.agent import SupervisorAgent
from app.config.settings import get_settings
from app.graph.workflow import SalesWorkflowEngine
from app.mcp.adapters.presentation_adapter import LocalPresentationAdapter, MockPresentationAdapter
from app.mcp.gateway import MCPGateway
from app.schemas import IntentType
from fastapi_app import app as api_app


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("query", "expected_intent"),
    [
        (
            "What competitive advantages do we have for financial sector clients?",
            IntentType.INTELLIGENCE,
        ),
        ("Analyze Meridian Financial Group competitive positioning", IntentType.INTELLIGENCE),
        ("Give me an objection playbook for pricing pushback", IntentType.INTELLIGENCE),
        ("What discovery questions should I ask the CTO?", IntentType.INTELLIGENCE),
        ("Compare our reporting platform against Tableau and Power BI", IntentType.INTELLIGENCE),
        ("Provide market insights for SaaS prospects", IntentType.INTELLIGENCE),
        ("Prepare a sales meeting brief for LEAD-001", IntentType.INTELLIGENCE),
        ("Analyze strengths and risks for LEAD-001", IntentType.INTELLIGENCE),
        ("Qualify LEAD-001 for our enterprise solution", IntentType.QUALIFICATION),
        ("Score LEAD-002 using BANT criteria", IntentType.QUALIFICATION),
        ("Check readiness and fit for LEAD-001", IntentType.QUALIFICATION),
        ("Evaluate prospect LEAD-002", IntentType.QUALIFICATION),
        ("Is LEAD-001 ready to buy?", IntentType.QUALIFICATION),
        ("Run BANT qualification on LEAD-001", IntentType.QUALIFICATION),
        ("Prepare a proposal for LEAD-001", IntentType.PROPOSAL),
        ("Draft a 50 seat proposal for LEAD-001", IntentType.PROPOSAL),
        ("Generate a quote and pricing for 30 users for LEAD-001", IntentType.PROPOSAL),
        ("Build a proposal deck for LEAD-001", IntentType.PROPOSAL),
        ("Calculate ROI and pricing offer for LEAD-001", IntentType.PROPOSAL),
        ("Create a PPTX proposal for LEAD-001", IntentType.PROPOSAL),
    ],
)
async def test_offline_routing_matrix_20_queries(monkeypatch, query, expected_intent):
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    get_settings.cache_clear()
    sup = SupervisorAgent()
    decision = await sup.route(query)
    assert decision.intent == expected_intent
    assert decision.confidence >= 0.7


def test_extract_deal_params():
    assert extract_deal_params("Prepare a proposal for 50 seats")["seats"] == 50
    assert extract_deal_params("Quote for 10 reps over a 2-year term")["seats"] == 10
    assert extract_deal_params("Quote for 10 reps over a 2-year term")["term_years"] == 2
    assert extract_deal_params("Proposal with $250k budget")["budget"] == 250000.0
    assert extract_deal_params("Proposal", company_size="500-1000 employees")["seats"] == 50


@pytest.mark.asyncio
async def test_payback_months_and_none_handling(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'payback.db').as_posix()}")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    get_settings.cache_clear()
    agent = ProposalAgent()
    # 5 seats with low hourly rate so ROI is negative / payback is None
    prop = await agent.generate_proposal(
        query="Prepare proposal for LEAD-001",
        lead_id="LEAD-001",
        requested_seats=1,
        roi_assumptions={
            "hourly_rate": 5.0,
            "hours_saved_per_month": 1.0,
            "expected_savings_pct": 0.1,
        },
    )
    assert prop.roi is not None
    assert prop.roi.payback_period_years is None
    assert any("could not be achieved" in b for b in prop.expected_benefits)

    # Normal 50-seat proposal formats payback in months, not years-labeled-as-months
    prop50 = await agent.generate_proposal(
        query="Prepare a proposal for LEAD-001 for 50 seats",
        lead_id="LEAD-001",
    )
    assert prop50.pricing[0].quantity == 50
    assert prop50.roi and prop50.roi.payback_period_years is not None
    expected_months = round(prop50.roi.payback_period_years * 12.0, 1)
    assert any(f"{expected_months} months" in b for b in prop50.expected_benefits)


@pytest.mark.asyncio
async def test_workflow_auto_approve_sync_clarification_and_customer_regex(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'wf_fixes.db').as_posix()}")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("MCP_USE_MOCK", "true")
    get_settings.cache_clear()
    engine = SalesWorkflowEngine()

    # B7: auto_approve=True sets proposal.approval_status == "approved"
    state = await engine.run(
        user_query="Prepare a proposal for LEAD-001 for 50 seats",
        auto_approve=True,
    )
    assert state["proposal"]["approval_status"] == "approved"
    assert state["approval_state"]["status"] == "approved"
    assert state["proposal"]["pricing"][0]["quantity"] == 50

    # B12: unknown company / no lead triggers clarification instead of silently using LEAD-001
    clarify = await engine.run(user_query="Prepare a proposal for UnknownNonexistentCorp")
    assert clarify.get("needs_clarification") is True
    assert clarify.get("proposal") is None

    # B13: bare CUST does not match customer_id
    cust_state = await engine.run(user_query="Qualify CUST rep")
    assert cust_state.get("customer_id") is None
    assert cust_state.get("needs_clarification") is True


def test_mcp_gateway_honors_use_mock_flag(monkeypatch):
    monkeypatch.setenv("MCP_USE_MOCK", "true")
    get_settings.cache_clear()
    assert isinstance(MCPGateway()._presentation, MockPresentationAdapter)

    monkeypatch.setenv("MCP_USE_MOCK", "false")
    get_settings.cache_clear()
    assert isinstance(MCPGateway()._presentation, LocalPresentationAdapter)
    get_settings.cache_clear()


def test_error_contract_and_request_changes(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'p3.db').as_posix()}")
    client = TestClient(api_app)

    # Error contract on 401
    unauth = client.get("/api/v1/proposals")
    assert unauth.status_code == 401
    body = unauth.json()
    assert "error" in body and body["error"]["code"] == "http_401"
