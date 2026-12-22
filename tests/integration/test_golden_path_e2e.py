"""End-to-end golden path integration test against a live Uvicorn server (no DB or workflow mocks)."""

from __future__ import annotations

import io
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
from pptx import Presentation

REPO_ROOT = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _start_server(db_url: str, port: int, log_path: Path) -> subprocess.Popen[bytes]:
    env = os.environ.copy()
    env.update(
        {
            "API_DATABASE_URL": db_url,
            "GOOGLE_API_KEY": "",
            "GROQ_API_KEY": "",
            "RAG_STORAGE_BACKEND": "memory",
            "MCP_USE_MOCK": "true",
            "LITELLM_LOCAL_MODEL_COST_MAP": "true",
        }
    )
    log_file = log_path.open("ab")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "fastapi_app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    deadline = time.time() + 30
    while time.time() < deadline:
        if proc.poll() is not None:
            log_file.close()
            raise RuntimeError(
                f"Uvicorn exited early ({proc.returncode}): {log_path.read_text(errors='replace')}"
            )
        try:
            resp = httpx.get(f"http://127.0.0.1:{port}/health", timeout=1.0)
            if resp.status_code == 200:
                log_file.close()
                return proc
        except Exception:
            time.sleep(0.25)
    proc.terminate()
    log_file.close()
    raise TimeoutError("Timed out waiting for Uvicorn /health")


