"""Integration tests for Phase 2: team management, RBAC matrix, isolation, and security fixes."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import fastapi_app
from app.auth.rate_limit import login_rate_limiter
from app.config.settings import get_settings
from app.database import api_store
from app.rag.embeddings import MockEmbeddingService
from app.rag.ingestion.loader import LoadedDocument
from app.rag.ingestion.pipeline import IngestionPipeline
from app.rag.retrieval.hybrid_search import HybridSearchService
from app.rag.retrieval.vector_store import InMemoryDocumentStore
from app.tools.rag.tool import RAGTool


def _reset_db(tmp_path, monkeypatch, db_name: str = "team_phase2.db") -> None:
    db_file = tmp_path / db_name
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("UPLOAD_DIR", (tmp_path / "uploads").as_posix())
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("SECRET_KEY", "test_phase2_super_secret_key_for_ci")
    monkeypatch.setenv("REMINDER_SCHEDULER_ENABLED", "false")
    get_settings.cache_clear()
    api_store._engine = None
    api_store._session_factory = None
    api_store._db_url = None
    api_store.get_session_factory()
    login_rate_limiter.reset()


def _register_admin(client: TestClient, email: str, org_name: str, full_name: str = "Org Admin"):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "AdminPassword123!",
            "full_name": full_name,
            "organization_name": org_name,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["access_token"], data["user"], dict(client.cookies)


def _create_member_and_activate(
    client: TestClient,
    admin_headers: dict[str, str],
    *,
    email: str,
    full_name: str,
    role: str,
    final_password: str,
) -> tuple[str, dict, dict]:
    created = client.post(
        "/api/v1/auth/users",
        headers=admin_headers,
        json={"email": email, "full_name": full_name, "role": role},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    temp_pw = body["temporary_password"]
    assert len(temp_pw) >= 8
    assert body["must_change_password"] is True

    # Use an isolated TestClient instance (without nested lifespan) for separate user cookies
    user_client = TestClient(fastapi_app.app)
    login1 = user_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": temp_pw},
    )
    assert login1.status_code == 200, login1.text
    tok1 = login1.json()["access_token"]
    assert login1.json()["user"]["must_change_password"] is True

    # Forced password change enforced across workspace endpoints
    assert (
        user_client.get("/api/v1/leads", headers={"Authorization": f"Bearer {tok1}"}).status_code
        == 403
    )
    assert (
        user_client.get(
            "/api/v1/knowledge/tree", headers={"Authorization": f"Bearer {tok1}"}
        ).status_code
        == 403
    )

    # /auth/me still works while pending password change
    me_resp = user_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok1}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["must_change_password"] is True

    # Old refresh cookie exists before change-password
    chg = user_client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {tok1}"},
        json={"current_password": temp_pw, "new_password": final_password},
    )
    assert chg.status_code == 200, chg.text
    assert chg.json()["must_change_password"] is False

    # Verify refresh tokens were revoked on password change
    assert user_client.post("/api/v1/auth/refresh").status_code == 401

    login2 = user_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": final_password},
    )
    assert login2.status_code == 200, login2.text
    return login2.json()["access_token"], login2.json()["user"], dict(user_client.cookies)


def test_team_lifecycle_last_admin_revocation_and_audit(tmp_path, monkeypatch):
    _reset_db(tmp_path, monkeypatch, "team_lifecycle.db")
    with TestClient(fastapi_app.app) as admin_client:
        admin_tok, admin_user, _ = _register_admin(
            admin_client, "founder@alpha.test", "Alpha Corp", "Alice Founder"
        )
        h_admin = {"Authorization": f"Bearer {admin_tok}"}

        # Last active admin cannot be demoted or deactivated
        demote_last = admin_client.patch(
            f"/api/v1/auth/users/{admin_user['id']}",
            headers=h_admin,
            json={"role": "manager"},
        )
        assert demote_last.status_code == 409

        deact_last = admin_client.post(
            f"/api/v1/auth/users/{admin_user['id']}/deactivate",
            headers=h_admin,
        )
        assert deact_last.status_code == 409

        # Create manager & rep with auto-generated temp password
        mgr_tok, mgr_user, _ = _create_member_and_activate(
            admin_client,
            h_admin,
            email="mgr@alpha.test",
            full_name="Maya Manager",
            role="manager",
            final_password="ManagerPassword123!",
        )
        rep_tok, rep_user, _ = _create_member_and_activate(
            admin_client,
            h_admin,
            email="rep@alpha.test",
            full_name="Ravi Rep",
            role="rep",
            final_password="RepPassword123!",
        )
        h_mgr = {"Authorization": f"Bearer {mgr_tok}"}
        h_rep = {"Authorization": f"Bearer {rep_tok}"}

        # Non-admins cannot list, create, update, deactivate, or reset team members
        for forbidden_headers in (h_mgr, h_rep):
            assert (
                admin_client.get("/api/v1/auth/users", headers=forbidden_headers).status_code == 403
            )
            assert (
                admin_client.post(
                    "/api/v1/auth/users",
                    headers=forbidden_headers,
                    json={"email": "x@alpha.test", "full_name": "X", "role": "rep"},
                ).status_code
                == 403
            )
            assert (
                admin_client.patch(
                    f"/api/v1/auth/users/{rep_user['id']}",
                    headers=forbidden_headers,
                    json={"role": "admin"},
                ).status_code
                == 403
            )

        # Admin lists and searches members
        listed = admin_client.get("/api/v1/auth/users?search=Ravi", headers=h_admin)
        assert listed.status_code == 200
        assert listed.json()["total"] == 1
        assert listed.json()["members"][0]["email"] == "rep@alpha.test"

        # Promote manager -> second admin; now original admin CAN be demoted cleanly
        promote = admin_client.patch(
            f"/api/v1/auth/users/{mgr_user['id']}",
            headers=h_admin,
            json={"role": "admin"},
        )
        assert promote.status_code == 200
        assert promote.json()["role"] == "admin"

        demote_ok = admin_client.patch(
            f"/api/v1/auth/users/{admin_user['id']}",
            headers={"Authorization": f"Bearer {mgr_tok}"},
            json={"role": "manager"},
        )
        assert demote_ok.status_code == 200
        assert demote_ok.json()["role"] == "manager"

        # Promote original founder back to admin for remaining tests
        re_promote = admin_client.patch(
            f"/api/v1/auth/users/{admin_user['id']}",
            headers={"Authorization": f"Bearer {mgr_tok}"},
            json={"role": "admin"},
        )
        assert re_promote.status_code == 200

        # Admin resets rep password -> revokes rep refresh tokens & forces password change
        rep_client = TestClient(fastapi_app.app)
        rlogin = rep_client.post(
            "/api/v1/auth/login",
            json={"email": "rep@alpha.test", "password": "RepPassword123!"},
        )
        assert rlogin.status_code == 200

        reset_resp = admin_client.post(
            f"/api/v1/auth/users/{rep_user['id']}/reset-password",
            headers=h_admin,
        )
        assert reset_resp.status_code == 200
        new_temp = reset_resp.json()["temporary_password"]
        assert reset_resp.json()["user"]["must_change_password"] is True

        # Refresh token from prior rep session must be revoked (401)
        assert rep_client.post("/api/v1/auth/refresh").status_code == 401

        # Rep logs in with new temp password -> blocked until changed
        rep_client2 = TestClient(fastapi_app.app)
        rlogin2 = rep_client2.post(
            "/api/v1/auth/login",
            json={"email": "rep@alpha.test", "password": new_temp},
        )
        assert rlogin2.status_code == 200
        rtok_temp = rlogin2.json()["access_token"]
        assert (
            rep_client2.get(
                "/api/v1/leads", headers={"Authorization": f"Bearer {rtok_temp}"}
            ).status_code
            == 403
        )
        assert (
            rep_client2.post(
                "/api/v1/auth/change-password",
                headers={"Authorization": f"Bearer {rtok_temp}"},
                json={"current_password": new_temp, "new_password": "RepPasswordFinal123!"},
            ).status_code
            == 200
        )
        rlogin3 = rep_client2.post(
            "/api/v1/auth/login",
            json={"email": "rep@alpha.test", "password": "RepPasswordFinal123!"},
        )
        assert rlogin3.status_code == 200
        active_rep_tok = rlogin3.json()["access_token"]

        # Admin deactivates rep -> existing access token & refresh cookie fail immediately
        deact = admin_client.post(
            f"/api/v1/auth/users/{rep_user['id']}/deactivate",
            headers=h_admin,
        )
        assert deact.status_code == 200
        assert deact.json()["is_active"] is False
        assert (
            rep_client2.get(
                "/api/v1/leads", headers={"Authorization": f"Bearer {active_rep_tok}"}
            ).status_code
            == 401
        )
        assert rep_client2.post("/api/v1/auth/refresh").status_code == 401
        login_rate_limiter.reset()
        assert (
            rep_client2.post(
                "/api/v1/auth/login",
                json={"email": "rep@alpha.test", "password": "RepPasswordFinal123!"},
            ).status_code
            == 401
        )

        # Reactivate restores login
        react = admin_client.post(
            f"/api/v1/auth/users/{rep_user['id']}/reactivate",
            headers=h_admin,
        )
        assert react.status_code == 200
        assert react.json()["is_active"] is True
        assert (
            admin_client.post(
                "/api/v1/auth/login",
                json={"email": "rep@alpha.test", "password": "RepPasswordFinal123!"},
            ).status_code
            == 200
        )

        # Audit trail captures every mutation
        audit_resp = admin_client.get("/api/v1/auth/users/audit", headers=h_admin)
        assert audit_resp.status_code == 200
        actions = {row["action"] for row in audit_resp.json()["logs"]}
        assert {
            "member_created",
            "member_role_changed",
            "member_password_reset",
            "member_deactivated",
            "member_reactivated",
        }.issubset(actions)


def test_role_permissions_matrix_and_cross_tenant_isolation(tmp_path, monkeypatch):
    _reset_db(tmp_path, monkeypatch, "rbac_matrix.db")
    with TestClient(fastapi_app.app) as client:
        tok_admin_a, _, _ = _register_admin(client, "admin@orga.test", "Org A Corp")
        tok_admin_b, _, _ = _register_admin(client, "admin@orgb.test", "Org B Corp")
        h_admin_a = {"Authorization": f"Bearer {tok_admin_a}"}
        h_admin_b = {"Authorization": f"Bearer {tok_admin_b}"}

        tok_mgr_a, mgr_a, _ = _create_member_and_activate(
            client,
            h_admin_a,
            email="mgr@orga.test",
            full_name="Mgr A",
            role="manager",
            final_password="MgrPassword123!",
        )
        tok_rep_a, rep_a, _ = _create_member_and_activate(
            client,
            h_admin_a,
            email="rep@orga.test",
            full_name="Rep A",
            role="rep",
            final_password="RepPassword123!",
        )
        h_mgr_a = {"Authorization": f"Bearer {tok_mgr_a}"}
        h_rep_a = {"Authorization": f"Bearer {tok_rep_a}"}

        # 1. All roles can view & create leads and upload files
        lead_rep = client.post(
            "/api/v1/leads",
            headers=h_rep_a,
            json={"lead_id": "LEAD-REP-01", "company_name": "Rep Prospect Co"},
        )
        assert lead_rep.status_code == 201
        assert client.get("/api/v1/leads", headers=h_rep_a).status_code == 200
        assert client.get("/api/v1/leads", headers=h_mgr_a).status_code == 200

        up = client.post(
            "/api/v1/knowledge/documents/upload",
            headers=h_rep_a,
            files=[
                (
                    "files",
                    ("rep_note.md", b"# Rep Prospect Notes\nEnterprise fit.", "text/markdown"),
                )
            ],
            data={"folder_name": "RepFolder"},
        )
        assert up.status_code == 201
        doc_id = up.json()["documents"][0]["id"]
        folder_id = up.json()["documents"][0]["folder_id"]

        # Rep can create a proposal via agent run
        run_rep = client.post(
            "/api/v1/agent/run",
            headers=h_rep_a,
            json={"query": "Prepare a proposal for LEAD-001", "auto_approve": False},
        )
        assert run_rep.status_code == 200
        prop_id = run_rep.json()["result"]["proposal"]["proposal_id"]
        run_id = run_rep.json()["run_id"]

        # 2. Rep CANNOT approve/reject/request-changes proposals or delete leads/docs/folders
        assert (
            client.post(
                f"/api/v1/proposals/{prop_id}/approve",
                headers=h_rep_a,
                json={"reason": "Rep cannot approve"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/proposals/{prop_id}/reject",
                headers=h_rep_a,
                json={"reason": "Rep cannot reject"},
            ).status_code
            == 403
        )
        assert client.delete("/api/v1/leads/LEAD-REP-01", headers=h_rep_a).status_code == 403
        assert (
            client.delete(f"/api/v1/knowledge/documents/{doc_id}", headers=h_rep_a).status_code
            == 403
        )
        assert (
            client.delete(
                f"/api/v1/knowledge/folders/{folder_id}?confirm=true", headers=h_rep_a
            ).status_code
            == 403
        )

        # 3. Manager CAN approve proposals and delete leads/docs
        mgr_approve = client.post(
            f"/api/v1/proposals/{prop_id}/approve",
            headers=h_mgr_a,
            json={"reason": "Manager approved"},
        )
        assert mgr_approve.status_code == 200
        assert client.delete("/api/v1/leads/LEAD-REP-01", headers=h_mgr_a).status_code == 200

        # 4. Org B gets nothing from Org A across every endpoint (leads, knowledge, search, dashboard, runs, proposals, downloads, reminders, team)
        assert client.get("/api/v1/leads", headers=h_admin_b).json()["total"] == 0
        assert client.get(f"/api/v1/proposals/{prop_id}", headers=h_admin_b).status_code == 404
        assert (
            client.get(
                f"/api/v1/proposals/{prop_id}/presentation/download", headers=h_admin_b
            ).status_code
            == 404
        )
        assert client.get(f"/api/v1/agent/runs/{run_id}", headers=h_admin_b).status_code == 404
        assert client.get("/api/v1/agent/runs", headers=h_admin_b).json()["total"] == 0
        assert (
            client.get(f"/api/v1/knowledge/documents/{doc_id}", headers=h_admin_b).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/knowledge/documents/{doc_id}/download", headers=h_admin_b
            ).status_code
            == 404
        )
        search_b = client.get("/api/v1/search?q=Rep", headers=h_admin_b).json()
        assert search_b["leads"] == []
        assert search_b["documents"] == []
        dash_b = client.get("/api/v1/dashboard/summary", headers=h_admin_b).json()
        assert dash_b["proposals"] == 0
        assert dash_b["recent_runs"] == []

        # Org B admin cannot modify Org A members
        assert (
            client.post(
                f"/api/v1/auth/users/{rep_a['id']}/deactivate", headers=h_admin_b
            ).status_code
            == 404
        )
        assert (
            client.post(
                f"/api/v1/auth/users/{mgr_a['id']}/reset-password", headers=h_admin_b
            ).status_code
            == 404
        )

        # Rep deletes document fails, Manager deletes document succeeds
        assert (
            client.delete(f"/api/v1/knowledge/documents/{doc_id}", headers=h_mgr_a).status_code
            == 200
        )

        # Reminder created by Rep A is invisible to Org B admin
        due_dt = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
        rem_a = client.post(
            "/api/v1/reminders",
            headers=h_rep_a,
            json={"title": "Org A reminder", "due_at": due_dt},
        )
        assert rem_a.status_code == 201
        rid_a = rem_a.json()["id"]
        assert client.get(f"/api/v1/reminders/{rid_a}", headers=h_admin_b).status_code == 404


def test_security_access_token_query_rejected_and_production_secret_key_enforced(
    tmp_path, monkeypatch
):
    _reset_db(tmp_path, monkeypatch, "security_phase2.db")
    with TestClient(fastapi_app.app) as client:
        tok, _, _ = _register_admin(client, "sec@org.test", "Sec Org")
        # Access token in query param must be rejected (401)
        resp = client.get(f"/api/v1/leads?access_token={tok}")
        assert resp.status_code == 401

    # Production startup must fail when SECRET_KEY is default placeholder
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "change_this_secret_key_in_production")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        with TestClient(fastapi_app.app):
            pass
    get_settings.cache_clear()


def test_rag_hybrid_search_concurrent_tenant_isolation():
    store = InMemoryDocumentStore()
    emb = MockEmbeddingService()
    pipeline_a = IngestionPipeline(store=store, embedding_service=emb, organization_id="org_a")
    pipeline_b = IngestionPipeline(store=store, embedding_service=emb, organization_id="org_b")

    async def _run():
        await pipeline_a.ingest_document(
            LoadedDocument(
                document_id="doc_a",
                title="Org A Confidential Pricing",
                source="org_a.md",
                doc_type="markdown",
                content="AlphaSecretToken pricing tier $999 for Organization Alpha only.",
            )
        )
        await pipeline_b.ingest_document(
            LoadedDocument(
                document_id="doc_b",
                title="Org B Confidential Pricing",
                source="org_b.md",
                doc_type="markdown",
                content="BetaSecretToken pricing tier $777 for Organization Beta only.",
            )
        )
        rag_tool = RAGTool(hybrid_search=HybridSearchService(store=store, embedding_service=emb))
        res_a, res_b = await asyncio.gather(
            rag_tool.search(
                "Confidential Pricing AlphaSecretToken BetaSecretToken", organization_id="org_a"
            ),
            rag_tool.search(
                "Confidential Pricing AlphaSecretToken BetaSecretToken", organization_id="org_b"
            ),
        )
        text_a = " ".join(e.content for e in res_a.data["evidence"])
        text_b = " ".join(e.content for e in res_b.data["evidence"])
        assert "AlphaSecretToken" in text_a
        assert "BetaSecretToken" not in text_a
        assert "BetaSecretToken" in text_b
        assert "AlphaSecretToken" not in text_b

    asyncio.run(_run())
