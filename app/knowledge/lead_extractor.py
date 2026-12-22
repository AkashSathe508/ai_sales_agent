"""Extract company & BANT lead metadata from uploaded Knowledge Base documents and sync to CRM."""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.database.api_store import get_session_factory
from app.database.models.orm_models import Lead
from app.observability.logging import get_logger

logger = get_logger(__name__)

_CORP_SUFFIXES = {
    "inc",
    "incorporated",
    "ltd",
    "limited",
    "llc",
    "llp",
    "corp",
    "corporation",
    "company",
    "co",
    "plc",
    "gmbh",
    "sa",
    "systems",
    "diagnostics",
    "commerce",
    "technologies",
    "technology",
    "solutions",
    "group",
}

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_REVENUE_RE = re.compile(r"\$?\s*([\d,]+(?:\.\d+)?)\s*([kmb])?\b", re.IGNORECASE)


def _normalize_company_key(name: str) -> str:
    tokens = [t for t in re.findall(r"[a-z0-9]+", (name or "").lower()) if t]
    trimmed = [t for t in tokens if t not in _CORP_SUFFIXES]
    key_tokens = trimmed or tokens
    return "".join(key_tokens)


def _clean_value(raw: str | None, max_len: int | None = None) -> str | None:
    if not raw:
        return None
    cleaned = re.sub(r"\*\*|`", "", str(raw)).strip()
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—:")
    if not cleaned:
        return None
    if max_len is not None and len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3].rstrip() + "..."
    return cleaned


def _parse_revenue(raw: str | None) -> float | None:
    if not raw:
        return None
    m = _REVENUE_RE.search(str(raw))
    if not m:
        return None
    try:
        val = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    suffix = (m.group(2) or "").lower()
    if suffix == "k":
        val *= 1_000
    elif suffix == "m":
        val *= 1_000_000
    elif suffix == "b":
        val *= 1_000_000_000
    return val if val > 0 else None


def _split_contact(raw: str | None) -> tuple[str | None, str | None]:
    cleaned = _clean_value(raw)
    if not cleaned:
        return None, None
    for sep in (",", "—", "–", " - "):
        if sep in cleaned:
            name_part, title_part = cleaned.split(sep, 1)
            return _clean_value(name_part, 256), _clean_value(title_part, 256)
    return _clean_value(cleaned, 256), None


@dataclass
class ExtractedLeadProfile:
    company_name: str | None = None
    explicit_company: bool = False
    industry: str | None = None
    company_size: str | None = None
    annual_revenue: float | None = None
    contact_name: str | None = None
    contact_email: str | None = None
    contact_title: str | None = None
    pain_points: list[str] = field(default_factory=list)
    budget_range: str | None = None
    timeline: str | None = None
    current_solution: str | None = None
    score: int | None = None
    extra_metadata: dict[str, Any] = field(default_factory=dict)


def _extract_from_json(text: str) -> ExtractedLeadProfile | None:
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict):
        return None

    company = _clean_value(
        data.get("company_name") or data.get("company") or data.get("organization"),
        256,
    )
    contact_name = _clean_value(data.get("contact_name") or data.get("contact"), 256)
    contact_title = _clean_value(data.get("contact_title") or data.get("title"), 256)
    if contact_name and not contact_title and "," in contact_name:
        contact_name, contact_title = _split_contact(contact_name)

    pain_raw = data.get("pain_points") or data.get("challenges") or []
    pain_points: list[str] = []
    if isinstance(pain_raw, list):
        for item in pain_raw:
            cleaned = _clean_value(str(item), 300)
            if cleaned:
                pain_points.append(cleaned)

    rev_raw = data.get("annual_revenue") or data.get("revenue")
    annual_revenue: float | None = None
    if isinstance(rev_raw, (int, float)) and rev_raw > 0:
        annual_revenue = float(rev_raw)
    elif isinstance(rev_raw, str):
        annual_revenue = _parse_revenue(rev_raw)

    score_val = data.get("score")
    parsed_score = int(score_val) if isinstance(score_val, (int, float)) else None

    extra: dict[str, Any] = {}
    if data.get("requested_seats") is not None:
        extra["requested_seats"] = data.get("requested_seats")
    if isinstance(data.get("top_objections"), list) and data["top_objections"]:
        extra["top_objections"] = [str(x) for x in data["top_objections"][:10]]

    return ExtractedLeadProfile(
        company_name=company,
        explicit_company=bool(company),
        industry=_clean_value(data.get("industry") or data.get("sector"), 128),
        company_size=_clean_value(data.get("company_size") or data.get("employees"), 64),
        annual_revenue=annual_revenue,
        contact_name=contact_name,
        contact_email=_clean_value(data.get("contact_email") or data.get("email"), 256),
        contact_title=contact_title,
        pain_points=pain_points[:10],
        budget_range=_clean_value(data.get("budget_range") or data.get("budget"), 128),
        timeline=_clean_value(data.get("timeline"), 128),
        current_solution=_clean_value(data.get("current_solution"), 500),
        score=parsed_score,
        extra_metadata=extra,
    )


