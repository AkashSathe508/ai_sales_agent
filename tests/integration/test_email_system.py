"""Comprehensive tests for outbound proposal email validation, SMTP dispatch, and security."""

from __future__ import annotations

import asyncio
import email
import os
import smtplib
from email import policy
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config.settings import EmailSettings, get_settings
from app.database.api_store import get_session_factory, store
from app.exceptions import (
    EmailConfigurationError,
    EmailDeliveryError,
    EmailValidationError,
)
from app.schemas import Proposal, ROIInputs
from app.services.email_service import (
    EmailService,
    render_proposal_email,
    validate_attachment_path,
    validate_email_address,
)
from app.tools.roi.calculator import ROICalculator
from fastapi_app import app


def _reset_env_and_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = (tmp_path / "email_test.db").as_posix()
    monkeypatch.setenv("API_DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("RAG_STORAGE_BACKEND", "memory")
    monkeypatch.setenv("MCP_USE_MOCK", "true")
    monkeypatch.setenv("EMAIL_BACKEND", "mock")
    get_settings.cache_clear()
    get_session_factory()


def _register(client: TestClient, email_addr: str, org_name: str) -> tuple[dict[str, str], str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email_addr,
            "password": "StrongPassword123!",
            "full_name": "Sales Admin",
            "organization_name": org_name,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]["organization_id"]


def _seed_proposal(
    *,
    proposal_id: str,
    organization_id: str,
    status: str = "Pending",
    contact_email: str | None = "buyer@acme.test",
) -> dict:
    roi_result = ROICalculator.calculate(
        ROIInputs(
            current_cost=400000.0,
            implementation_cost=15000.0,
            expected_savings_pct=0.30,
            time_period_years=3,
            ongoing_cost=30000.0,
        )
    )
    proposal_model = Proposal.model_validate(
        {
            "proposal_id": proposal_id,
            "customer_information": {
                "lead_id": "LEAD-001",
                "company_name": "Acme Corp",
                "contact_name": "Jane Buyer",
                "contact_email": contact_email,
            },
            "executive_summary": "Automate reporting workflows and improve forecast accuracy.",
            "customer_problem": "Manual spreadsheet reporting.",
            "proposed_solution": "SalesPilot AI Enterprise Suite",
            "roi": roi_result.model_dump(mode="json"),
            "pricing": [
                {
                    "product_id": "PROD-REP-01",
                    "product_name": "Enterprise Reporting",
                    "quantity": 25,
                    "unit_price": 1200.0,
                    "discount_pct": 0.0,
                    "total_price": 30000.0,
                    "currency": "USD",
                    "pricing_version": "v1",
                },
                {
                    "product_id": "PROD-IMP-01",
                    "product_name": "Enterprise Implementation Package",
                    "quantity": 1,
                    "unit_price": 15000.0,
                    "discount_pct": 0.0,
                    "total_price": 15000.0,
                    "currency": "USD",
                    "pricing_version": "v1",
                },
            ],
            "total_investment": 45000.0,
        }
    )
    proposal = proposal_model.model_dump(mode="json")
    store.upsert_proposal(
        proposal=proposal,
        organization_id=organization_id,
        run_id="run_test_1",
        status=status,
        lead_id="LEAD-001",
    )
    return proposal


def test_render_plain_text_and_html_escapes_untrusted_text():
    proposal = {
        "proposal_id": "prop_html_1",
        "customer_information": {
            "company_name": "Acme <script>alert(1)</script>",
            "contact_name": "Elena",
        },
        "executive_summary": "Summary with <b>tags</b>",
        "roi": {"roi_percentage": 185.0, "annual_savings": 90000.0, "payback_period_years": 0.75},
        "total_investment": 45000.0,
    }
    subject, plain_body, html_body = render_proposal_email(
        proposal=proposal,
        sender_name="Alex Rep",
        organization_name="SalesPilot Org",
        custom_message="Hello <img src=x onerror=alert(1)>",
        attachment_filename="prop_html_1_v1.pptx",
    )
    assert "prop_html_1" in subject
    assert "Executive Summary:" in plain_body
    assert "Projected ROI: 185.0%" in plain_body
    assert "prop_html_1_v1.pptx" in plain_body
    assert "<script>" not in html_body
    assert "&lt;b&gt;tags&lt;/b&gt;" in html_body
    assert "<img" not in html_body
    assert "&lt;img src=x onerror=alert(1)&gt;" in html_body

    _, _, default_note_html = render_proposal_email(
        proposal=proposal,
        sender_name="Alex Rep",
        organization_name="SalesPilot Org",
        custom_message=None,
    )
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in default_note_html


@pytest.mark.parametrize(
    "bad_email",
    [
        "",
        "   ",
        "not-an-email",
        "victim@example.com\r\nBcc: attacker@evil.com",
        "victim@example.com\nCc: evil@evil.com",
        "victim@example.com\x00",
        "Name <victim@example.com>",
        "a@b.com,c@d.com",
    ],
)
def test_invalid_recipient_and_header_injection_rejected(bad_email):
    with pytest.raises(EmailValidationError):
        validate_email_address(bad_email)


@pytest.mark.asyncio
async def test_header_injection_in_subject_rejected(tmp_path):
    service = EmailService(EmailSettings(EMAIL_BACKEND="mock"))
    with pytest.raises(EmailValidationError):
        await service.send_proposal_email(
            proposal={"proposal_id": "prop_1", "executive_summary": "Test"},
            to_email="buyer@example.com",
            sender_name="Alex",
            organization_name="Org",
            subject="Hello\r\nBcc: evil@attacker.com",
        )


def test_unsafe_attachment_paths_rejected(tmp_path):
    allowed_root = (tmp_path / "presentations" / "org_1").resolve()
    allowed_root.mkdir(parents=True)

    outside_file = tmp_path / "secret.pptx"
    outside_file.write_bytes(b"PK\x03\x04dummy")
    with pytest.raises(EmailValidationError):
        validate_attachment_path(outside_file, allowed_root=allowed_root)

    wrong_ext = allowed_root / "notes.txt"
    wrong_ext.write_text("not a pptx", encoding="utf-8")
    with pytest.raises(EmailValidationError):
        validate_attachment_path(wrong_ext, allowed_root=allowed_root)

    empty_pptx = allowed_root / "empty.pptx"
    empty_pptx.write_bytes(b"")
    with pytest.raises(EmailValidationError):
        validate_attachment_path(empty_pptx, allowed_root=allowed_root)

    traversal_path = allowed_root / ".." / "secret.pptx"
    with pytest.raises(EmailValidationError):
        validate_attachment_path(traversal_path, allowed_root=allowed_root)

    if hasattr(os, "symlink"):
        link_path = allowed_root / "link.pptx"
        try:
            link_path.symlink_to(outside_file)
        except OSError:
            pass
        else:
            with pytest.raises(EmailValidationError):
                validate_attachment_path(link_path, allowed_root=allowed_root)


@pytest.mark.asyncio
async def test_mock_mode_distinguishable_and_never_calls_smtp(tmp_path):
    service = EmailService(EmailSettings(EMAIL_BACKEND="mock"))
    with patch("app.services.email_service.smtplib.SMTP") as smtp_cls:
        result = await service.send_proposal_email(
            proposal={"proposal_id": "prop_mock_1", "executive_summary": "Summary"},
            to_email="buyer@example.com",
            sender_name="Alex",
            organization_name="Acme",
        )
    smtp_cls.assert_not_called()
    assert result.status == "mocked"
    assert result.provider == "mock"
    assert result.mock is True
    assert result.smtp_accepted is False
    assert result.inbox_delivery_confirmed is False


@pytest.mark.asyncio
async def test_missing_smtp_credentials_raise_configuration_error():
    service = EmailService(
        EmailSettings(
            EMAIL_BACKEND="smtp",
            SMTP_HOST="smtp.gmail.com",
            SMTP_PORT=587,
            SMTP_USERNAME="",
            SMTP_PASSWORD="",
            EMAIL_FROM_ADDRESS="sales@example.com",
        )
    )
    with pytest.raises(EmailConfigurationError):
        await service.send_proposal_email(
            proposal={"proposal_id": "prop_cfg_1", "executive_summary": "Summary"},
            to_email="buyer@example.com",
            sender_name="Alex",
            organization_name="Acme",
        )


@pytest.mark.asyncio
async def test_smtp_dispatch_with_attachment_and_verified_tls(tmp_path):
    pres_root = tmp_path / "presentations" / "org_1"
    pres_root.mkdir(parents=True)
    pptx_file = pres_root / "prop_smtp_1_v1.pptx"
    pptx_file.write_bytes(b"PK\x03\x04fake-pptx-content")

    captured_messages = []
    mock_server = MagicMock()
    mock_server.send_message.side_effect = lambda m: captured_messages.append(m) or {}

    service = EmailService(
        EmailSettings(
            EMAIL_BACKEND="smtp",
            SMTP_HOST="smtp.gmail.com",
            SMTP_PORT=587,
            SMTP_USERNAME="sender@example.com",
            SMTP_PASSWORD="app-password-secret",
            SMTP_USE_TLS=True,
            SMTP_USE_SSL=False,
            EMAIL_FROM_ADDRESS="sender@example.com",
            EMAIL_FROM_NAME="SalesPilot AI",
        )
    )

    with patch("app.services.email_service.smtplib.SMTP", return_value=mock_server) as smtp_cls:
        result = await service.send_proposal_email(
            proposal={
                "proposal_id": "prop_smtp_1",
                "customer_information": {"company_name": "Acme", "contact_name": "Jane"},
                "executive_summary": "Verified executive summary.",
            },
            to_email="buyer@example.com",
            cc=["cfo@example.com"],
            sender_name="Alex Rep",
            organization_name="Vendor Org",
            custom_message="Attached is our approved proposal.",
            attachment_path=pptx_file,
            allowed_attachment_root=pres_root,
        )

    smtp_cls.assert_called_once()
    mock_server.starttls.assert_called_once()
    assert mock_server.starttls.call_args.kwargs["context"] is not None
    mock_server.login.assert_called_once_with("sender@example.com", "app-password-secret")
    mock_server.send_message.assert_called_once()
    mock_server.quit.assert_called_once()

    assert result.status == "accepted_by_smtp"
    assert result.provider == "smtp"
    assert result.mock is False
    assert result.smtp_accepted is True
    assert result.inbox_delivery_confirmed is False
    assert result.attachment_filename == "prop_smtp_1_v1.pptx"

    raw_msg = captured_messages[0]
    parsed = email.message_from_bytes(raw_msg.as_bytes(), policy=policy.default)
    assert parsed["To"] == "buyer@example.com"
    assert parsed["Cc"] == "cfo@example.com"
    assert parsed.get_body(preferencelist=("plain",)).get_content().strip()
    assert "<html" in parsed.get_body(preferencelist=("html",)).get_content().lower()
    attachments = list(parsed.iter_attachments())
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "prop_smtp_1_v1.pptx"
    assert attachments[0].get_payload(decode=True) == b"PK\x03\x04fake-pptx-content"


@pytest.mark.asyncio
async def test_smtp_failures_and_uncertain_handoff_do_not_retry():
    service = EmailService(
        EmailSettings(
            EMAIL_BACKEND="smtp",
            SMTP_HOST="smtp.gmail.com",
            SMTP_PORT=587,
            SMTP_USERNAME="sender@example.com",
            SMTP_PASSWORD="app-password-secret",
            SMTP_USE_TLS=True,
            EMAIL_FROM_ADDRESS="sender@example.com",
        )
    )

    auth_fail_server = MagicMock()
    auth_fail_server.login.side_effect = smtplib.SMTPAuthenticationError(535, b"Invalid creds")
    with patch("app.services.email_service.smtplib.SMTP", return_value=auth_fail_server):
        with pytest.raises(EmailDeliveryError) as exc_info:
            await service.send_proposal_email(
                proposal={"proposal_id": "prop_fail_1", "executive_summary": "Summary"},
                to_email="buyer@example.com",
                sender_name="Alex",
                organization_name="Org",
            )
        assert exc_info.value.uncertain is False

    handoff_fail_server = MagicMock()
    handoff_fail_server.send_message.side_effect = TimeoutError("Socket timed out after DATA")
    with patch("app.services.email_service.smtplib.SMTP", return_value=handoff_fail_server):
        with pytest.raises(EmailDeliveryError) as exc_info:
            await service.send_proposal_email(
                proposal={"proposal_id": "prop_fail_2", "executive_summary": "Summary"},
                to_email="buyer@example.com",
                sender_name="Alex",
                organization_name="Org",
            )
        assert exc_info.value.uncertain is True
        assert handoff_fail_server.send_message.call_count == 1


def test_api_email_workflow_auth_approval_tenant_isolation_and_regression(tmp_path, monkeypatch):
    _reset_env_and_db(tmp_path, monkeypatch)

    with TestClient(app) as client:
        # Unauthenticated rejected
        unauth = client.post("/api/v1/proposals/prop_missing/send-email", json={})
        assert unauth.status_code == 401

        headers_a, org_a = _register(client, "admin@orga.test", "Org Alpha")
        headers_b, _org_b = _register(client, "admin@orgb.test", "Org Beta")

        # Seed pending proposal and verify unapproved dispatch is blocked even if APPROVAL_REQUIRED=false
        _seed_proposal(proposal_id="prop_pending_1", organization_id=org_a, status="Pending")
        monkeypatch.setenv("APPROVAL_REQUIRED", "false")
        get_settings.cache_clear()
        pending_resp = client.post(
            "/api/v1/proposals/prop_pending_1/send-email",
            headers=headers_a,
            json={"attach_presentation": False},
        )
        assert pending_resp.status_code == 409
        monkeypatch.setenv("APPROVAL_REQUIRED", "true")
        get_settings.cache_clear()

        # Approve proposal through existing approval workflow (regression check)
        approve_resp = client.post(
            "/api/v1/proposals/prop_pending_1/approve",
            headers=headers_a,
            json={"reason": "Ready for customer"},
        )
        assert approve_resp.status_code == 200, approve_resp.text
        assert approve_resp.json()["proposal"]["status"] == "Approved"

        # Cross-tenant access rejected
        cross_tenant = client.post(
            "/api/v1/proposals/prop_pending_1/send-email",
            headers=headers_b,
            json={"to_email": "attacker@orgb.test", "attach_presentation": False},
        )
        assert cross_tenant.status_code == 404

        # Invalid recipient rejected
        bad_rcpt = client.post(
            "/api/v1/proposals/prop_pending_1/send-email",
            headers=headers_a,
            json={"to_email": "bad\r\nBcc:evil@test.com", "attach_presentation": True},
        )
        assert bad_rcpt.status_code == 422

        # Mock dispatch with generated PPTX attachment + idempotency duplicate check
        idem_key = "idem-test-001"
        mock_send = client.post(
            "/api/v1/proposals/prop_pending_1/send-email",
            headers=headers_a,
            json={"attach_presentation": True, "idempotency_key": idem_key},
        )
        assert mock_send.status_code == 200, mock_send.text
        body = mock_send.json()
        assert body["status"] == "mocked"
        assert body["mock"] is True
        assert body["smtp_accepted"] is False
        assert body["inbox_delivery_confirmed"] is False
        assert body["recipient"] == "buyer@acme.test"
        assert body["attachment_filename"] and body["attachment_filename"].endswith(".pptx")
        assert body["audit_logged"] is True

        dup_send = client.post(
            "/api/v1/proposals/prop_pending_1/send-email",
            headers=headers_a,
            json={"attach_presentation": True, "idempotency_key": idem_key},
        )
        assert dup_send.status_code == 409

        # Verify activity logged in existing ActivityEvent table
        activities = client.get("/api/v1/activities", headers=headers_a).json()["activities"]
        assert any(
            act["agent"] == "email_dispatch" and act["entity"] == "prop_pending_1"
            for act in activities
        )


def test_api_smtp_dispatch_and_audit_failure_never_resends(tmp_path, monkeypatch):
    _reset_env_and_db(tmp_path, monkeypatch)
    monkeypatch.setenv("EMAIL_BACKEND", "smtp")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "sales@vendor.test")
    monkeypatch.setenv("SMTP_PASSWORD", "super-secret-pass")
    monkeypatch.setenv("SMTP_USE_TLS", "true")
    monkeypatch.setenv("EMAIL_FROM_ADDRESS", "sales@vendor.test")
    get_settings.cache_clear()

    with TestClient(app) as client:
        headers, org_id = _register(client, "admin@vendor.test", "Vendor Corp")
        _seed_proposal(proposal_id="prop_smtp_api", organization_id=org_id, status="Pending")
        approve_resp = client.post(
            "/api/v1/proposals/prop_smtp_api/approve",
            headers=headers,
            json={"reason": "Approved"},
        )
        assert approve_resp.status_code == 200

        mock_server = MagicMock()
        mock_server.send_message.return_value = {}
        with (
            patch("app.services.email_service.smtplib.SMTP", return_value=mock_server),
            patch.object(
                store, "record_email_activity", side_effect=RuntimeError("DB write failed")
            ),
        ):
            resp = client.post(
                "/api/v1/proposals/prop_smtp_api/send-email",
                headers=headers,
                json={"to_email": "controlled.test@example.com", "attach_presentation": True},
            )

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["status"] == "accepted_by_smtp"
        assert data["smtp_accepted"] is True
        assert data["inbox_delivery_confirmed"] is False
        assert data["audit_logged"] is False
        assert "audit_warning" in data
        assert mock_server.send_message.call_count == 1


