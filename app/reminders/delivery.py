"""Reminder delivery handlers for In-App Notifications and Email alerts (no pricing leaks)."""
from __future__ import annotations

import asyncio
import html
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from app.config.settings import get_settings
from app.database.api_store import get_session_factory
from app.database.models.orm_models import Organization, User
from app.observability.logging import get_logger
from app.reminders.models import Reminder, ReminderChannel
from app.reminders.repository import ReminderRepository
from app.reminders.service import format_due_local
from app.services.email_service import (
    EmailService,
    sanitize_header_text,
    validate_email_address,
    validate_smtp_config,
)

logger = get_logger(__name__)


class ReminderDelivery:
    """Dispatches in-app notifications and optional reminder emails."""

    def __init__(
        self,
        repo: ReminderRepository | None = None,
        email_service: EmailService | None = None,
    ) -> None:
        self._repo = repo or ReminderRepository()
        self._email_service = email_service

    async def deliver(self, reminder: Reminder) -> None:
        """Create in-app notification and send email if channel requires EMAIL or BOTH."""
        due_local = format_due_local(reminder.due_at, reminder.timezone)
        entity_note = (
            f" ({reminder.related_entity_type}: {reminder.related_entity_id})"
            if reminder.related_entity_type and reminder.related_entity_id
            else ""
        )
        body = (
            f"{reminder.description.strip()} — " if reminder.description else ""
        ) + f"Due: {due_local}{entity_note}"

        # Always create an in-app notification on trigger so notification bell & audit stay consistent
        self._repo.create_notification(
            tenant_id=reminder.tenant_id,
            user_id=reminder.user_id,
            reminder_id=reminder.id,
            title=reminder.title,
            body=body,
            related_entity_type=reminder.related_entity_type,
            related_entity_id=reminder.related_entity_id,
        )

        if reminder.channel in {ReminderChannel.EMAIL.value, ReminderChannel.BOTH.value}:
            await self._send_email_alert(reminder, due_local)

    async def _send_email_alert(self, reminder: Reminder, due_local: str) -> None:
        factory = get_session_factory()
        with factory() as session:
            user = session.get(User, reminder.user_id)
            org = session.get(Organization, reminder.tenant_id)

        if not user or not user.email:
            raise ValueError(f"Reminder owner email not found for user_id={reminder.user_id}")

        recipient = validate_email_address(user.email, field_name="owner_email")
        org_name = sanitize_header_text(
            (org.name if org else None) or "SalesPilot AI",
            field_name="organization_name",
            max_length=120,
        )
        subject = sanitize_header_text(
            f"[Reminder] {reminder.title} — Due {due_local}",
            field_name="subject",
            max_length=200,
        )

        entity_line = (
            f"Related Record: {reminder.related_entity_type} ({reminder.related_entity_id})\n"
            if reminder.related_entity_type and reminder.related_entity_id
            else ""
        )
        plain_body = (
            f"Hello {user.name},\n\n"
            f"This is your scheduled reminder from {org_name}:\n\n"
            f"Task: {reminder.title}\n"
            f"Priority: {reminder.priority}\n"
            f"Due: {due_local}\n"
            f"{entity_line}\n"
            "Open SalesPilot AI to mark this follow-up Done or Snooze it.\n"
        )
        esc = html.escape
        html_body = (
            "<!DOCTYPE html><html><body style=\"font-family:Arial,sans-serif;font-size:14px;color:#1e293b;\">"
            "<div style=\"max-width:560px;margin:0 auto;border:1px solid #e2e8f0;border-radius:10px;padding:20px;\">"
            f"<p>Hello {esc(user.name)},</p>"
            f"<p>Reminder from <strong>{esc(org_name)}</strong>:</p>"
            f"<p style=\"font-size:16px;font-weight:700;color:#312e81;margin:8px 0;\">{esc(reminder.title)}</p>"
            f"<p style=\"margin:4px 0;\"><strong>Priority:</strong> {esc(reminder.priority)}<br/>"
            f"<strong>Due:</strong> {esc(due_local)}</p>"
            + (
                f"<p style=\"margin:4px 0;\"><strong>Related:</strong> {esc(reminder.related_entity_type)} "
                f"({esc(reminder.related_entity_id)})</p>"
                if reminder.related_entity_type and reminder.related_entity_id
                else ""
            )
            + "</div></body></html>"
        )

        cfg = get_settings().email
        svc = self._email_service or EmailService(cfg)
        if cfg.backend == "mock":
            logger.info(
                "Mock reminder email dispatched",
                reminder_id=reminder.id,
                channel=reminder.channel,
            )
            return

        from_address, from_name = validate_smtp_config(cfg)
        msg = EmailMessage()
        msg["Message-ID"] = make_msgid(domain=from_address.split("@", 1)[1])
        msg["From"] = formataddr((from_name, from_address))
        msg["To"] = recipient
        msg["Subject"] = subject
        msg.set_content(plain_body, charset="utf-8")
        msg.add_alternative(html_body, subtype="html", charset="utf-8")
        await asyncio.to_thread(svc._send_via_smtp_sync, msg, cfg)
        logger.info("SMTP reminder email dispatched", reminder_id=reminder.id)
