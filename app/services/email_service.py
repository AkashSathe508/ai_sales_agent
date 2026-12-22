"""Outbound proposal email service using Python stdlib smtplib and EmailMessage."""

from __future__ import annotations

import asyncio
import html
import re
import smtplib
import ssl
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr, getaddresses, make_msgid
from pathlib import Path
from typing import Any

from app.config.settings import EmailSettings, get_settings
from app.exceptions import (
    EmailConfigurationError,
    EmailDeliveryError,
    EmailValidationError,
)
from app.observability.logging import get_logger

logger = get_logger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
ALLOWED_PRESENTATIONS_ROOT = (BASE_DIR / "data" / "presentations").resolve()
PPTX_MIME_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
PDF_MIME_TYPE = "application/pdf"
DOCX_MIME_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ATTACHMENT_MIME_TYPES: dict[str, str] = {
    ".pptx": PPTX_MIME_TYPE,
    ".pdf": PDF_MIME_TYPE,
    ".docx": DOCX_MIME_TYPE,
}
MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_CC_RECIPIENTS = 10
MAX_MESSAGE_LENGTH = 10_000

_CONTROL_CHARS_RE = re.compile(r"[\r\n\x00-\x1f\x7f]")
_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
_PLACEHOLDER_SECRETS = {
    "",
    "your_smtp_password_here",
    "your_app_password_here",
    "replace_me",
    "changeme",
}


def validate_email_address(value: str, field_name: str = "recipient") -> str:
    """Validate an email address and reject header-injection control characters."""
    if not isinstance(value, str):
        raise EmailValidationError(f"Invalid {field_name}: email address must be a string")
    if _CONTROL_CHARS_RE.search(value):
        raise EmailValidationError(f"Invalid {field_name}: control characters are not allowed")
    cleaned = value.strip()
    if not cleaned or len(cleaned) > 254:
        raise EmailValidationError(f"Invalid {field_name} email address")
    if any(ch in cleaned for ch in ("<", ">", ",", ";", " ")):
        raise EmailValidationError(f"Invalid {field_name} email address format")
    if not _EMAIL_RE.match(cleaned):
        raise EmailValidationError(f"Invalid {field_name} email address format")
    return cleaned


def sanitize_header_text(value: str, field_name: str, *, max_length: int = 200) -> str:
    """Validate single-line header values (Subject, display name) against CRLF injection."""
    if not isinstance(value, str):
        raise EmailValidationError(f"Invalid {field_name}: must be a string")
    if _CONTROL_CHARS_RE.search(value):
        raise EmailValidationError(
            f"Invalid {field_name}: newline or control characters are not allowed"
        )
    cleaned = value.strip()
    if not cleaned:
        raise EmailValidationError(f"{field_name} cannot be empty")
    if len(cleaned) > max_length:
        raise EmailValidationError(
            f"{field_name} exceeds maximum length of {max_length} characters"
        )
    return cleaned


def validate_attachment_path(
    attachment_path: str | Path,
    *,
    allowed_root: Path | None = None,
    allowed_extensions: set[str] | None = None,
) -> Path:
    """Validate that an attachment exists, has an allowed extension, and stays inside allowed_root."""
    raw_str = str(attachment_path or "")
    if not raw_str or "\x00" in raw_str or "\r" in raw_str or "\n" in raw_str:
        raise EmailValidationError("Invalid attachment path")

    root = (allowed_root or ALLOWED_PRESENTATIONS_ROOT).resolve()
    raw_path = Path(raw_str)
    if raw_path.is_symlink():
        raise EmailValidationError("Unsafe attachment path: symlinks are not permitted")

    try:
        resolved = raw_path.resolve(strict=True)
    except OSError as exc:
        raise EmailValidationError("Attachment file not found") from exc

    if resolved == root or not resolved.is_relative_to(root):
        raise EmailValidationError("Unsafe attachment path outside permitted directory")
    if not resolved.is_file():
        raise EmailValidationError("Attachment path is not a regular file")
    allowed_exts = {ext.lower() for ext in (allowed_extensions or ATTACHMENT_MIME_TYPES.keys())}
    if resolved.suffix.lower() not in allowed_exts:
        raise EmailValidationError(
            f"Unsupported attachment file type; expected one of {', '.join(sorted(allowed_exts))}"
        )
    if _CONTROL_CHARS_RE.search(resolved.name):
        raise EmailValidationError("Invalid attachment filename")

    size_bytes = resolved.stat().st_size
    if size_bytes <= 0:
        raise EmailValidationError("Attachment file is empty")
    if size_bytes > MAX_ATTACHMENT_BYTES:
        raise EmailValidationError(
            f"Attachment exceeds maximum allowed size ({MAX_ATTACHMENT_BYTES // (1024 * 1024)} MB)"
        )
    return resolved


