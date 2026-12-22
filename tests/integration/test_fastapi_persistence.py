"""API persistence, approval, download, and tenant-scope checks."""

from __future__ import annotations

from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
import pytest

import app.main as main_module
from app.auth.rate_limit import login_rate_limiter
from fastapi_app import app as api_app


@pytest.fixture(autouse=True)
def prevent_live_llm(monkeypatch):
    """Keep these API tests hermetic if a workflow starts invoking an agent."""
    from app.llm.service import LLMService

    login_rate_limiter.reset()
    monkeypatch.setattr(
        LLMService,
        "structured_generate",
        AsyncMock(side_effect=AssertionError("API test attempted a live LLM call")),
    )


def _register_headers(client: TestClient, email: str, org_name: str) -> tuple[dict[str, str], str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Test Admin",
            "organization_name": org_name,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]["id"]


def _workflow_result():
    return {
        "request_id": "req_test_001",
        "agent_run_id": "run_test_001",
        "intent": "proposal",
        "lead_id": "LEAD-001",
        "customer_id": None,
        "proposal": {
            "proposal_id": "prop_test_001",
            "customer_information": {"company_name": "Meridian Financial Group"},
            "executive_summary": "A proposal based on verified CRM information.",
            "customer_problem": "Manual reporting limits pipeline visibility.",
            "proposed_solution": "Automate the reporting workflow.",
            "solution_components": [],
            "implementation_plan": [],
            "expected_benefits": [],
            "roi": None,
            "pricing": [],
            "total_investment": None,
            "assumptions": [],
            "risks": [],
            "evidence": [],
            "approval_status": "pending",
        },
        "tool_results": [
            {
                "tool_name": "crm_tool",
                "tool_call_id": "tool_test_001",
                "success": True,
                "latency_ms": 3.0,
                "data": {},
            }
        ],
        "errors": [],
    }


def test_run_proposal_approval_and_presentation_download(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'sales.db').as_posix()}")
    monkeypatch.setattr(
        main_module, "run_agent_workflow", AsyncMock(return_value=_workflow_result())
    )
    client = TestClient(api_app)
    headers, user_id = _register_headers(client, "admin1@sales.test", "Sales Org 1")

    response = client.post(
        "/api/v1/agent/run",
        headers=headers,
        json={
            "query": "Prepare a proposal for LEAD-001",
            "organization_id": "attacker-org",
            "user_id": "attacker-user",
        },
    )
    assert response.status_code == 200
    run_id = response.json()["run_id"]
    assert client.get(f"/api/v1/agent/runs/{run_id}", headers=headers).status_code == 200

    proposals = client.get("/api/v1/proposals", headers=headers).json()["proposals"]
    assert len(proposals) == 1
    assert proposals[0]["status"] == "Pending"
    assert proposals[0]["lead_id"] == "LEAD-001"
    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert summary["proposals"] == 1
    assert summary["pending_approvals"] == 1
    assert any(
        row["status"] == "Pending" and row["count"] == 1 for row in summary["proposals_by_status"]
    )
    assert len(summary["leads_by_industry"]) >= 1
    assert len(summary["recent_activities"]) >= 1
    assert client.get("/ready").status_code == 200
    search_res = client.get("/api/v1/search", params={"q": "Meridian"}, headers=headers)
    assert search_res.status_code == 200
    assert any("Meridian" in item["company_name"] for item in search_res.json()["leads"])
    assert len(search_res.json()["proposals"]) == 1
    activities = client.get("/api/v1/activities", headers=headers).json()["activities"]
    assert len(activities) >= 2
    assert {entry["correlationId"] for entry in activities} == {"req_test_001"}

    decision = client.post(
        "/api/v1/proposals/prop_test_001/approve",
        headers=headers,
        json={"reason": "Reviewed"},
    )
    assert decision.status_code == 200, decision.text
    assert decision.json()["proposal"]["status"] == "Approved"
    assert decision.json()["proposal"]["approvalHistory"][0]["reviewer"] == user_id

    download = client.get("/api/v1/proposals/prop_test_001/presentation/download", headers=headers)
    assert download.status_code == 200
    assert download.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    )
    assert download.content[:2] == b"PK"


def test_validation_422_and_workflow_failure_503(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'errors.db').as_posix()}")
    client = TestClient(api_app)
    headers, _ = _register_headers(client, "admin2@sales.test", "Sales Org 2")
    assert client.post("/api/v1/agent/run", headers=headers, json={"query": "x"}).status_code == 422

    async def fail_workflow(**kwargs):
        raise RuntimeError("workflow unavailable")

    monkeypatch.setattr(main_module, "run_agent_workflow", fail_workflow)
    response = client.post(
        "/api/v1/agent/run",
        headers=headers,
        json={"query": "Analyze LEAD-001"},
    )
    assert response.status_code == 503