def _extract_kv_pairs(text: str) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # Strip leading markdown list marker (-, *, •)
        line = re.sub(r"^[-*•]\s+", "", line)
        # Match "**Key**: Value" or "Key: Value"
        m = re.match(r"^(?:\*\*)?([A-Za-z][A-Za-z0-9 /&_-]{1,40})(?:\*\*)?\s*:\s*(.+)$", line)
        if m:
            key = re.sub(r"\s+", " ", m.group(1).strip().lower())
            val = m.group(2).strip()
            if key not in pairs and val:
                pairs[key] = val
    return pairs


def _extract_challenges_section(text: str) -> list[str]:
    lines = text.splitlines()
    in_section = False
    items: list[str] = []
    for raw_line in lines:
        stripped = raw_line.strip()
        if re.match(
            r"^#{1,4}\s*(?:primary\s+challenges|key\s+challenges|challenges|pain\s+points|business\s+challenges)\b",
            stripped,
            re.IGNORECASE,
        ) or re.match(
            r"^(?:primary\s+challenges|key\s+challenges|pain\s+points)\s*:?$",
            stripped,
            re.IGNORECASE,
        ):
            in_section = True
            continue
        if in_section:
            if stripped.startswith("#"):
                break
            if not stripped:
                if items:
                    continue
                continue
            m_item = re.match(r"^(?:\d+[.)]|[-*•])\s+(.+)$", stripped)
            if m_item:
                cleaned = _clean_value(m_item.group(1), 300)
                if cleaned:
                    items.append(cleaned)
            elif len(items) > 0:
                # Non-list text ended the section
                break
    return items[:10]


