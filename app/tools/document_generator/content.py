"""Narrative content generation using Jinja2 templates, optional structured LLM prose, and strict sanitization."""

from __future__ import annotations

import re

from jinja2 import BaseLoader, Environment

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.tools.document_generator.schemas import (
    DocumentROISummary,
    GeneratedNarrative,
    PricingBreakdown,
    ProposalInput,
)

logger = get_logger(__name__)

_FORBIDDEN_INTERNAL_RE = re.compile(
    r"\b(langgraph|chromadb|litellm|fastapi|pydantic|sqlite|pgvector|openai|gemini|groq|"
    r"supervisor\s*agent|qualification\s*agent|proposal\s*agent|sales\s*intelligence\s*agent|"
    r"traceback|stack\s*trace|api_key|secret_key|stategraph)\b",
    re.IGNORECASE,
)
_BANNED_CLAIMS_RE = re.compile(
    r"\b(best\s+in\s+(?:the\s+)?market|100%\s+accuracy|world'?s\s+best|#1\s+platform|zero\s+errors\s+ever)\b",
    re.IGNORECASE,
)
_PLACEHOLDER_RE = re.compile(
    r"(\{\{.*?\}\}|\bTBD\b|\bLorem\s+ipsum\b|\bnull\b|\bNone\b)", re.IGNORECASE
)
_MARKDOWN_SYMBOLS_RE = re.compile(r"(\*\*|__|##+|```|`)")
_REPO_PATH_RE = re.compile(r"\b(?:app|tests|frontend|data)/[A-Za-z0-9_./-]+\b")

_JINJA_ENV = Environment(
    loader=BaseLoader(), autoescape=False, trim_blocks=True, lstrip_blocks=True
)

_EXEC_PROBLEM_TMPL = _JINJA_ENV.from_string(
    "{{ client_name }} operates in the {{ industry }} sector with {{ size }}, where commercial teams face "
    "critical bottlenecks: {{ pain_one }}; and {{ pain_two }}. These delays slow response cycles and limit "
    "predictable revenue execution for {{ contact_name }} ({{ contact_role }})."
)

_EXEC_SOLUTION_TMPL = _JINJA_ENV.from_string(
    "{{ vendor_name }} proposes a {{ timeline_weeks }}-week governed deployment tailored for {{ client_name }}, "
    "combining {{ module_names }} into one auditable commercial workflow. All pricing, discounts, taxes, and "
    "business-case projections are enforced deterministically so every client submission remains accurate."
)

_EXEC_CTA_TMPL = _JINJA_ENV.from_string(
    "Confirm scope and commercial schedule with {{ prepared_by }} ({{ prepared_by_email }}) by {{ valid_until }} "
    "to initiate Week 1 onboarding for {{ client_name }}."
)

_INDUSTRY_CONTEXT_TMPL = _JINJA_ENV.from_string(
    "Organizations across {{ industry }} must balance rapid deal turnaround with strict commercial governance and "
    "auditability. For {{ client_name }} ({{ size }}), standardizing how field teams capture buyer needs, "
    "assemble compliant proposals, and validate commercial margins directly impacts win rates and operating cost."
)

_NEEDS_NARRATIVE_TMPL = _JINJA_ENV.from_string(
    "Each operational pain point identified with {{ client_name }} has been mapped to a traceable requirement "
    "(R1 through R{{ req_count }}) so every proposed capability is directly accountable to measurable business outcomes."
)

_SOLUTION_OVERVIEW_TMPL = _JINJA_ENV.from_string(
    "The proposed architecture for {{ client_name }} unifies CRM deal context, verified compliance and case-study "
    "knowledge, and deterministic commercial calculators across {{ module_count }} integrated modules over an "
    "{{ timeline_weeks }}-week rollout led by a dedicated {{ team_count }}-role delivery team."
)


def sanitize_prose(text: str, *, max_words: int | None = None, client_name: str = "") -> str:
    """Strip markdown artifacts, internal architecture terms, banned claims, and enforce word bounds."""
    cleaned = str(text or "")
    cleaned = _MARKDOWN_SYMBOLS_RE.sub("", cleaned)
    cleaned = _REPO_PATH_RE.sub("enterprise module", cleaned)
    cleaned = _FORBIDDEN_INTERNAL_RE.sub("enterprise automation", cleaned)
    cleaned = _BANNED_CLAIMS_RE.sub("verified enterprise capability", cleaned)
    cleaned = _PLACEHOLDER_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    # Ensure paragraph does not exceed ~85 words / max_words
    limit = max_words or 90
    words = cleaned.split()
    if len(words) > limit:
        truncated = " ".join(words[:limit]).rstrip(",;:")
        if not truncated.endswith((".", "!", "?")):
            truncated += "."
        cleaned = truncated
    if client_name and cleaned.lower().startswith("the client"):
        cleaned = client_name + cleaned[len("the client") :]
    return cleaned