def test_rejection_persists_reviewer_reason_and_status(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'reject.db').as_posix()}")
    monkeypatch.setattr(
        main_module, "run_agent_workflow", AsyncMock(return_value=_workflow_result())
    )
    client = TestClient(api_app)
    headers, user_id = _register_headers(client, "admin3@sales.test", "Sales Org 3")
    created = client.post(
        "/api/v1/agent/run",
        headers=headers,
        json={"query": "Prepare proposal for LEAD-001"},
    )
    assert created.status_code == 200

    rejected = client.post(
        "/api/v1/proposals/prop_test_001/reject",
        headers=headers,
        json={"reason": "Need more evidence"},
    )
    assert rejected.status_code == 200
    details = client.get("/api/v1/proposals/prop_test_001", headers=headers).json()
    assert details["status"] == "Rejected"
    assert details["approvalHistory"][0]["reviewer"] == user_id
    assert details["approvalHistory"][0]["reason"] == "Need more evidence"


def test_jwt_identity_scopes_runs_and_proposals(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'tenants.db').as_posix()}")
    monkeypatch.setattr(
        main_module, "run_agent_workflow", AsyncMock(return_value=_workflow_result())
    )
    client = TestClient(api_app)

    assert client.get("/api/v1/proposals").status_code == 401
    headers_a, _ = _register_headers(client, "a@tenant.test", "Org A")
    headers_b, _ = _register_headers(client, "b@tenant.test", "Org B")

    created = client.post(
        "/api/v1/agent/run",
        headers=headers_a,
        json={"query": "Prepare proposal for LEAD-001", "organization_id": "org-b"},
    )
    assert created.status_code == 200
    run_id = created.json()["run_id"]
    assert client.get(f"/api/v1/agent/runs/{run_id}", headers=headers_b).status_code == 404
    assert client.get("/api/v1/proposals", headers=headers_b).json()["total"] == 0
    assert client.get("/api/v1/proposals/prop_test_001", headers=headers_b).status_code == 404


def test_update_proposal_recomputes_totals_roi_and_enforces_tenant_isolation(monkeypatch, tmp_path):
    monkeypatch.setenv(
        "API_DATABASE_URL", f"sqlite:///{(tmp_path / 'proposal_edit.db').as_posix()}"
    )
    monkeypatch.setattr(
        main_module, "run_agent_workflow", AsyncMock(return_value=_workflow_result())
    )
    client = TestClient(api_app)

    headers_a, _ = _register_headers(client, "edit_a@tenant.test", "Edit Org A")
    headers_b, _ = _register_headers(client, "edit_b@tenant.test", "Edit Org B")

    created = client.post(
        "/api/v1/agent/run",
        headers=headers_a,
        json={"query": "Prepare proposal for LEAD-001"},
    )
    assert created.status_code == 200

    # Cross-tenant PATCH rejected with 404
    assert (
        client.patch(
            "/api/v1/proposals/prop_test_001",
            headers=headers_b,
            json={"company_name": "Unauthorized Corp"},
        ).status_code
        == 404
    )

    # Same-tenant PATCH updates client info, narrative, pricing (deterministic total_investment & ROI)
    patch_resp = client.patch(
        "/api/v1/proposals/prop_test_001",
        headers=headers_a,
        json={
            "company_name": "Acme Enterprise Revised",
            "contact_name": "Dana Scully",
            "executive_summary": "Updated summary aligned to Q2 rollout.",
            "pricing": [
                {"product_name": "Core Enterprise License", "quantity": 2, "unit_price": 50000},
                {"product_name": "Onboarding", "quantity": 1, "unit_price": 25000},
            ],
            "roi_inputs": {
                "current_cost": 500000,
                "expected_savings_pct": 0.30,
                "ongoing_cost": 10000,
            },
            "implementation_plan": [
                {
                    "phase": "Phase 1: Setup",
                    "duration": "2 weeks",
                    "description": "Tenant & CRM config",
                },
            ],
        },
    )
    assert patch_resp.status_code == 200, patch_resp.text
    updated = patch_resp.json()["proposal"]
    assert updated["customer"] == "Acme Enterprise Revised"
    assert updated["customer_information"]["contact_name"] == "Dana Scully"
    assert updated["executive_summary"] == "Updated summary aligned to Q2 rollout."
    assert updated["total_investment"] == 125000.0
    assert updated["pricing"][0]["total_price"] == 100000.0
    assert updated["roi"]["annual_savings"] == 150000.0
    assert updated["roi"]["roi_percentage"] > 0
    assert len(updated["implementation_plan"]) == 1