def extract_lead_profile(
    *,
    filename: str,
    text: str,
    folder_name: str,
) -> ExtractedLeadProfile:
    """Extract company and BANT details deterministically from document text."""
    ext = Path(filename).suffix.lower()
    if ext == ".json":
        json_profile = _extract_from_json(text)
        if json_profile is not None:
            if not json_profile.company_name and folder_name.lower() != "general":
                json_profile.company_name = _clean_value(folder_name, 256)
            return json_profile

    pairs = _extract_kv_pairs(text)
    company = _clean_value(
        pairs.get("company name")
        or pairs.get("account name")
        or pairs.get("client name")
        or pairs.get("organization")
        or pairs.get("company"),
        256,
    )
    explicit_company = bool(company)
    if not company and folder_name.lower() != "general":
        company = _clean_value(folder_name, 256)

    industry = _clean_value(
        pairs.get("industry") or pairs.get("sector") or pairs.get("vertical"),
        128,
    )
    company_size = _clean_value(
        pairs.get("company size")
        or pairs.get("employees")
        or pairs.get("headcount")
        or pairs.get("team size"),
        64,
    )
    annual_revenue = _parse_revenue(
        pairs.get("annual revenue") or pairs.get("revenue") or pairs.get("arr")
    )

    raw_contact = (
        pairs.get("contact name")
        or pairs.get("primary contact")
        or pairs.get("contact")
        or pairs.get("executive sponsor")
        or pairs.get("decision maker")
    )
    contact_name, inferred_title = _split_contact(raw_contact)
    contact_title = (
        _clean_value(
            pairs.get("contact title") or pairs.get("title") or pairs.get("role"),
            256,
        )
        or inferred_title
    )

    contact_email = _clean_value(
        pairs.get("contact email") or pairs.get("email"),
        256,
    )
    if contact_email:
        m_email = _EMAIL_RE.search(contact_email)
        contact_email = m_email.group(0) if m_email else None
    elif explicit_company:
        m_email = _EMAIL_RE.search(text)
        if m_email:
            contact_email = m_email.group(0)[:256]

    budget_range = _clean_value(
        pairs.get("target budget range") or pairs.get("budget range") or pairs.get("budget"),
        128,
    )
    timeline = _clean_value(
        pairs.get("target timeline") or pairs.get("rollout timeline") or pairs.get("timeline"),
        128,
    )
    current_solution = _clean_value(
        pairs.get("current solution")
        or pairs.get("existing solution")
        or pairs.get("existing stack"),
        500,
    )
    pain_points = _extract_challenges_section(text)

    return ExtractedLeadProfile(
        company_name=company,
        explicit_company=explicit_company,
        industry=industry,
        company_size=company_size,
        annual_revenue=annual_revenue,
        contact_name=contact_name,
        contact_email=contact_email,
        contact_title=contact_title,
        pain_points=pain_points,
        budget_range=budget_range,
        timeline=timeline,
        current_solution=current_solution,
    )


def _compute_initial_score(
    *,
    industry: str | None,
    contact_name: str | None,
    contact_email: str | None,
    budget_range: str | None,
    timeline: str | None,
    pain_points: list[str],
    annual_revenue: float | None,
) -> int:
    score = 50
    if industry:
        score += 5
    if contact_name or contact_email:
        score += 10
    if budget_range:
        score += 10
    if timeline:
        score += 10
    if pain_points:
        score += 10
    if annual_revenue:
        score += 5
    return min(95, score)