def validate_smtp_config(cfg: EmailSettings) -> tuple[str, str]:
    """Validate SMTP configuration and return (from_address, from_name)."""
    host = (cfg.smtp_host or "").strip()
    if not host or _CONTROL_CHARS_RE.search(host):
        raise EmailConfigurationError("SMTP_HOST is not configured")
    if cfg.smtp_port < 1 or cfg.smtp_port > 65535:
        raise EmailConfigurationError("SMTP_PORT must be between 1 and 65535")
    if cfg.smtp_timeout_seconds <= 0:
        raise EmailConfigurationError("SMTP_TIMEOUT_SECONDS must be greater than 0")
    if cfg.smtp_use_tls and cfg.smtp_use_ssl:
        raise EmailConfigurationError(
            "Configure either SMTP_USE_TLS=true or SMTP_USE_SSL=true, not both"
        )
    if not cfg.smtp_use_tls and not cfg.smtp_use_ssl:
        raise EmailConfigurationError(
            "Secure transport is required: enable SMTP_USE_TLS or SMTP_USE_SSL"
        )

    username = (cfg.smtp_username or "").strip()
    password = cfg.smtp_password or ""
    if not username or password.strip() in _PLACEHOLDER_SECRETS:
        raise EmailConfigurationError(
            "SMTP_USERNAME and SMTP_PASSWORD must be configured in environment variables"
        )

    raw_from = (cfg.from_address or "").strip() or username
    try:
        from_address = validate_email_address(raw_from, field_name="EMAIL_FROM_ADDRESS")
    except EmailValidationError as exc:
        raise EmailConfigurationError(str(exc)) from exc

    try:
        from_name = sanitize_header_text(
            cfg.from_name or "SalesPilot AI", field_name="EMAIL_FROM_NAME", max_length=120
        )
    except EmailValidationError as exc:
        raise EmailConfigurationError(str(exc)) from exc

    return from_address, from_name


