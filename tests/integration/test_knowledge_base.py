"""Phase 2 Knowledge Base tests: folders, multi-file upload, zip import, company-scoped RAG, 413/415, tenant isolation."""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from app.auth.rate_limit import login_rate_limiter
from fastapi_app import app as api_app


def _register_admin(client: TestClient, email: str, org_name: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Knowledge Admin",
            "organization_name": org_name,
        },
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_knowledge_upload_folders_company_rag_and_tenant_isolation(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'kb.db').as_posix()}")
    monkeypatch.setenv("UPLOAD_DIR", (tmp_path / "uploads").as_posix())
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("RAG_STORAGE_BACKEND", "memory")
    monkeypatch.setenv("MCP_USE_MOCK", "true")
    from app.config.settings import get_settings

    get_settings.cache_clear()
    login_rate_limiter.reset()

    client_a = TestClient(api_app)
    client_b = TestClient(api_app)
    headers_a = _register_admin(client_a, "kb-a@org.test", "KB Org A")
    headers_b = _register_admin(client_b, "kb-b@org.test", "KB Org B")

    # 1. Seeded General folder appears in tree
    tree = client_a.get("/api/v1/knowledge/tree", headers=headers_a)
    assert tree.status_code == 200
    assert any(f["name"] == "General" and f["document_count"] >= 1 for f in tree.json()["folders"])

    # 2. Upload Tata/case_study.md and Tata/implementation_guide.md
    upload_resp = client_a.post(
        "/api/v1/knowledge/documents/upload",
        headers=headers_a,
        data={"folder_name": "Tata"},
        files=[
            (
                "files",
                (
                    "case_study.md",
                    b"# Tata Case Study\n\nTata reduced reporting time by 80%.",
                    "text/markdown",
                ),
            ),
            (
                "files",
                (
                    "implementation_guide.md",
                    b"# Tata Rollout\n\nPhase 1 connects Tata SAP & CRM.",
                    "text/markdown",
                ),
            ),
        ],
    )
    assert upload_resp.status_code == 201, upload_resp.text
    docs = upload_resp.json()["documents"]
    assert len(docs) == 2
    doc_id = docs[0]["id"]

    # Check status is indexed, chunks and content are readable
    detail = client_a.get(f"/api/v1/knowledge/documents/{doc_id}", headers=headers_a).json()
    assert detail["status"] == "indexed"
    assert detail["chunk_count"] >= 1

    chunks = client_a.get(f"/api/v1/knowledge/documents/{doc_id}/chunks", headers=headers_a).json()
    assert chunks["total"] >= 1
    assert "Tata" in chunks["chunks"][0]["content"]

    content = client_a.get(
        f"/api/v1/knowledge/documents/{doc_id}/content", headers=headers_a
    ).json()
    assert "Tata reduced reporting" in content["content"]

    # 3. Ask Workspace "Prepare a proposal for Tata" -> evidence cites Tata files
    run_resp = client_a.post(
        "/api/v1/agent/run",
        headers=headers_a,
        json={"query": "Prepare a proposal for Tata", "auto_approve": False},
    )
    assert run_resp.status_code == 200, run_resp.text
    evidence = run_resp.json()["result"]["retrieved_evidence"]
    assert len(evidence) > 0
    assert any("Tata/" in ev["source"] for ev in evidence)

    # 4. Org B cannot see Org A's Tata folder or documents
    tree_b = client_b.get("/api/v1/knowledge/tree", headers=headers_b).json()
    assert not any(f["name"] == "Tata" for f in tree_b["folders"])
    assert (
        client_b.get(f"/api/v1/knowledge/documents/{doc_id}", headers=headers_b).status_code == 404
    )
    assert (
        client_b.get(f"/api/v1/knowledge/documents/{doc_id}/chunks", headers=headers_b).status_code
        == 404
    )

    # 5. Zip import creates Windows/ folder
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Windows/pricing_guide.md", "# Windows Pricing\n\nEnterprise seat pricing.")
    zip_resp = client_a.post(
        "/api/v1/knowledge/import-zip",
        headers=headers_a,
        files={"file": ("folders.zip", buf.getvalue(), "application/zip")},
    )
    assert zip_resp.status_code == 201
    tree_after_zip = client_a.get("/api/v1/knowledge/tree", headers=headers_a).json()
    assert any(
        f["name"] == "Windows" and f["document_count"] == 1 for f in tree_after_zip["folders"]
    )

    # 6. Auto-extracted leads appear in /api/v1/leads for uploaded company folders (and not for General seeded docs)
    leads_a = client_a.get("/api/v1/leads", headers=headers_a).json()["leads"]
    assert any(l["company_name"] == "Tata" for l in leads_a)
    assert any(l["company_name"] == "Windows" for l in leads_a)
    assert not any(l["company_name"] == "General" for l in leads_a)

    get_settings.cache_clear()