@pytest.mark.asyncio
async def test_concurrent_duplicate_submissions_rejected(tmp_path, monkeypatch):
    _reset_env_and_db(tmp_path, monkeypatch)
    monkeypatch.setenv("EMAIL_BACKEND", "smtp")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "sales@vendor.test")
    monkeypatch.setenv("SMTP_PASSWORD", "super-secret-pass")
    monkeypatch.setenv("SMTP_USE_TLS", "true")
    monkeypatch.setenv("EMAIL_FROM_ADDRESS", "sales@vendor.test")
    get_settings.cache_clear()

    import httpx

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as aclient:
        reg = await aclient.post(
            "/api/v1/auth/register",
            json={
                "email": "concurrent@vendor.test",
                "password": "StrongPassword123!",
                "full_name": "Concurrent Admin",
                "organization_name": "Concurrent Org",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        org_id = reg.json()["user"]["organization_id"]
        _seed_proposal(proposal_id="prop_conc_1", organization_id=org_id, status="Approved")

        entered = asyncio.Event()
        release = asyncio.Event()

        async def slow_send(*_args, **_kwargs):
            entered.set()
            await release.wait()
            from app.services.email_service import EmailDispatchResult

            return EmailDispatchResult(
                status="accepted_by_smtp",
                provider="smtp",
                mock=False,
                smtp_accepted=True,
                inbox_delivery_confirmed=False,
                message_id="<msg1@vendor.test>",
                recipient="buyer@acme.test",
                subject="Proposal",
                detail="Accepted by SMTP",
            )

        with patch("fastapi_app.EmailService.send_proposal_email", side_effect=slow_send):
            task1 = asyncio.create_task(
                aclient.post(
                    "/api/v1/proposals/prop_conc_1/send-email",
                    headers=headers,
                    json={"attach_presentation": False},
                )
            )
            await entered.wait()
            resp2 = await aclient.post(
                "/api/v1/proposals/prop_conc_1/send-email",
                headers=headers,
                json={"attach_presentation": False},
            )
            release.set()
            resp1 = await task1

        assert resp1.status_code == 200
        assert resp2.status_code == 409


@pytest.mark.asyncio
async def test_partial_smtp_refusal_with_multiple_cc_marks_uncertain():
    service = EmailService(
        EmailSettings(
            EMAIL_BACKEND="smtp",
            SMTP_HOST="smtp.gmail.com",
            SMTP_PORT=587,
            SMTP_USERNAME="sender@example.com",
            SMTP_PASSWORD="app-password-secret",
            SMTP_USE_TLS=True,
            EMAIL_FROM_ADDRESS="sender@example.com",
        )
    )
    mock_server = MagicMock()
    mock_server.send_message.return_value = {
        "cc1@example.com": (550, b"Mailbox unavailable"),
        "cc2@example.com": (550, b"Mailbox unavailable"),
    }
    with patch("app.services.email_service.smtplib.SMTP", return_value=mock_server):
        with pytest.raises(EmailDeliveryError) as exc_info:
            await service.send_proposal_email(
                proposal={"proposal_id": "prop_partial_1", "executive_summary": "Summary"},
                to_email="buyer@example.com",
                cc=["cc1@example.com", "cc2@example.com"],
                sender_name="Alex",
                organization_name="Org",
            )
    assert exc_info.value.uncertain is True


@pytest.mark.asyncio
async def test_non_positive_smtp_timeout_raises_configuration_error():
    service = EmailService(
        EmailSettings(
            EMAIL_BACKEND="smtp",
            SMTP_HOST="smtp.gmail.com",
            SMTP_PORT=587,
            SMTP_USERNAME="sender@example.com",
            SMTP_PASSWORD="app-password-secret",
            SMTP_USE_TLS=True,
            SMTP_TIMEOUT_SECONDS=0,
            EMAIL_FROM_ADDRESS="sender@example.com",
        )
    )
    with pytest.raises(EmailConfigurationError):
        await service.send_proposal_email(
            proposal={"proposal_id": "prop_timeout_cfg", "executive_summary": "Summary"},
            to_email="buyer@example.com",
            sender_name="Alex",
            organization_name="Org",
        )


def test_auto_approved_proposal_generates_org_presentation_for_email(tmp_path, monkeypatch):
    _reset_env_and_db(tmp_path, monkeypatch)

    with TestClient(app) as client:
        headers, _org_id = _register(client, "auto@vendor.test", "Auto Org")
        run_resp = client.post(
            "/api/v1/agent/run",
            headers=headers,
            json={"query": "Prepare a proposal for LEAD-001", "auto_approve": True},
        )
        assert run_resp.status_code == 200, run_resp.text
        prop_id = run_resp.json()["result"]["proposal"]["proposal_id"]

        meta_resp = client.get(f"/api/v1/proposals/{prop_id}/presentation", headers=headers)
        assert meta_resp.status_code == 200, meta_resp.text
        assert meta_resp.json()["latest"]["slide_count"] == 12

        email_resp = client.post(
            f"/api/v1/proposals/{prop_id}/send-email",
            headers=headers,
            json={"attach_presentation": True},
        )
        assert email_resp.status_code == 200, email_resp.text
        assert email_resp.json()["attachment_filename"].endswith(".pptx")


@pytest.mark.asyncio
async def test_email_service_attaches_pptx_pdf_and_docx_with_correct_mime_types(tmp_path):
    root = (tmp_path / "docs").resolve()
    root.mkdir(parents=True)
    pptx_file = root / "deck.pptx"
    pdf_file = root / "proposal.pdf"
    docx_file = root / "proposal.docx"
    pptx_file.write_bytes(b"PK\x03\x04pptx")
    pdf_file.write_bytes(b"%PDF-1.4\npdf")
    docx_file.write_bytes(b"PK\x03\x04docx")

    service = EmailService(EmailSettings(EMAIL_BACKEND="mock"))
    built = service._build_message(
        from_address="noreply@example.com",
        from_name="SalesPilot AI",
        to_email="buyer@example.com",
        cc_list=[],
        subject="Proposal Package",
        plain_body="Plain body",
        html_body="<p>HTML body</p>",
        attachments=[pptx_file, pdf_file, docx_file],
    )
    attached = [(part.get_filename(), part.get_content_type()) for part in built.iter_attachments()]
    assert attached == [
        ("deck.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
        ("proposal.pdf", "application/pdf"),
        (
            "proposal.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
    ]

    result = await service.send_proposal_email(
        proposal={"proposal_id": "prop_multi_1", "executive_summary": "Summary"},
        to_email="buyer@example.com",
        sender_name="Alex",
        organization_name="Org",
        attachments=[(pptx_file, root), (pdf_file, root), (docx_file, root)],
    )
    assert result.attachment_filenames == ["deck.pptx", "proposal.pdf", "proposal.docx"]
    assert result.attachment_filename == "deck.pptx"


def test_send_email_attaches_pdf_and_docx_documents(tmp_path, monkeypatch):
    import fastapi_app

    _reset_env_and_db(tmp_path, monkeypatch)
    monkeypatch.setattr(fastapi_app, "_proposal_doc_outputs_root", lambda: tmp_path / "outputs")

    with TestClient(app) as client:
        headers, _org_id = _register(client, "docs_email@vendor.test", "Docs Org")
        run_resp = client.post(
            "/api/v1/agent/run",
            headers=headers,
            json={"query": "Prepare a proposal for LEAD-001", "auto_approve": True},
        )
        assert run_resp.status_code == 200, run_resp.text
        prop_id = run_resp.json()["result"]["proposal"]["proposal_id"]

        email_resp = client.post(
            f"/api/v1/proposals/{prop_id}/send-email",
            headers=headers,
            json={
                "to_email": "buyer@example.com",
                "attach_presentation": False,
                "attach_pdf": True,
                "attach_docx": True,
            },
        )
        assert email_resp.status_code == 200, email_resp.text
        body = email_resp.json()
        assert len(body["attachment_filenames"]) == 2
        assert any(name.endswith(".pdf") for name in body["attachment_filenames"])
        assert any(name.endswith(".docx") for name in body["attachment_filenames"])