def sync_lead_from_document(
    *,
    organization_id: str,
    folder_name: str,
    filename: str,
    text: str,
    doc_id: str,
) -> dict[str, Any] | None:
    """
    Extract company/BANT details from an uploaded document and upsert a tenant-scoped Lead.

    - For files inside a named folder (not 'General'), always creates/updates a Lead for that company.
    - For files in 'General', creates/updates a Lead only when an explicit company_name is extracted.
    """
    profile = extract_lead_profile(filename=filename, text=text, folder_name=folder_name)
    is_general = folder_name.strip().lower() == "general"

    if not profile.company_name:
        return None
    if is_general and not profile.explicit_company:
        return None

    target_key = _normalize_company_key(profile.company_name)
    folder_key = _normalize_company_key(folder_name) if not is_general else ""

    factory = get_session_factory()
    with factory.begin() as session:
        existing_leads = session.scalars(
            select(Lead).where(Lead.organization_id == organization_id)
        ).all()

        matched: Lead | None = None
        for candidate in existing_leads:
            meta = dict(candidate.meta_data or {})
            cand_folder = str(meta.get("knowledge_folder") or "").strip().lower()
            if not is_general and cand_folder and cand_folder == folder_name.strip().lower():
                matched = candidate
                break
            cand_key = _normalize_company_key(candidate.company_name)
            if cand_key and (cand_key == target_key or (folder_key and cand_key == folder_key)):
                matched = candidate
                break

        if matched is None:
            meta: dict[str, Any] = {
                "source": "Knowledge Base",
                "knowledge_documents": [{"doc_id": doc_id, "filename": filename}],
                "auto_score": True,
            }
            if not is_general:
                meta["knowledge_folder"] = folder_name
            meta.update(profile.extra_metadata)

            score = profile.score
            if score is None:
                score = _compute_initial_score(
                    industry=profile.industry,
                    contact_name=profile.contact_name,
                    contact_email=profile.contact_email,
                    budget_range=profile.budget_range,
                    timeline=profile.timeline,
                    pain_points=profile.pain_points,
                    annual_revenue=profile.annual_revenue,
                )

            lead = Lead(
                id=f"LEAD-{uuid.uuid4().hex[:6].upper()}",
                organization_id=organization_id,
                company_name=profile.company_name,
                industry=profile.industry,
                company_size=profile.company_size,
                annual_revenue=profile.annual_revenue,
                contact_name=profile.contact_name,
                contact_email=profile.contact_email,
                contact_title=profile.contact_title,
                pain_points=profile.pain_points,
                budget_range=profile.budget_range,
                timeline=profile.timeline,
                current_solution=profile.current_solution,
                status="new",
                score=score,
                meta_data=meta,
            )
            session.add(lead)
            session.flush()
            logger.info(
                "Created CRM lead from knowledge document",
                lead_id=lead.id,
                company_name=lead.company_name,
                folder=folder_name,
                filename=filename,
            )
            return {"lead_id": lead.id, "company_name": lead.company_name, "created": True}

        # Merge enriched details into the existing Lead; structured JSON values refine prose-extracted ones
        prefer_structured = Path(filename).suffix.lower() == ".json"
        if profile.explicit_company and (
            matched.company_name.strip().lower() == folder_name.strip().lower()
            or len(profile.company_name) > len(matched.company_name)
        ):
            matched.company_name = profile.company_name

        if profile.industry and (prefer_structured or not matched.industry):
            matched.industry = profile.industry
        if profile.company_size and (prefer_structured or not matched.company_size):
            matched.company_size = profile.company_size
        if profile.annual_revenue and (prefer_structured or not matched.annual_revenue):
            matched.annual_revenue = profile.annual_revenue
        if profile.contact_name and (prefer_structured or not matched.contact_name):
            matched.contact_name = profile.contact_name
        if profile.contact_email and (prefer_structured or not matched.contact_email):
            matched.contact_email = profile.contact_email
        if profile.contact_title and (prefer_structured or not matched.contact_title):
            matched.contact_title = profile.contact_title
        if profile.budget_range and (prefer_structured or not matched.budget_range):
            matched.budget_range = profile.budget_range
        if profile.timeline and (prefer_structured or not matched.timeline):
            matched.timeline = profile.timeline
        if profile.current_solution and (prefer_structured or not matched.current_solution):
            matched.current_solution = profile.current_solution

        if profile.pain_points:
            existing_pp = list(matched.pain_points or [])
            seen_pp = {p.strip().lower() for p in existing_pp}
            for item in profile.pain_points:
                if item.strip().lower() not in seen_pp:
                    existing_pp.append(item)
                    seen_pp.add(item.strip().lower())
            matched.pain_points = existing_pp[:10]

        meta = dict(matched.meta_data or {})
        if not meta.get("source"):
            meta["source"] = "Knowledge Base"
        if not is_general and not meta.get("knowledge_folder"):
            meta["knowledge_folder"] = folder_name
        docs_list = list(meta.get("knowledge_documents") or [])
        if not any(isinstance(d, dict) and d.get("doc_id") == doc_id for d in docs_list):
            docs_list.append({"doc_id": doc_id, "filename": filename})
        meta["knowledge_documents"] = docs_list
        meta.update(profile.extra_metadata)
        matched.meta_data = meta

        if profile.score is not None:
            matched.score = profile.score
        elif meta.get("auto_score") or matched.score is None:
            matched.score = _compute_initial_score(
                industry=matched.industry,
                contact_name=matched.contact_name,
                contact_email=matched.contact_email,
                budget_range=matched.budget_range,
                timeline=matched.timeline,
                pain_points=list(matched.pain_points or []),
                annual_revenue=matched.annual_revenue,
            )

        session.flush()
        logger.info(
            "Updated CRM lead from knowledge document",
            lead_id=matched.id,
            company_name=matched.company_name,
            folder=folder_name,
            filename=filename,
        )
        return {"lead_id": matched.id, "company_name": matched.company_name, "created": False}