def _stop_server(proc: subprocess.Popen[bytes]) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def test_golden_path_real_server_restart_reject_and_tenant_isolation(tmp_path):
    db_path = (tmp_path / "golden_path.db").as_posix()
    db_url = f"sqlite:///{db_path}"
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    log_path = tmp_path / "uvicorn.log"

    proc = _start_server(db_url, port, log_path)
    try:
        with httpx.Client(base_url=base, timeout=30.0) as client:
            reg_demo = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "admin@demo.test",
                    "password": "StrongPassword123!",
                    "full_name": "Demo Admin",
                    "organization_name": "Demo Org",
                },
            )
            assert reg_demo.status_code == 201, reg_demo.text
            demo_user_id = reg_demo.json()["user"]["id"]
            headers_demo = {"Authorization": f"Bearer {reg_demo.json()['access_token']}"}

            reg_other = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "admin@other.test",
                    "password": "StrongPassword123!",
                    "full_name": "Other Admin",
                    "organization_name": "Other Org",
                },
            )
            assert reg_other.status_code == 201
            headers_other = {"Authorization": f"Bearer {reg_other.json()['access_token']}"}

            # 1. Run real agent workflow (auto_approve=false)
            run_resp = client.post(
                "/api/v1/agent/run",
                headers=headers_demo,
                json={"query": "Prepare a proposal for LEAD-001", "auto_approve": False},
            )
            assert run_resp.status_code == 200, run_resp.text
            run_body = run_resp.json()
            run_id = run_body["run_id"]
            assert run_body["status"] == "completed"

            # 2. Verify Pending proposal linked to run_id and LEAD-001
            proposals_resp = client.get("/api/v1/proposals", headers=headers_demo)
            assert proposals_resp.status_code == 200
            proposals = proposals_resp.json()["proposals"]
            assert len(proposals) == 1
            prop = proposals[0]
            prop_id = prop["proposal_id"]
            assert prop["status"] == "Pending"
            assert prop["run_id"] == run_id
            assert prop["lead_id"] == "LEAD-001"

            # Unapproved presentation download must return 404
            assert (
                client.get(
                    f"/api/v1/proposals/{prop_id}/presentation/download", headers=headers_demo
                ).status_code
                == 404
            )

            # 3. Approve proposal -> status Approved, approval history written, PPTX generated
            approve_resp = client.post(
                f"/api/v1/proposals/{prop_id}/approve",
                headers=headers_demo,
                json={"reason": "Approved in golden-path E2E"},
            )
            assert approve_resp.status_code == 200, approve_resp.text
            approved_prop = approve_resp.json()["proposal"]
            assert approved_prop["status"] == "Approved"
            assert approved_prop["approvalHistory"][0]["action"] == "approved"
            assert approved_prop["approvalHistory"][0]["reviewer"] == demo_user_id

            # 4. Download PPTX and validate with python-pptx (12 slides)
            meta_resp = client.get(
                f"/api/v1/proposals/{prop_id}/presentation", headers=headers_demo
            )
            assert meta_resp.status_code == 200
            assert meta_resp.json()["latest"]["slide_count"] == 12

            pptx_resp = client.get(
                f"/api/v1/proposals/{prop_id}/presentation/download", headers=headers_demo
            )
            assert pptx_resp.status_code == 200
            prs = Presentation(io.BytesIO(pptx_resp.content))
            assert len(prs.slides) == 12

            # Verify dashboard summary, runs list, and document chunks
            summary = client.get("/api/v1/dashboard/summary", headers=headers_demo).json()
            assert summary["open_leads"] >= 1
            assert summary["proposals"] == 1
            assert summary["approved_proposals"] == 1
            runs_list = client.get("/api/v1/agent/runs", headers=headers_demo).json()["runs"]
            assert any(r["run_id"] == run_id for r in runs_list)
            tree = client.get("/api/v1/knowledge/tree", headers=headers_demo).json()
            docs = [d for folder in tree.get("folders", []) for d in folder.get("documents", [])]
            assert len(docs) > 0
            chunks = client.get(
                f"/api/v1/knowledge/documents/{docs[0]['id']}/chunks", headers=headers_demo
            ).json()
            assert chunks["total"] > 0

            # 6a. Tenant isolation: second org cannot see first org's data
            assert client.get("/api/v1/proposals", headers=headers_other).json()["total"] == 0
            assert (
                client.get(f"/api/v1/proposals/{prop_id}", headers=headers_other).status_code == 404
            )
            assert (
                client.get(
                    f"/api/v1/proposals/{prop_id}/presentation/download", headers=headers_other
                ).status_code
                == 404
            )
            assert (
                client.get(f"/api/v1/agent/runs/{run_id}", headers=headers_other).status_code == 404
            )

            # 6b. SSE stream + Reject path on a second proposal
            stream_events = []
            with client.stream(
                "POST",
                "/api/v1/agent/run/stream",
                headers=headers_demo,
                json={"query": "Prepare a proposal for LEAD-002", "auto_approve": False},
            ) as stream_resp:
                assert stream_resp.status_code == 200
                current_event = None
                for line in stream_resp.iter_lines():
                    if line.startswith("event: "):
                        current_event = line[7:]
                    elif line.startswith("data: "):
                        stream_events.append((current_event, json.loads(line[6:])))
            assert any(ev == "stage" for ev, _ in stream_events)
            result_payload = next(data for ev, data in stream_events if ev == "result")
            prop2_id = result_payload["result"]["proposal"]["proposal_id"]

            reject_resp = client.post(
                f"/api/v1/proposals/{prop2_id}/reject",
                headers=headers_demo,
                json={"reason": "Budget not confirmed"},
            )
            assert reject_resp.status_code == 200
            rejected_prop = reject_resp.json()["proposal"]
            assert rejected_prop["status"] == "Rejected"
            assert rejected_prop["approvalHistory"][0]["action"] == "rejected"
            assert rejected_prop["approvalHistory"][0]["reason"] == "Budget not confirmed"
    finally:
        _stop_server(proc)

    # 5. Restart server and verify persistence across restarts
    proc2 = _start_server(db_url, port, log_path)
    try:
        with httpx.Client(base_url=base, timeout=30.0) as client:
            login_resp = client.post(
                "/api/v1/auth/login",
                json={"email": "admin@demo.test", "password": "StrongPassword123!"},
            )
            assert login_resp.status_code == 200
            headers_demo2 = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

            persisted_prop = client.get(f"/api/v1/proposals/{prop_id}", headers=headers_demo2)
            assert persisted_prop.status_code == 200
            assert persisted_prop.json()["status"] == "Approved"
            assert len(persisted_prop.json()["approvalHistory"]) == 1

            persisted_rejected = client.get(f"/api/v1/proposals/{prop2_id}", headers=headers_demo2)
            assert persisted_rejected.status_code == 200
            assert persisted_rejected.json()["status"] == "Rejected"

            persisted_run = client.get(f"/api/v1/agent/runs/{run_id}", headers=headers_demo2)
            assert persisted_run.status_code == 200

            persisted_pptx = client.get(
                f"/api/v1/proposals/{prop_id}/presentation/download", headers=headers_demo2
            )
            assert persisted_pptx.status_code == 200
            assert len(Presentation(io.BytesIO(persisted_pptx.content)).slides) == 12
    finally:
        _stop_server(proc2)
