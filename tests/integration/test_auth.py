"""Phase 1 authentication, refresh-token rotation, role-based access, and tenant isolation tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.auth.rate_limit import login_rate_limiter
from fastapi_app import app as api_app


def _register(client: TestClient, *, email: str, org_name: str, full_name: str = "Admin User"):
    return client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": full_name,
            "organization_name": org_name,
        },
    )


def test_unauthenticated_requests_return_401(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'auth401.db').as_posix()}")
    client = TestClient(api_app)
    assert client.get("/api/v1/leads").status_code == 401
    assert client.get("/api/v1/proposals").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401


def test_register_login_refresh_rotation_and_logout(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'auth_flow.db').as_posix()}")
    login_rate_limiter.reset()
    client = TestClient(api_app)

    reg = _register(client, email="alice@orga.com", org_name="Org Alpha", full_name="Alice Alpha")
    assert reg.status_code == 201, reg.text
    token1 = reg.json()["access_token"]
    assert reg.json()["user"]["role"] == "admin"

    # Bearer token works on protected routes and ignores forged X-Organization-Id headers
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token1}", "X-Organization-Id": "forged-org"},
    )
    assert me.status_code == 200
    assert me.json()["organization_name"] == "Org Alpha"

    leads = client.get("/api/v1/leads", headers={"Authorization": f"Bearer {token1}"})
    assert leads.status_code == 200
    assert leads.json()["total"] >= 2

    # Refresh rotation: cookie rotates; old refresh token cannot be reused
    old_cookie = client.cookies.get("refresh_token")
    assert old_cookie
    ref = client.post("/api/v1/auth/refresh")
    assert ref.status_code == 200, ref.text
    new_token = ref.json()["access_token"]
    new_cookie = client.cookies.get("refresh_token")
    assert new_cookie and new_cookie != old_cookie

    # Attempting to replay the rotated (revoked) refresh cookie fails
    replay = client.post("/api/v1/auth/refresh", cookies={"refresh_token": old_cookie})
    assert replay.status_code == 401

    # Update profile and change password
    patch = client.patch(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {new_token}"},
        json={"full_name": "Alice Updated"},
    )
    assert patch.status_code == 200
    assert patch.json()["full_name"] == "Alice Updated"

    # Logout revokes current refresh token
    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200
    after_logout = client.post("/api/v1/auth/refresh", cookies={"refresh_token": new_cookie})
    assert after_logout.status_code == 401


def test_cross_tenant_isolation_and_role_enforcement(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'auth_tenant.db').as_posix()}")
    login_rate_limiter.reset()
    client_a = TestClient(api_app)
    client_b = TestClient(api_app)

    reg_a = _register(client_a, email="admin@orga.com", org_name="Tenant A")
    assert reg_a.status_code == 201
    token_a = reg_a.json()["access_token"]

    # Registering under existing org name is invite-only (403)
    dup_org = _register(client_b, email="intruder@orga.com", org_name="Tenant A")
    assert dup_org.status_code == 403

    # Register second org
    reg_b = _register(client_b, email="admin@orgb.com", org_name="Tenant B")
    assert reg_b.status_code == 201
    token_b = reg_b.json()["access_token"]

    # Org B cannot see Org A's LEAD-001
    assert (
        client_b.get(
            "/api/v1/leads/LEAD-001", headers={"Authorization": f"Bearer {token_b}"}
        ).status_code
        == 404
    )
    assert (
        client_b.get("/api/v1/leads", headers={"Authorization": f"Bearer {token_b}"}).json()[
            "total"
        ]
        == 0
    )

    # Admin of Org A invites a rep; rep cannot approve proposals (403)
    invited = client_a.post(
        "/api/v1/auth/users",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "email": "rep@orga.com",
            "password": "StrongPassword123!",
            "full_name": "Rep User",
            "role": "rep",
        },
    )
    assert invited.status_code == 201

    rep_login = client_a.post(
        "/api/v1/auth/login",
        json={"email": "rep@orga.com", "password": "StrongPassword123!"},
    )
    assert rep_login.status_code == 200
    assert rep_login.json()["user"]["must_change_password"] is True
    temp_rep_token = rep_login.json()["access_token"]
    # Forced first-login password change blocks workspace routes until password updated
    assert (
        client_a.get(
            "/api/v1/leads",
            headers={"Authorization": f"Bearer {temp_rep_token}"},
        ).status_code
        == 403
    )
    assert (
        client_a.post(
            "/api/v1/auth/change-password",
            headers={"Authorization": f"Bearer {temp_rep_token}"},
            json={
                "current_password": "StrongPassword123!",
                "new_password": "RepPermanentPassword123!",
            },
        ).status_code
        == 200
    )
    rep_login2 = client_a.post(
        "/api/v1/auth/login",
        json={"email": "rep@orga.com", "password": "RepPermanentPassword123!"},
    )
    assert rep_login2.status_code == 200
    assert rep_login2.json()["user"]["must_change_password"] is False
    rep_token = rep_login2.json()["access_token"]
    assert (
        client_a.post(
            "/api/v1/proposals/prop_missing/approve",
            headers={"Authorization": f"Bearer {rep_token}"},
            json={"reason": "Trying to bypass role"},
        ).status_code
        == 403
    )

    # Org B cannot update Org A's LEAD-001; Org A can edit lead & metadata fields
    assert (
        client_b.patch(
            "/api/v1/leads/LEAD-001",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"company_name": "Hijacked Corp"},
        ).status_code
        == 404
    )
    patch_resp = client_a.patch(
        "/api/v1/leads/LEAD-001",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "company_name": "Acme Updated Logistics",
            "industry": "Enterprise Logistics",
            "annual_revenue": "$25M",
            "budget_range": "$150,000 - $220,000",
            "status": "qualified",
            "score": 88,
            "assigned_rep": "Sarah Chen",
            "source": "Knowledge Base",
            "pain_points": ["Manual RFP drafting delays", "Disconnected pricing approvals"],
        },
    )
    assert patch_resp.status_code == 200
    updated_lead = patch_resp.json()["lead"]
    assert updated_lead["company_name"] == "Acme Updated Logistics"
    assert updated_lead["industry"] == "Enterprise Logistics"
    assert updated_lead["annual_revenue"] == 25_000_000.0
    assert updated_lead["score"] == 88
    assert updated_lead["metadata"]["assigned_rep"] == "Sarah Chen"
    assert updated_lead["metadata"]["source"] == "Knowledge Base"
    assert len(updated_lead["pain_points"]) == 2

    fetched_after = client_a.get(
        "/api/v1/leads/LEAD-001", headers={"Authorization": f"Bearer {token_a}"}
    )
    assert fetched_after.status_code == 200
    assert fetched_after.json()["lead"]["company_name"] == "Acme Updated Logistics"

    # Rep cannot delete leads (403); admin can delete org's lead, not cross-tenant
    assert (
        client_a.delete(
            "/api/v1/leads/LEAD-001",
            headers={"Authorization": f"Bearer {rep_token}"},
        ).status_code
        == 403
    )
    assert (
        client_b.delete(
            "/api/v1/leads/LEAD-001",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )
    del_resp = client_a.delete(
        "/api/v1/leads/LEAD-001",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"
    assert (
        client_a.get(
            "/api/v1/leads/LEAD-001", headers={"Authorization": f"Bearer {token_a}"}
        ).status_code
        == 404
    )


def test_login_rate_limiting_and_lockout(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'auth_limit.db').as_posix()}")
    login_rate_limiter.reset()
    client = TestClient(api_app)
    _register(client, email="lock@orga.com", org_name="Lock Org")

    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"email": "lock@orga.com", "password": "wrong"})
        assert r.status_code == 401
    # 6th attempt hits rate limiter (429)
    r6 = client.post("/api/v1/auth/login", json={"email": "lock@orga.com", "password": "wrong"})
    assert r6.status_code == 429

    # Reset rate limiter to verify DB lockout (423)
    login_rate_limiter.reset()
    r7 = client.post(
        "/api/v1/auth/login",
        json={"email": "lock@orga.com", "password": "StrongPassword123!"},
    )
    assert r7.status_code == 423