def render_proposal_email(
    *,
    proposal: dict[str, Any],
    sender_name: str,
    organization_name: str,
    custom_message: str | None = None,
    attachment_filename: str | None = None,
    attachment_filenames: list[str] | None = None,
) -> tuple[str, str, str]:
    """Render default subject, plain-text body, and HTML body for an approved proposal."""
    customer_info = proposal.get("customer_information") or {}
    company_name = customer_info.get("company_name") or proposal.get("customer") or "Valued Partner"
    contact_name = customer_info.get("contact_name") or "there"
    proposal_id = str(proposal.get("proposal_id") or proposal.get("id") or "Proposal")
    exec_summary = str(proposal.get("executive_summary") or "Proposal details attached.")

    roi = proposal.get("roi") or {}
    roi_pct = roi.get("roi_percentage")
    annual_savings = roi.get("annual_savings")
    payback_years = roi.get("payback_period_years")
    total_investment = proposal.get("total_investment")
    if total_investment is None:
        pricing = proposal.get("pricing") or []
        totals = [
            p.get("total_price")
            for p in pricing
            if isinstance(p, dict) and p.get("total_price") is not None
        ]
        if totals:
            total_investment = sum(totals)

    default_subject = sanitize_header_text(
        f"{organization_name} Proposal for {company_name} ({proposal_id})",
        field_name="subject",
        max_length=200,
    )

    clean_note = (custom_message or "").replace("\x00", "").strip()
    if len(clean_note) > MAX_MESSAGE_LENGTH:
        raise EmailValidationError(
            f"Message body exceeds maximum length of {MAX_MESSAGE_LENGTH} characters"
        )

    metrics_lines: list[str] = []
    if total_investment is not None:
        metrics_lines.append(f"- Total Investment: ${float(total_investment):,.2f}")
    if roi_pct is not None:
        metrics_lines.append(f"- Projected ROI: {roi_pct}%")
    if annual_savings is not None:
        metrics_lines.append(f"- Estimated Annual Savings: ${float(annual_savings):,.2f}")
    if payback_years is not None:
        metrics_lines.append(f"- Estimated Payback: {float(payback_years) * 12:.1f} months")

    plain_parts = [f"Hello {contact_name},", ""]
    if clean_note:
        plain_parts.extend([clean_note, ""])
    else:
        plain_parts.extend(
            [
                f"Please find our approved proposal ({proposal_id}) for {company_name}.",
                "",
            ]
        )
    resolved_attachments = list(
        attachment_filenames or ([attachment_filename] if attachment_filename else [])
    )
    plain_parts.extend(["Executive Summary:", exec_summary, ""])
    if metrics_lines:
        plain_parts.extend(["Key Commercial & ROI Highlights:", *metrics_lines, ""])
    if resolved_attachments:
        label = (
            "Attached Presentation Deck"
            if len(resolved_attachments) == 1
            else "Attached Proposal Files"
        )
        plain_parts.extend([f"{label}: {', '.join(resolved_attachments)}", ""])
    plain_parts.extend(["Best regards,", f"{sender_name}", f"{organization_name}"])
    plain_body = "\n".join(plain_parts)

    esc = html.escape
    note_html = (
        f'<p style="margin:0 0 14px;white-space:pre-line;">{esc(clean_note)}</p>'
        if clean_note
        else f'<p style="margin:0 0 14px;">Please find our approved proposal (<strong>{esc(proposal_id)}</strong>) for <strong>{esc(company_name)}</strong>.</p>'
    )
    metrics_html = ""
    if metrics_lines:
        rows = "".join(
            f'<li style="margin:4px 0;">{esc(line.lstrip("- "))}</li>' for line in metrics_lines
        )
        metrics_html = (
            '<div style="margin:16px 0;padding:12px 16px;background:#f8fafc;'
            'border:1px solid #e2e8f0;border-radius:8px;">'
            '<p style="margin:0 0 8px;font-weight:600;color:#0f172a;">'
            "Key Commercial &amp; ROI Highlights</p>"
            f'<ul style="margin:0;padding-left:18px;color:#334155;">{rows}</ul>'
            "</div>"
        )
    if resolved_attachments:
        html_label = (
            "Attached presentation deck:"
            if len(resolved_attachments) == 1
            else "Attached proposal files:"
        )
        attachment_html = (
            f'<p style="margin:14px 0 0;font-size:13px;color:#475569;">'
            f"{html_label} <strong>{esc(', '.join(resolved_attachments))}</strong></p>"
        )
    else:
        attachment_html = ""

    html_body = (
        '<!DOCTYPE html><html><body style="font-family:Arial,Helvetica,sans-serif;'
        'font-size:14px;line-height:1.55;color:#1e293b;margin:0;padding:24px;">'
        '<div style="max-width:640px;margin:0 auto;border:1px solid #e2e8f0;'
        'border-radius:10px;padding:24px;background:#ffffff;">'
        f'<p style="margin:0 0 14px;">Hello {esc(contact_name)},</p>'
        f"{note_html}"
        '<div style="margin:16px 0;">'
        '<p style="margin:0 0 6px;font-weight:600;color:#0f172a;">Executive Summary</p>'
        f'<p style="margin:0;color:#334155;white-space:pre-line;">{esc(exec_summary)}</p>'
        "</div>"
        f"{metrics_html}"
        f"{attachment_html}"
        '<hr style="border:none;border-top:1px solid #e2e8f0;margin:20px 0;"/>'
        f'<p style="margin:0;color:#475569;">Best regards,<br/>'
        f"<strong>{esc(sender_name)}</strong><br/>{esc(organization_name)}</p>"
        "</div></body></html>"
    )

    return default_subject, plain_body, html_body


