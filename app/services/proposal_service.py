"""Business service for proposal updates, presentations, DOCX/PDF generation, and email dispatch."""

from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.auth.deps import AuthUser
from app.config.settings import get_settings
from app.database.api_store import store
from app.exceptions import (
    EmailConfigurationError,
    EmailDeliveryError,
    EmailValidationError,
)
from app.mcp.adapters.presentation_adapter import LocalPresentationAdapter
from app.mcp.gateway import MCPGateway
from app.observability.logging import get_logger
from app.schemas import Proposal
from app.services.crm_service import CRMService, get_default_crm_adapter
from app.services.email_service import EmailService
from app.tools.document_generator import (
    DocumentQAFailedError,
    DocumentValidationError,
    ProposalDocumentGenerator,
    find_proposal_document_paths,
    proposal_input_from_stored_proposal,
)
from app.tools.presentation.tool import PresentationTool

logger = get_logger("proposal_service")
BASE_DIR = Path(__file__).resolve().parents[2]

_EMAIL_INFLIGHT_LOCK = asyncio.Lock()
_EMAIL_INFLIGHT_PROPOSALS: set[tuple[str, str]] = set()
_EMAIL_RECENT_IDEMPOTENCY: dict[tuple[str, str, str], float] = {}
_EMAIL_IDEMPOTENCY_TTL_SECONDS = 300.0


def resolve_outputs_root() -> Path:
    """Resolve DOCX/PDF output root, honoring fastapi_app._proposal_doc_outputs_root hooks in tests."""
    fa = sys.modules.get("fastapi_app")
    hook = getattr(fa, "_proposal_doc_outputs_root", None) if fa is not None else None
    if callable(hook) and hook is not resolve_outputs_root:
        return Path(hook())
    return BASE_DIR / "outputs" / "proposals"


def _resolve_email_service_cls() -> type[EmailService]:
    fa = sys.modules.get("fastapi_app")
    if fa is not None and hasattr(fa, "EmailService"):
        return getattr(fa, "EmailService")
    return EmailService


def write_doc_tenant_meta(docx_path_str: str, organization_id: str, proposal_id: str) -> None:
    meta_path = Path(docx_path_str).with_suffix(".meta.json")
    meta_path.write_text(
        json.dumps({"organization_id": organization_id, "proposal_id": proposal_id}),
        encoding="utf-8",
    )


def verify_doc_tenant_meta(file_path: Path, organization_id: str) -> bool:
    meta_path = file_path.with_suffix(".meta.json")
    if not meta_path.is_file():
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return meta.get("organization_id") == organization_id
    except Exception:
        return False


def format_document_result(result: Any) -> dict[str, Any]:
    data = result.model_dump(mode="json")
    pid = result.proposal_id
    ver = result.version
    data["docx_download_url"] = (
        f"/api/v1/proposals/{pid}/document/download?format=docx&version={ver}"
    )
    data["pdf_download_url"] = f"/api/v1/proposals/{pid}/document/download?format=pdf&version={ver}"
    return data


def _presentation_tool(organization_id: str | None = None) -> PresentationTool:
    output_dir = BASE_DIR / "data" / "presentations"
    if organization_id:
        output_dir = output_dir / organization_id
    return PresentationTool(MCPGateway(presentation_adapter=LocalPresentationAdapter(output_dir)))


async def generate_and_record_presentation(
    *,
    proposal_id: str,
    proposal_data: dict[str, Any],
    current_user: AuthUser,
) -> tuple[dict[str, Any], dict[str, Any]]:
    existing_versions = store.list_presentations(proposal_id, current_user.organization_id)
    next_version = (existing_versions[0]["version"] + 1) if existing_versions else 1
    proposal = Proposal.model_validate(proposal_data)
    result = await _presentation_tool(
        current_user.organization_id
    ).create_presentation_from_proposal(
        proposal,
        prepared_by=current_user.full_name,
        version=next_version,
    )
    if not result.success or not result.data or not result.data.file_path:
        raise RuntimeError(result.error or "Presentation was not generated")

    pres_record = store.save_presentation_version(
        proposal_id=proposal_id,
        organization_id=current_user.organization_id,
        storage_path=result.data.file_path,
        slide_count=result.data.slide_count,
        size_bytes=result.data.file_size_bytes or 0,
        slide_titles=(result.metadata or {}).get("slide_titles", []),
        created_by=current_user.user_id,
    )
    return pres_record, result.data.model_dump(mode="json")