def _reframe_competitor_notes(notes: list[str], client_name: str) -> list[dict[str, str]]:
    """Turn competitor notes into positive differentiator statements without naming competitors."""
    strengths: list[dict[str, str]] = []
    for idx, raw in enumerate(notes[:2], start=1):
        # Strip any leading "Unlike <Competitor>," or capitalized competitor tokens before "lack/cannot/do not"
        text = sanitize_prose(raw, max_words=45)
        text = re.sub(
            r"^(?:unlike|compared\s+to|versus)\s+[A-Z][A-Za-z0-9 &.-]+,?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        # Remove proper-noun prefixes before "lack" / "cannot" / "do not"
        if any(verb in text.lower() for verb in ("lack", "cannot", "do not", "fail", "miss")):
            strengths.append(
                {
                    "title": f"Built-In Commercial Governance ({idx})",
                    "detail": (
                        f"Delivers end-to-end deterministic pricing, tax validation, and traceable requirement "
                        f"coverage tailored to {client_name}, eliminating manual spreadsheet reconciliation."
                    ),
                }
            )
        else:
            strengths.append(
                {
                    "title": f"Enterprise Advantage ({idx})",
                    "detail": text if text.endswith(".") else f"{text}.",
                }
            )
    return strengths


def build_deterministic_narrative(
    proposal: ProposalInput,
    pricing: PricingBreakdown,
    roi: DocumentROISummary,
    valid_until_str: str,
) -> GeneratedNarrative:
    """Render deterministic Jinja2 narrative sections respecting strict word limits and exclusions."""
    client = proposal.client
    reqs = proposal.normalized_requirements
    modules = proposal.selected_solution.modules
    pain_one = client.pain_points[0]
    pain_two = client.pain_points[1] if len(client.pain_points) > 1 else client.goals[0]
    module_names = ", ".join(m.name for m in modules)

    exec_problem = sanitize_prose(
        _EXEC_PROBLEM_TMPL.render(
            client_name=client.name,
            industry=client.industry,
            size=client.size,
            pain_one=pain_one,
            pain_two=pain_two,
            contact_name=client.contact_name,
            contact_role=client.contact_role,
        ),
        max_words=75,
    )

    exec_solution = sanitize_prose(
        _EXEC_SOLUTION_TMPL.render(
            vendor_name=proposal.company_name,
            timeline_weeks=proposal.selected_solution.timeline_weeks,
            client_name=client.name,
            module_names=module_names,
        ),
        max_words=65,
    )

    outcomes = [
        sanitize_prose(
            f"Projected annual operational savings of {roi.expected_annual_savings_formatted} "
            f"(36-month net benefit of {roi.benefit_36m_net_formatted}, verified financial model).",
            max_words=25,
        ),
        sanitize_prose(
            f"Investment payback achieved in {roi.payback_display} with {roi.roi_percentage}% modeled ROI "
            f"over {roi.period_months} months.",
            max_words=25,
        ),
        sanitize_prose(
            f"100% coverage of requirements R1 through R{len(reqs)} delivered in "
            f"{proposal.selected_solution.timeline_weeks} weeks with full audit governance.",
            max_words=25,
        ),
    ]

    exec_cta = sanitize_prose(
        _EXEC_CTA_TMPL.render(
            prepared_by=proposal.prepared_by,
            prepared_by_email=proposal.prepared_by_email,
            valid_until=valid_until_str,
            client_name=client.name,
        ),
        max_words=40,
    )

    industry_ctx = sanitize_prose(
        _INDUSTRY_CONTEXT_TMPL.render(
            industry=client.industry,
            client_name=client.name,
            size=client.size,
        ),
        max_words=70,
    )

    needs_narr = sanitize_prose(
        _NEEDS_NARRATIVE_TMPL.render(
            client_name=client.name,
            req_count=len(reqs),
        ),
        max_words=55,
    )

    sol_overview = sanitize_prose(
        proposal.selected_solution.overview
        or _SOLUTION_OVERVIEW_TMPL.render(
            client_name=client.name,
            module_count=len(modules),
            timeline_weeks=proposal.selected_solution.timeline_weeks,
            team_count=len(proposal.selected_solution.team),
        ),
        max_words=80,
    )

    journey_steps = [
        {
            "step": "1. Capture Deal Context",
            "owner": "Account Executive",
            "detail": f"{client.name} sales reps select an opportunity or upload RFP documents into the workspace.",
        },
        {
            "step": "2. Validate Requirements",
            "owner": "Solutions Consultant",
            "detail": f"Account challenges are mapped directly to requirements R1–R{len(reqs)} and discovery gaps.",
        },
        {
            "step": "3. Retrieve Grounded Evidence",
            "owner": "Deal Desk & Knowledge Lead",
            "detail": f"Approved {client.industry} case studies, SLA terms, and compliance briefs are cited automatically.",
        },
        {
            "step": "4. Compute Commercials & ROI",
            "owner": "Finance & Pricing Ops",
            "detail": f"Deterministic calculators compute {pricing.currency} line totals, GST, and 36-month ROI.",
        },
        {
            "step": "5. Executive Approval Gate",
            "owner": f"{client.contact_role} / VP Sales",
            "detail": "Commercial and finance reviewers verify pricing, discount rules, and delivery milestones.",
        },
        {
            "step": "6. Export & Client Dispatch",
            "owner": proposal.prepared_by,
            "detail": f"Approved DOCX, PDF, and presentation deliverables are issued to {client.contact_name}.",
        },
    ]

    why_us = [
        {
            "title": f"Purpose-Built for {client.industry}",
            "detail": sanitize_prose(
                f"Directly resolves {client.name}'s bottleneck ({pain_one}) by uniting CRM context with "
                "verified knowledge citations.",
                max_words=45,
            ),
        },
        {
            "title": "Deterministic Commercial & Tax Integrity",
            "detail": sanitize_prose(
                f"Every subtotal, discount, GST line ({pricing.gst_percent:.0f}%), and ROI projection is "
                "computed by auditable code rather than generative estimation.",
                max_words=45,
            ),
        },
        {
            "title": "Predictable Time-to-Value",
            "detail": sanitize_prose(
                f"Structured {proposal.selected_solution.timeline_weeks}-week phased rollout delivers "
                f"measurable payback within {roi.payback_display}.",
                max_words=45,
            ),
        },
    ]
    extra_from_notes = _reframe_competitor_notes(proposal.competitor_notes, client.name)
    if extra_from_notes:
        why_us.append(extra_from_notes[0])
    else:
        why_us.append(
            {
                "title": "Executive Governance & Audit Trail",
                "detail": sanitize_prose(
                    f"Built-in role-based approvals and correlation audit logs protect {client.name}'s "
                    "margins across every regional sales team.",
                    max_words=45,
                ),
            }
        )

    return GeneratedNarrative(
        document_title=sanitize_prose(
            f"Enterprise Revenue Automation Proposal for {client.name}",
            max_words=18,
        ),
        exec_problem_summary=exec_problem,
        exec_solution_summary=exec_solution,
        exec_headline_outcomes=outcomes,
        exec_call_to_action=exec_cta,
        industry_context=industry_ctx,
        needs_narrative=needs_narr,
        solution_overview=sol_overview,
        user_journey_steps=journey_steps,
        why_us_points=why_us[:4],
    )


async def generate_narrative(
    proposal: ProposalInput,
    pricing: PricingBreakdown,
    roi: DocumentROISummary,
    valid_until_str: str,
    *,
    use_llm: bool = True,
) -> GeneratedNarrative:
    """
    Generate narrative sections. Falls back deterministically to Jinja2 templates
    when offline or when no valid LLM key is configured. Never lets LLM compute numbers.
    """
    base = build_deterministic_narrative(proposal, pricing, roi, valid_until_str)
    if not use_llm:
        return base

    settings = get_settings()
    if not settings.llm.has_valid_google_key and not settings.llm.has_valid_groq_key:
        return base

    try:
        from pydantic import BaseModel, Field as PydField
        from app.llm.service import create_llm_service

        class _LLMNarrativePatch(BaseModel):
            exec_problem_summary: str = PydField(..., max_length=500)
            exec_solution_summary: str = PydField(..., max_length=450)
            industry_context: str = PydField(..., max_length=550)
            solution_overview: str = PydField(..., max_length=650)

        llm = create_llm_service(agent_name="document_generator")
        prompt = (
            f"Write concise executive B2B proposal narrative for client '{proposal.client.name}' "
            f"in industry '{proposal.client.industry}'. Pain points: {proposal.client.pain_points}. "
            f"Goals: {proposal.client.goals}. Modules: {[m.name for m in proposal.selected_solution.modules]}. "
            "Rules: Do NOT compute or invent any prices, totals, ROI numbers, or dates. "
            "Do NOT mention AI model names, LangGraph, ChromaDB, prompts, agents, or any competitors. "
            "Keep each field under 65 words, plain prose with no markdown symbols."
        )
        patch = await llm.structured_generate(
            messages=[{"role": "user", "content": prompt}],
            output_schema=_LLMNarrativePatch,
            system_prompt="You are a senior B2B proposal writer producing crisp, factual executive prose.",
        )
        return GeneratedNarrative(
            document_title=base.document_title,
            exec_problem_summary=sanitize_prose(patch.exec_problem_summary, max_words=75)
            or base.exec_problem_summary,
            exec_solution_summary=sanitize_prose(patch.exec_solution_summary, max_words=65)
            or base.exec_solution_summary,
            exec_headline_outcomes=base.exec_headline_outcomes,
            exec_call_to_action=base.exec_call_to_action,
            industry_context=sanitize_prose(patch.industry_context, max_words=75)
            or base.industry_context,
            needs_narrative=base.needs_narrative,
            solution_overview=sanitize_prose(patch.solution_overview, max_words=85)
            or base.solution_overview,
            user_journey_steps=base.user_journey_steps,
            why_us_points=base.why_us_points,
        )
    except Exception as exc:
        logger.info(
            "Using deterministic Jinja2 narrative fallback for proposal document", reason=str(exc)
        )
        return base