@dataclass(frozen=True)
class EmailDispatchResult:
    """Structured result distinguishing mock simulation from SMTP relay acceptance."""

    status: str  # "mocked" | "accepted_by_smtp"
    provider: str  # "mock" | "smtp"
    mock: bool
    smtp_accepted: bool
    inbox_delivery_confirmed: bool
    message_id: str
    recipient: str
    cc: list[str] = field(default_factory=list)
    subject: str = ""
    attachment_filename: str | None = None
    attachment_filenames: list[str] = field(default_factory=list)
    sent_at: str = ""
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "provider": self.provider,
            "mock": self.mock,
            "smtp_accepted": self.smtp_accepted,
            "inbox_delivery_confirmed": self.inbox_delivery_confirmed,
            "message_id": self.message_id,
            "recipient": self.recipient,
            "cc": self.cc,
            "subject": self.subject,
            "attachment_filename": self.attachment_filename,
            "attachment_filenames": self.attachment_filenames,
            "sent_at": self.sent_at,
            "detail": self.detail,
        }


class EmailService:
    """Service for validating, rendering, and dispatching proposal emails via SMTP or mock."""

    def __init__(self, settings: EmailSettings | None = None) -> None:
        self._settings = settings or get_settings().email

    def _build_message(
        self,
        *,
        from_address: str,
        from_name: str,
        to_email: str,
        cc_list: list[str],
        subject: str,
        plain_body: str,
        html_body: str,
        reply_to: str | None = None,
        attachment: Path | None = None,
        attachments: list[Path] | None = None,
    ) -> EmailMessage:
        msg = EmailMessage()
        msg["Message-ID"] = make_msgid(domain=from_address.split("@", 1)[1])
        msg["From"] = formataddr((from_name, from_address))
        msg["To"] = to_email
        if cc_list:
            msg["Cc"] = ", ".join(cc_list)
        if reply_to:
            msg["Reply-To"] = reply_to
        msg["Subject"] = subject
        msg.set_content(plain_body, charset="utf-8")
        msg.add_alternative(html_body, subtype="html", charset="utf-8")

        all_attachments: list[Path] = list(attachments or [])
        if attachment is not None and attachment not in all_attachments:
            all_attachments.insert(0, attachment)

        for file_path in all_attachments:
            payload = file_path.read_bytes()
            mime_type = ATTACHMENT_MIME_TYPES.get(file_path.suffix.lower(), PPTX_MIME_TYPE)
            maintype, subtype = mime_type.split("/", 1)
            msg.add_attachment(
                payload,
                maintype=maintype,
                subtype=subtype,
                filename=file_path.name,
            )
        return msg

    def _send_via_smtp_sync(self, msg: EmailMessage, cfg: EmailSettings) -> None:
        """Send an EmailMessage via stdlib smtplib with verified TLS certificates."""
        ssl_context = ssl.create_default_context()
        host = cfg.smtp_host.strip()
        port = cfg.smtp_port
        timeout = cfg.smtp_timeout_seconds
        username = cfg.smtp_username.strip()
        password = cfg.smtp_password

        server: smtplib.SMTP | None = None
        handoff_started = False
        handoff_succeeded = False
        try:
            if cfg.smtp_use_ssl:
                server = smtplib.SMTP_SSL(
                    host=host,
                    port=port,
                    timeout=timeout,
                    context=ssl_context,
                )
                server.ehlo()
            else:
                server = smtplib.SMTP(host=host, port=port, timeout=timeout)
                server.ehlo()
                if cfg.smtp_use_tls:
                    server.starttls(context=ssl_context)
                    server.ehlo()

            server.login(username, password)

            handoff_started = True
            refused = server.send_message(msg)
            if refused:
                total_recipients = len(getaddresses(msg.get_all("To", []) + msg.get_all("Cc", [])))
                raise EmailDeliveryError(
                    f"SMTP server refused recipient(s): {', '.join(refused.keys())}",
                    uncertain=len(refused) < total_recipients,
                    details={"refused_recipients": list(refused.keys())},
                )
            handoff_succeeded = True
        except EmailDeliveryError:
            raise
        except smtplib.SMTPAuthenticationError as exc:
            raise EmailDeliveryError(
                "SMTP authentication failed; check SMTP_USERNAME and SMTP_PASSWORD",
                uncertain=False,
            ) from exc
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused) as exc:
            raise EmailDeliveryError(
                f"SMTP server rejected message: {exc}",
                uncertain=False,
            ) from exc
        except (TimeoutError, smtplib.SMTPServerDisconnected, OSError) as exc:
            if handoff_started:
                raise EmailDeliveryError(
                    "SMTP connection was interrupted during message handoff; delivery outcome is uncertain. Do not automatically resend without verifying.",
                    uncertain=True,
                ) from exc
            raise EmailDeliveryError(
                f"Unable to connect to SMTP server {host}:{port}: {exc}",
                uncertain=False,
            ) from exc
        except smtplib.SMTPException as exc:
            raise EmailDeliveryError(
                f"SMTP error during dispatch: {exc}",
                uncertain=handoff_started,
            ) from exc
        finally:
            if server is not None:
                try:
                    server.quit()
                except Exception as quit_exc:
                    if handoff_succeeded:
                        logger.warning(
                            "SMTP QUIT failed after message acceptance",
                            error=str(quit_exc),
                        )
                    else:
                        try:
                            server.close()
                        except Exception:
                            pass

    async def send_proposal_email(
        self,
        *,
        proposal: dict[str, Any],
        to_email: str,
        sender_name: str,
        organization_name: str,
        cc: list[str] | None = None,
        subject: str | None = None,
        custom_message: str | None = None,
        reply_to: str | None = None,
        attachment_path: str | Path | None = None,
        allowed_attachment_root: Path | None = None,
        attachments: list[tuple[str | Path, Path | None] | str | Path] | None = None,
    ) -> EmailDispatchResult:
        """Validate, render, and dispatch an approved proposal email."""
        clean_to = validate_email_address(to_email, field_name="to_email")

        raw_cc = cc or []
        if len(raw_cc) > MAX_CC_RECIPIENTS:
            raise EmailValidationError(
                f"Cannot specify more than {MAX_CC_RECIPIENTS} CC recipients"
            )
        clean_cc: list[str] = []
        seen_cc: set[str] = {clean_to.lower()}
        for addr in raw_cc:
            valid_cc = validate_email_address(addr, field_name="cc")
            lowered = valid_cc.lower()
            if lowered not in seen_cc:
                seen_cc.add(lowered)
                clean_cc.append(valid_cc)

        clean_reply_to: str | None = None
        if reply_to:
            clean_reply_to = validate_email_address(reply_to, field_name="reply_to")

        validated_attachments: list[Path] = []
        seen_paths: set[Path] = set()
        candidate_specs: list[tuple[str | Path, Path | None]] = []
        if attachment_path is not None:
            candidate_specs.append((attachment_path, allowed_attachment_root))
        for item in attachments or []:
            if isinstance(item, tuple):
                candidate_specs.append((item[0], item[1]))
            else:
                candidate_specs.append((item, allowed_attachment_root))

        total_attachment_bytes = 0
        for cand_path, cand_root in candidate_specs:
            resolved = validate_attachment_path(cand_path, allowed_root=cand_root)
            if resolved not in seen_paths:
                seen_paths.add(resolved)
                total_attachment_bytes += resolved.stat().st_size
                if total_attachment_bytes > MAX_ATTACHMENT_BYTES:
                    raise EmailValidationError(
                        f"Combined attachments exceed maximum allowed size ({MAX_ATTACHMENT_BYTES // (1024 * 1024)} MB)"
                    )
                validated_attachments.append(resolved)

        attachment_names = [p.name for p in validated_attachments]
        first_attachment_name = attachment_names[0] if attachment_names else None

        clean_sender_name = sanitize_header_text(
            sender_name or "SalesPilot Team",
            field_name="sender_name",
            max_length=120,
        )
        clean_org_name = sanitize_header_text(
            organization_name or "SalesPilot AI",
            field_name="organization_name",
            max_length=120,
        )

        default_subject, plain_body, html_body = render_proposal_email(
            proposal=proposal,
            sender_name=clean_sender_name,
            organization_name=clean_org_name,
            custom_message=custom_message,
            attachment_filename=first_attachment_name,
            attachment_filenames=attachment_names,
        )
        clean_subject = (
            sanitize_header_text(subject, field_name="subject", max_length=200)
            if subject is not None
            else default_subject
        )

        cfg = self._settings
        now_iso = datetime.now(timezone.utc).isoformat()

        if cfg.backend == "mock":
            mock_from = (cfg.from_address or "").strip() or "noreply@salespilot.local"
            try:
                mock_from = validate_email_address(mock_from, field_name="EMAIL_FROM_ADDRESS")
            except EmailValidationError:
                mock_from = "noreply@salespilot.local"
            try:
                mock_from_name = sanitize_header_text(
                    cfg.from_name or clean_org_name,
                    field_name="EMAIL_FROM_NAME",
                    max_length=120,
                )
            except EmailValidationError:
                mock_from_name = clean_org_name
            msg = self._build_message(
                from_address=mock_from,
                from_name=mock_from_name,
                to_email=clean_to,
                cc_list=clean_cc,
                subject=clean_subject,
                plain_body=plain_body,
                html_body=html_body,
                reply_to=clean_reply_to,
                attachments=validated_attachments,
            )
            logger.info(
                "Mock proposal email recorded (not delivered)",
                proposal_id=proposal.get("proposal_id") or proposal.get("id"),
                recipient=clean_to,
                attachment_count=len(validated_attachments),
            )
            return EmailDispatchResult(
                status="mocked",
                provider="mock",
                mock=True,
                smtp_accepted=False,
                inbox_delivery_confirmed=False,
                message_id=str(msg["Message-ID"]),
                recipient=clean_to,
                cc=clean_cc,
                subject=clean_subject,
                attachment_filename=first_attachment_name,
                attachment_filenames=attachment_names,
                sent_at=now_iso,
                detail="Mock mode active (EMAIL_BACKEND=mock): email payload validated and simulated, not delivered to any inbox.",
            )

        from_address, from_name = validate_smtp_config(cfg)
        msg = self._build_message(
            from_address=from_address,
            from_name=from_name,
            to_email=clean_to,
            cc_list=clean_cc,
            subject=clean_subject,
            plain_body=plain_body,
            html_body=html_body,
            reply_to=clean_reply_to,
            attachments=validated_attachments,
        )

        logger.info(
            "Dispatching proposal email via SMTP",
            proposal_id=proposal.get("proposal_id") or proposal.get("id"),
            smtp_host=cfg.smtp_host.strip(),
            smtp_port=cfg.smtp_port,
            recipient=clean_to,
            attachment_count=len(validated_attachments),
        )
        await asyncio.to_thread(self._send_via_smtp_sync, msg, cfg)

        return EmailDispatchResult(
            status="accepted_by_smtp",
            provider="smtp",
            mock=False,
            smtp_accepted=True,
            inbox_delivery_confirmed=False,
            message_id=str(msg["Message-ID"]),
            recipient=clean_to,
            cc=clean_cc,
            subject=clean_subject,
            attachment_filename=first_attachment_name,
            attachment_filenames=attachment_names,
            sent_at=now_iso,
            detail="Accepted by SMTP server for relay. Final inbox delivery is asynchronous and unconfirmed.",
        )