async def generate_proposal_documents_from_payload(
    *,
    payload: dict[str, Any],
    current_user: AuthUser,
    use_llm: bool = False,
    strict_qa: bool = True,
) -> dict[str, Any]:
    body = dict(payload)
    body.setdefault("organization_id", current_user.organization_id)
    generator = ProposalDocumentGenerator(outputs_root=resolve_outputs_root())
    try:
        gen_result = await generator.generate(
            body,
            use_llm=use_llm,
            strict_qa=strict_qa,
            auto_increment_version=False,
        )
    except DocumentValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail={"message": "Proposal input validation failed", "errors": exc.errors},
        ) from exc
    except DocumentQAFailedError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Generated proposal failed QA checks",
                "errors": exc.qa_report.errors,
                "qa_report": exc.qa_report.model_dump(mode="json"),
            },
        ) from exc

    write_doc_tenant_meta(
        gen_result.docx_path, current_user.organization_id, gen_result.proposal_id
    )
    return format_document_result(gen_result)


async def generate_stored_proposal_documents(
    *,
    proposal_id: str,
    current_user: AuthUser,
    use_llm: bool = False,
) -> dict[str, Any]:
    proposal_data = store.get_proposal(proposal_id, current_user.organization_id)
    if not proposal_data:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if (
        get_settings().app.approval_required
        and str(proposal_data.get("status", "")).lower() != "approved"
    ):
        raise HTTPException(
            status_code=409,
            detail="Proposal must be approved before generating DOCX/PDF documents",
        )

    prop_input = proposal_input_from_stored_proposal(
        proposal_data,
        prepared_by=current_user.full_name or "Enterprise Solutions Team",
        organization_id=current_user.organization_id,
    )
    generator = ProposalDocumentGenerator(outputs_root=resolve_outputs_root())
    try:
        gen_result = await generator.generate(
            prop_input,
            use_llm=use_llm,
            strict_qa=True,
            auto_increment_version=True,
        )
    except DocumentValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Stored proposal missing mandatory document fields",
                "errors": exc.errors,
            },
        ) from exc
    except DocumentQAFailedError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Generated proposal failed QA checks",
                "errors": exc.qa_report.errors,
                "qa_report": exc.qa_report.model_dump(mode="json"),
            },
        ) from exc

    write_doc_tenant_meta(
        gen_result.docx_path, current_user.organization_id, gen_result.proposal_id
    )
    return format_document_result(gen_result)