def test_knowledge_zip_and_single_file_auto_create_and_enrich_lead(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'kb_lead.db').as_posix()}")
    monkeypatch.setenv("UPLOAD_DIR", (tmp_path / "uploads_lead").as_posix())
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("RAG_STORAGE_BACKEND", "memory")
    monkeypatch.setenv("MCP_USE_MOCK", "true")
    from app.config.settings import get_settings

    get_settings.cache_clear()
    login_rate_limiter.reset()

    client = TestClient(api_app)
    headers = _register_admin(client, "kb-lead@org.test", "KB Lead Org")

    # Seed General folder -> should NOT create any extra leads beyond seeded CRM leads
    assert client.get("/api/v1/knowledge/tree", headers=headers).status_code == 200
    initial_leads = client.get("/api/v1/leads", headers=headers).json()["leads"]
    assert not any(
        (l.get("metadata") or {}).get("source") == "Knowledge Base" for l in initial_leads
    )

    # Import full ApexHealth zip -> creates ONE enriched Lead with merged fields
    with open("data/test/apexhealth_bundle.zip", "rb") as f:
        zip_resp = client.post(
            "/api/v1/knowledge/import-zip",
            headers=headers,
            files={"file": ("apexhealth_bundle.zip", f, "application/zip")},
        )
    assert zip_resp.status_code == 201, zip_resp.text
    assert zip_resp.json()["total"] == 7

    leads = client.get("/api/v1/leads", headers=headers).json()["leads"]
    kb_leads = [l for l in leads if (l.get("metadata") or {}).get("source") == "Knowledge Base"]
    assert len(kb_leads) == 1
    apex = kb_leads[0]
    assert apex["company_name"] == "ApexHealth Diagnostics Inc."
    assert apex["industry"] == "Healthcare SaaS & Clinical Diagnostics"
    assert apex["contact_name"] == "Dr. Elena Vasquez"
    assert apex["contact_email"] == "evasquez@apexhealth-demo.test"
    assert apex["contact_title"] == "Chief Revenue Officer"
    assert apex["company_size"] == "500-1000 employees"
    assert apex["annual_revenue"] == 240000000.0
    assert "$95,000" in (apex["budget_range"] or "")
    assert len(apex["pain_points"]) >= 3
    assert apex["metadata"]["source"] == "Knowledge Base"

    # Upload a standalone JSON file into General (no folder) -> still creates a Lead from explicit company_name
    single_payload = (
        b'{"company_name": "Helios BioLabs", "industry": "Biotech", '
        b'"contact_name": "Samir Rao", "contact_email": "samir@helios.test", '
        b'"budget_range": "$60,000 - $90,000", "timeline": "Q2"}'
    )
    up_resp = client.post(
        "/api/v1/knowledge/documents/upload",
        headers=headers,
        files=[("files", ("helios_context.json", single_payload, "application/json"))],
    )
    assert up_resp.status_code == 201, up_resp.text

    leads_after = client.get("/api/v1/leads", headers=headers).json()["leads"]
    assert len(leads_after) == len(initial_leads) + 2
    helios = next(l for l in leads_after if l["company_name"] == "Helios BioLabs")
    assert helios["contact_email"] == "samir@helios.test"
    assert helios["industry"] == "Biotech"

    get_settings.cache_clear()


def test_knowledge_upload_validation_413_and_415(monkeypatch, tmp_path):
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{(tmp_path / 'kb_err.db').as_posix()}")
    monkeypatch.setenv("UPLOAD_DIR", (tmp_path / "uploads_err").as_posix())
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")
    from app.config.settings import get_settings

    get_settings.cache_clear()
    login_rate_limiter.reset()

    client = TestClient(api_app)
    headers = _register_admin(client, "kb-err@org.test", "KB Error Org")

    # Disallowed extension -> 415
    bad_ext = client.post(
        "/api/v1/knowledge/documents/upload",
        headers=headers,
        files=[("files", ("malware.exe", b"MZ...", "application/octet-stream"))],
    )
    assert bad_ext.status_code == 415

    # Spoofed PDF magic bytes -> 415
    bad_magic = client.post(
        "/api/v1/knowledge/documents/upload",
        headers=headers,
        files=[("files", ("fake.pdf", b"NOT_A_PDF", "application/pdf"))],
    )
    assert bad_magic.status_code == 415

    # Oversized (> 1 MB) -> 413
    too_big = client.post(
        "/api/v1/knowledge/documents/upload",
        headers=headers,
        files=[("files", ("big.txt", b"a" * (1024 * 1024 + 10), "text/plain"))],
    )
    assert too_big.status_code == 413
    get_settings.cache_clear()
