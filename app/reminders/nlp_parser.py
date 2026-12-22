"""Natural-language reminder parser: LLM/rule extraction + deterministic dateparser UTC & CRM matching."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import dateparser

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.reminders.models import (
    ReminderChannel,
    ReminderEntityType,
    ReminderPriority,
    ReminderSource,
    ReminderType,
)
from app.reminders.schemas import (
    ParsedReminderExtraction,
    ReminderCreate,
    sanitize_reminder_text,
)
from app.services.crm_service import CRMService, get_default_crm_adapter

logger = get_logger(__name__)

_RELATIVE_TIME_RE = re.compile(
    r"\b("
    r"in\s+\d+\s+(?:minute|minutes|min|mins|hour|hours|hr|hrs|day|days|week|weeks|month|months)"
    r"|tomorrow(?:\s+at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)?"
    r"|today(?:\s+at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)?"
    r"|next\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|week|month)"
    r"(?:\s+(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:am|pm)?)?"
    r"|on\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d{4}-\d{2}-\d{2})"
    r"(?:\s+(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:am|pm)?)?"
    r"|at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)"
    r")\b",
    re.IGNORECASE,
)

_LEAD_ID_RE = re.compile(r"\b(LEAD-\d{3,8})\b", re.IGNORECASE)
_CUST_ID_RE = re.compile(r"\b(CUSTOMER-\d{3,8})\b", re.IGNORECASE)
_PROP_ID_RE = re.compile(r"\b(prop_[a-zA-Z0-9_-]{4,})\b", re.IGNORECASE)

_ENTITY_HINT_RE = re.compile(
    r"\b(?:with|for|to|about|regarding)\s+([A-Z][A-Za-z0-9&._-]*(?:\s+[A-Z][A-Za-z0-9&._-]*){0,2})"
)


@dataclass
class ReminderNLPOutcome:
    """Result of parsing & entity resolution before deterministic DB creation."""

    needs_clarification: bool = False
    clarification_question: str | None = None
    clarification_options: list[dict[str, str]] = field(default_factory=list)
    reminder_create: ReminderCreate | None = None
    entity_label: str | None = None


def parse_time_text_to_utc(
    time_text: str | None,
    *,
    tz_name: str = "Asia/Kolkata",
    now_utc: datetime | None = None,
) -> datetime | None:
    """Deterministically resolve natural-language date/time text into UTC."""
    if not time_text or not time_text.strip():
        return None
    tz = ZoneInfo(tz_name or "Asia/Kolkata")
    ref_utc = now_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    ref_local_naive = ref_utc.astimezone(tz).replace(tzinfo=None)

    cleaned = time_text.strip()
    parsed = dateparser.parse(
        cleaned,
        settings={
            "TIMEZONE": tz_name or "Asia/Kolkata",
            "TO_TIMEZONE": "UTC",
            "RETURN_AS_TIMEZONE_AWARE": True,
            "PREFER_DATES_FROM": "future",
            "RELATIVE_BASE": ref_local_naive,
        },
    )
    if parsed is None:
        return None
    utc_dt = parsed.astimezone(timezone.utc)
    if utc_dt <= ref_utc:
        return None
    return utc_dt


def _rule_extract_reminder(query: str) -> ParsedReminderExtraction:
    text = sanitize_reminder_text(query, max_len=400)
    priority = ReminderPriority.MEDIUM
    if re.search(r"\b(urgent|high\s+priority|asap|critical)\b", text, re.IGNORECASE):
        priority = ReminderPriority.HIGH
    elif re.search(r"\blow\s+priority\b", text, re.IGNORECASE):
        priority = ReminderPriority.LOW

    recurrence = None
    if re.search(r"\bevery\s+day\b|\bdaily\b", text, re.IGNORECASE):
        recurrence = "DAILY"
    elif re.search(r"\bevery\s+week\b|\bweekly\b", text, re.IGNORECASE):
        recurrence = "WEEKLY"

    time_match = _RELATIVE_TIME_RE.search(text)
    time_text = time_match.group(1).strip() if time_match else None

    entity_hint = None
    for pat in (_LEAD_ID_RE, _CUST_ID_RE, _PROP_ID_RE):
        em = pat.search(text)
        if em:
            entity_hint = em.group(1)
            break
    if not entity_hint:
        # Look for capitalized entity after preposition (skipping days/months/time words)
        hm = _ENTITY_HINT_RE.search(text)
        if hm:
            cand = hm.group(1).strip()
            if cand.lower() not in {
                "monday",
                "tuesday",
                "wednesday",
                "thursday",
                "friday",
                "saturday",
                "sunday",
                "tomorrow",
                "today",
                "january",
                "february",
                "march",
                "april",
                "may",
                "june",
                "july",
                "august",
                "september",
                "october",
                "november",
                "december",
            }:
                entity_hint = cand

    title_raw = re.sub(
        r"^(?:please\s+)?(?:remind\s+me\s+(?:to\s+)?|set\s+(?:a\s+)?reminder\s+(?:to\s+)?|create\s+(?:a\s+)?reminder\s+(?:to\s+)?)",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()
    if time_text:
        title_raw = title_raw.replace(time_text, "").strip(" ,.-")
    title_raw = re.sub(r"\s+", " ", title_raw).strip()
    if not title_raw:
        title_raw = "Follow-up task"
    if len(title_raw) > 200:
        title_raw = title_raw[:197].rstrip() + "..."
    title_clean = title_raw[0].upper() + title_raw[1:] if len(title_raw) > 1 else title_raw.upper()

    return ParsedReminderExtraction(
        title=title_clean,
        time_text=time_text,
        entity_hint=entity_hint,
        priority=priority,
        recurrence_rule=recurrence,
    )


async def extract_reminder_fields(query: str, *, use_llm: bool = True) -> ParsedReminderExtraction:
    """Extract structured reminder fields via LLM when configured, with deterministic fallback."""
    fallback = _rule_extract_reminder(query)
    if not use_llm:
        return fallback

    settings = get_settings()
    if not settings.llm.has_valid_google_key and not settings.llm.has_valid_groq_key:
        return fallback

    try:
        from app.llm.service import create_llm_service

        llm = create_llm_service(agent_name="reminder_nlp")
        prompt = (
            f"Extract reminder fields from this user message:\n{query}\n\n"
            "Rules:\n"
            "- 'title': short imperative task without the date phrase (max 200 chars)\n"
            "- 'time_text': exact relative/absolute date/time phrase from user message (or null if NO date/time given)\n"
            "- 'entity_hint': company name, lead ID, customer ID, or proposal ID if mentioned (else null)\n"
            "- 'priority': LOW, MEDIUM, or HIGH\n"
            "- 'recurrence_rule': DAILY, WEEKLY, MONTHLY, or null\n"
            "Do NOT invent a date/time if the user did not provide one."
        )
        parsed = await llm.structured_generate(
            messages=[{"role": "user", "content": prompt}],
            output_schema=ParsedReminderExtraction,
            system_prompt="You extract structured reminder parameters strictly from user text.",
        )
        return parsed
    except Exception as exc:
        logger.info("Using deterministic fallback reminder NLP extractor", reason=str(exc))
        return fallback


async def resolve_crm_entity(
    entity_hint: str | None,
    *,
    organization_id: str,
) -> tuple[ReminderEntityType | None, str | None, str | None, list[dict[str, str]]]:
    """
    Resolve an entity hint (e.g., 'Infosys' or 'LEAD-001') against tenant CRM records.
    Returns (entity_type, entity_id, label, ambiguous_matches).
    """
    if not entity_hint or not entity_hint.strip():
        return None, None, None, []

    hint = entity_hint.strip()
    if _PROP_ID_RE.fullmatch(hint):
        return ReminderEntityType.PROPOSAL, hint, hint, []

    crm = CRMService(get_default_crm_adapter())
    leads = await crm.list_leads(organization_id)
    customers = await crm.list_customers(organization_id)

    matches: list[tuple[ReminderEntityType, str, str]] = []
    hint_lower = hint.lower()

    for lead in leads:
        if lead.lead_id.lower() == hint_lower or hint_lower in lead.company_name.lower():
            matches.append(
                (ReminderEntityType.DEAL, lead.lead_id, f"{lead.company_name} ({lead.lead_id})")
            )

    for cust in customers:
        if cust.customer_id.lower() == hint_lower or hint_lower in cust.company_name.lower():
            matches.append(
                (
                    ReminderEntityType.CLIENT,
                    cust.customer_id,
                    f"{cust.company_name} ({cust.customer_id})",
                )
            )

    if len(matches) == 1:
        etype, eid, label = matches[0]
        return etype, eid, label, []

    if len(matches) > 1:
        options = [
            {"entity_type": et.value, "entity_id": eid, "label": lbl}
            for et, eid, lbl in matches[:5]
        ]
        return None, None, None, options

    return None, None, None, []


async def parse_and_resolve_reminder(
    query: str,
    *,
    organization_id: str,
    tz_name: str = "Asia/Kolkata",
    now_utc: datetime | None = None,
    use_llm: bool = True,
) -> ReminderNLPOutcome:
    """Parse chat command into ReminderCreate or return clarification question."""
    extracted = await extract_reminder_fields(query, use_llm=use_llm)

    if not extracted.time_text:
        return ReminderNLPOutcome(
            needs_clarification=True,
            clarification_question=(
                f'When should I remind you to "{extracted.title}"? '
                "(For example: 'in 3 days', 'tomorrow at 10am', or 'next Monday 9am'.)"
            ),
        )

    due_utc = parse_time_text_to_utc(extracted.time_text, tz_name=tz_name, now_utc=now_utc)
    if due_utc is None:
        return ReminderNLPOutcome(
            needs_clarification=True,
            clarification_question=(
                f'I couldn\'t resolve a future date/time from "{extracted.time_text}". '
                "Please specify a clear future date or time (e.g., 'in 2 days at 11am')."
            ),
        )

    etype, eid, label, ambiguous = await resolve_crm_entity(
        extracted.entity_hint, organization_id=organization_id
    )
    if ambiguous:
        choices = ", ".join(opt["label"] for opt in ambiguous)
        return ReminderNLPOutcome(
            needs_clarification=True,
            clarification_question=(
                f'Multiple CRM records matched "{extracted.entity_hint}": {choices}. '
                "Which one should I link this reminder to (reply with its ID)?"
            ),
            clarification_options=ambiguous,
        )

    reminder_create = ReminderCreate(
        title=extracted.title,
        type=ReminderType.MANUAL,
        due_at=due_utc,
        timezone=tz_name,
        priority=extracted.priority,
        channel=ReminderChannel.BOTH,
        recurrence_rule=extracted.recurrence_rule,
        related_entity_type=etype,
        related_entity_id=eid,
        source=ReminderSource.CHAT,
    )
    return ReminderNLPOutcome(
        needs_clarification=False,
        reminder_create=reminder_create,
        entity_label=label,
    )