def resolve_proposal_document_download(
    *,
    proposal_id: str,
    doc_format: str,
    version: int | None,
    current_user: AuthUser,
) -> tuple[Path, str]:
    if not re.match(r"^[A-Za-z0-9_-]{2,80}$", proposal_id):
        raise HTTPException(status_code=400, detail="Invalid proposal_id")
    fmt = doc_format.lower().lstrip(".")
    if fmt not in {"docx", "pdf"}:
        raise HTTPException(status_code=400, detail="format must be 'docx' or 'pdf'")

    proposal = store.get_proposal(proposal_id, current_user.organization_id)
    outputs_root = resolve_outputs_root()
    path = find_proposal_document_paths(outputs_root, proposal_id, doc_format=fmt, version=version)
    if not path or not path.is_file():
        raise HTTPException(status_code=404, detail=f"Generated {fmt.upper()} document not found")

    if proposal is not None:
        if (
            get_settings().app.approval_required
            and str(proposal.get("status", "")).lower() != "approved"
        ):
            raise HTTPException(status_code=404, detail="Approved proposal document not found")
    elif not verify_doc_tenant_meta(path, current_user.organization_id):
        raise HTTPException(status_code=404, detail="Proposal document not found")

    media_type = (
        "application/pdf"
        if fmt == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return path, media_type


async def dispatch_proposal_email(
    *,
    proposal_id: str,
    current_user: AuthUser,
    to_email: str | None,
    cc: list[str],
    subject: str | None,
    message: str | None,
    attach_presentation: bool,
    attach_pdf: bool,
    attach_docx: bool,
    presentation_version: int | None,
    document_version: int | None,
    idempotency_key: str | None,
    header_idempotency_key: str | None,
    request_id: str | None,
) -> dict[str, Any]:
    organization_id = current_user.organization_id
    proposal = store.get_proposal(proposal_id, organization_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if str(proposal.get("status", "")).lower() != "approved":
        raise HTTPException(
            status_code=409,
            detail="Only approved proposals can be dispatched by email",
        )

    raw_idem = idempotency_key or header_idempotency_key
    idem_key = raw_idem.strip() if isinstance(raw_idem, str) and raw_idem.strip() else None
    inflight_key = (organization_id, proposal_id)
    now_mono = time.monotonic()

    async with _EMAIL_INFLIGHT_LOCK:
        expired = [
            k
            for k, ts in _EMAIL_RECENT_IDEMPOTENCY.items()
            if now_mono - ts > _EMAIL_IDEMPOTENCY_TTL_SECONDS
        ]
        for k in expired:
            _EMAIL_RECENT_IDEMPOTENCY.pop(k, None)

        if inflight_key in _EMAIL_INFLIGHT_PROPOSALS:
            raise HTTPException(
                status_code=409,
                detail="An email dispatch for this proposal is already in progress",
            )
        if idem_key and (organization_id, proposal_id, idem_key) in _EMAIL_RECENT_IDEMPOTENCY:
            raise HTTPException(
                status_code=409,
                detail="Duplicate email submission blocked for this idempotency key",
            )
        _EMAIL_INFLIGHT_PROPOSALS.add(inflight_key)

    started = time.perf_counter()
    attachment_path: str | None = None
    recipient_email: str | None = to_email

    try:
        if recipient_email is None or (isinstance(recipient_email, str) and recipient_email == ""):
            customer_info = proposal.get("customer_information") or {}
            recipient_email = customer_info.get("contact_email")
            if not recipient_email and proposal.get("lead_id"):
                try:
                    lead = await CRMService(get_default_crm_adapter()).get_lead(
                        str(proposal["lead_id"]), organization_id
                    )
                    recipient_email = lead.contact_email
                except Exception:
                    recipient_email = None
            if not recipient_email and proposal.get("customer_id"):
                try:
                    customer = await CRMService(get_default_crm_adapter()).get_customer(
                        str(proposal["customer_id"]), organization_id
                    )
                    recipient_email = customer.contact_email
                except Exception:
                    recipient_email = None

        if not recipient_email:
            raise HTTPException(
                status_code=422,
                detail="Recipient email address is required; no contact email found on proposal or CRM record",
            )

        if attach_presentation:
            versions = store.list_presentations(proposal_id, organization_id)
            if presentation_version is not None:
                target = next(
                    (v for v in versions if v["version"] == presentation_version),
                    None,
                )
                if not target:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Presentation version {presentation_version} not found",
                    )
                attachment_path = target.get("storage_path")
            else:
                target = versions[0] if versions else None
                attachment_path = (
                    target["storage_path"] if target else proposal.get("presentation_path")
                )
            if not attachment_path:
                raise HTTPException(
                    status_code=409,
                    detail="No generated PPTX presentation is available to attach",
                )

        org_presentations_root = (BASE_DIR / "data" / "presentations" / organization_id).resolve()
        extra_attachments: list[tuple[Path, Path]] = []

        if attach_pdf or attach_docx:
            outputs_root = resolve_outputs_root().resolve()
            pdf_doc = (
                find_proposal_document_paths(
                    outputs_root, proposal_id, doc_format="pdf", version=document_version
                )
                if attach_pdf
                else None
            )
            docx_doc = (
                find_proposal_document_paths(
                    outputs_root, proposal_id, doc_format="docx", version=document_version
                )
                if attach_docx
                else None
            )
            for doc_candidate in (pdf_doc, docx_doc):
                if doc_candidate is not None and doc_candidate.with_suffix(".meta.json").is_file():
                    if not verify_doc_tenant_meta(doc_candidate, organization_id):
                        doc_candidate = None

            needs_pdf = attach_pdf and (pdf_doc is None or not pdf_doc.is_file())
            needs_docx = attach_docx and (docx_doc is None or not docx_doc.is_file())

            if (needs_pdf or needs_docx) and document_version is not None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Document version {document_version} not found",
                )

            if needs_pdf or needs_docx:
                prop_input = proposal_input_from_stored_proposal(
                    proposal,
                    prepared_by=current_user.full_name or "Enterprise Solutions Team",
                    organization_id=organization_id,
                )
                gen_result = await ProposalDocumentGenerator(outputs_root=outputs_root).generate(
                    prop_input,
                    use_llm=False,
                    strict_qa=True,
                    auto_increment_version=True,
                )
                write_doc_tenant_meta(gen_result.docx_path, organization_id, gen_result.proposal_id)
                pdf_doc = Path(gen_result.pdf_path)
                docx_doc = Path(gen_result.docx_path)

            if attach_pdf and pdf_doc and pdf_doc.is_file():
                extra_attachments.append((pdf_doc, outputs_root))
            if attach_docx and docx_doc and docx_doc.is_file():
                extra_attachments.append((docx_doc, outputs_root))

        subject_arg = subject
        if (
            isinstance(subject_arg, str)
            and not subject_arg.strip()
            and not any(ch in subject_arg for ch in ("\r", "\n", "\x00"))
        ):
            subject_arg = None

        email_service = _resolve_email_service_cls()()
        email_kwargs: dict[str, Any] = {
            "proposal": proposal,
            "to_email": recipient_email,
            "sender_name": current_user.full_name,
            "organization_name": current_user.organization_name,
            "cc": cc,
            "subject": subject_arg,
            "custom_message": message,
            "reply_to": current_user.email,
            "attachment_path": attachment_path,
            "allowed_attachment_root": org_presentations_root,
        }
        if extra_attachments:
            email_kwargs["attachments"] = extra_attachments
        dispatch_result = await email_service.send_proposal_email(**email_kwargs)
        latency_ms = round((time.perf_counter() - started) * 1000, 2)

        if idem_key:
            async with _EMAIL_INFLIGHT_LOCK:
                _EMAIL_RECENT_IDEMPOTENCY[(organization_id, proposal_id, idem_key)] = (
                    time.monotonic()
                )

        audit_logged = True
        audit_warning: str | None = None
        try:
            store.record_email_activity(
                organization_id=organization_id,
                proposal_id=proposal_id,
                recipient=dispatch_result.recipient,
                subject=dispatch_result.subject,
                status=dispatch_result.status,
                run_id=proposal.get("run_id"),
                request_id=request_id,
                latency_ms=latency_ms,
                detail=dispatch_result.detail,
            )
        except Exception as audit_exc:
            audit_logged = False
            audit_warning = "Email dispatch completed, but activity audit logging failed; do not resend automatically."
            logger.exception(
                "Email audit logging failed after dispatch",
                proposal_id=proposal_id,
                status=dispatch_result.status,
                error=str(audit_exc),
            )

        payload = dispatch_result.to_dict()
        payload["proposal_id"] = proposal_id
        payload["audit_logged"] = audit_logged
        if audit_warning:
            payload["audit_warning"] = audit_warning
        return payload

    except HTTPException:
        raise
    except EmailValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except EmailConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except EmailDeliveryError as exc:
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        fail_status = "delivery_uncertain" if exc.uncertain else "error"
        try:
            store.record_email_activity(
                organization_id=organization_id,
                proposal_id=proposal_id,
                recipient=str(recipient_email or ""),
                subject=str(subject or f"Proposal {proposal_id}"),
                status=fail_status,
                run_id=proposal.get("run_id"),
                request_id=request_id,
                latency_ms=latency_ms,
                detail=str(exc),
            )
        except Exception:
            logger.warning("Failed to record email failure activity", proposal_id=proposal_id)
        logger.error(
            "Proposal email dispatch failed",
            proposal_id=proposal_id,
            uncertain=exc.uncertain,
            error=str(exc),
        )
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    finally:
        async with _EMAIL_INFLIGHT_LOCK:
            _EMAIL_INFLIGHT_PROPOSALS.discard(inflight_key)
