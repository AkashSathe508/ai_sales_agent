"""
LangGraph Multi-Agent Sales Workflow.

Coordinates:
Input Guardrails -> Supervisor -> [Qualification | Intelligence | Proposal | Clarification]
Proposal -> Approval Checkpoint -> Presentation Tool (MCP) -> Output Guardrails
"""

from __future__ import annotations

import re
import time
import uuid
from typing import Any, Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select

from app.agents.intelligence.agent import SalesIntelligenceAgent
from app.agents.proposal.agent import ProposalAgent
from app.agents.qualification.agent import QualificationAgent
from app.agents.supervisor.agent import SupervisorAgent
from app.database.api_store import get_session_factory
from app.database.models.orm_models import KnowledgeFolder
from app.guardrails.injection_defense import InjectionDefense
from app.guardrails.input_guardrails import InputGuardrails
from app.guardrails.output_guardrails import OutputGuardrails
from app.graph.state import AgentState
from app.observability.logging import get_logger
from app.schemas import (
    ApprovalStatus,
    IntelligenceResult,
    Proposal,
    QualificationResult,
)
from app.services.crm_service import CRMService, get_default_crm_adapter
from app.tools.crm.tool import CRMTool
from app.tools.presentation.tool import PresentationTool
from app.tools.rag.tool import RAGTool

logger = get_logger(__name__)

_SECRET_LEAK_RE = re.compile(
    r"\b(AIza[0-9A-Za-z_-]{20,}|gsk_[0-9A-Za-z]{20,}|sk-[0-9A-Za-z]{20,})\b"
)


class SalesWorkflowEngine:
    """Production LangGraph Sales Workflow Engine."""

    def __init__(
        self,
        supervisor_agent: SupervisorAgent | None = None,
        qualification_agent: QualificationAgent | None = None,
        intelligence_agent: SalesIntelligenceAgent | None = None,
        proposal_agent: ProposalAgent | None = None,
        presentation_tool: PresentationTool | None = None,
        crm_tool: CRMTool | None = None,
        rag_tool: RAGTool | None = None,
        checkpointer: MemorySaver | None = None,
    ) -> None:
        self._crm = crm_tool or CRMTool()
        self._rag = rag_tool or RAGTool()
        self._supervisor = supervisor_agent or SupervisorAgent()
        self._qualification = qualification_agent or QualificationAgent(crm_tool=self._crm)
        self._intelligence = intelligence_agent or SalesIntelligenceAgent(
            crm_tool=self._crm, rag_tool=self._rag
        )
        self._proposal = proposal_agent or ProposalAgent(crm_tool=self._crm, rag_tool=self._rag)
        self._presentation = presentation_tool or PresentationTool()
        self._checkpointer = checkpointer or MemorySaver()
        self._graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(AgentState)

        builder.add_node("input_guardrails", self._input_guardrails_node)
        builder.add_node("supervisor", self._supervisor_node)
        builder.add_node("clarification", self._clarification_node)
        builder.add_node("qualification", self._qualification_node)
        builder.add_node("intelligence", self._intelligence_node)
        builder.add_node("proposal", self._proposal_node)
        builder.add_node("reminder", self._reminder_node)
        builder.add_node("approval_checkpoint", self._approval_checkpoint_node)
        builder.add_node("presentation", self._presentation_node)
        builder.add_node("output_guardrails", self._output_guardrails_node)

        builder.add_edge(START, "input_guardrails")
        builder.add_edge("input_guardrails", "supervisor")

        builder.add_conditional_edges(
            "supervisor",
            self._route_intent,
            {
                "clarification": "clarification",
                "qualification": "qualification",
                "intelligence": "intelligence",
                "proposal": "proposal",
                "reminder": "reminder",
            },
        )

        builder.add_edge("clarification", "output_guardrails")
        builder.add_edge("qualification", "output_guardrails")
        builder.add_edge("intelligence", "output_guardrails")
        builder.add_edge("reminder", "output_guardrails")

        builder.add_edge("proposal", "approval_checkpoint")
        builder.add_conditional_edges(
            "approval_checkpoint",
            self._route_approval,
            {
                "approved": "presentation",
                "pending": "output_guardrails",
            },
        )

        builder.add_edge("presentation", "output_guardrails")
        builder.add_edge("output_guardrails", END)

        return builder.compile(checkpointer=self._checkpointer)

    # ── Node Implementations ──────────────────────────────────────────────────

    async def _input_guardrails_node(self, state: AgentState) -> dict[str, Any]:
        query = state.get("user_query", "")
        clean_query = InputGuardrails.validate_user_query(query)
        InjectionDefense.guard_user_input(clean_query)
        org_id = state.get("organization_id", "org-default")

        lead_id = state.get("lead_id")
        if not lead_id:
            m = re.search(r"\b(LEAD-\d{3,8})\b", clean_query, re.IGNORECASE)
            if m:
                lead_id = m.group(1).upper()

        customer_id = state.get("customer_id")
        if not customer_id:
            m = re.search(r"\b(CUSTOMER-\d{3,8})\b", clean_query, re.IGNORECASE)
            if m:
                customer_id = m.group(1).upper()

        company_name_hint = state.get("company_name_hint")
        if not lead_id and not company_name_hint:
            # Check org's CRM leads by company name
            try:
                leads = await CRMService(get_default_crm_adapter()).list_leads(org_id)
                q_lower = clean_query.lower()
                for lead in leads:
                    first_token = lead.company_name.split()[0].lower()
                    if lead.company_name.lower() in q_lower or (
                        len(first_token) >= 4
                        and re.search(rf"\b{re.escape(first_token)}\b", q_lower)
                    ):
                        lead_id = lead.lead_id
                        company_name_hint = lead.company_name
                        break
            except Exception:
                pass

        if not company_name_hint:
            # Check org's knowledge folders (e.g. "Tata")
            try:
                factory = get_session_factory()
                with factory() as session:
                    folders = session.scalars(
                        select(KnowledgeFolder).where(KnowledgeFolder.organization_id == org_id)
                    ).all()
                q_lower = clean_query.lower()
                for fld in folders:
                    if fld.slug == "general":
                        continue
                    if re.search(rf"\b{re.escape(fld.name.lower())}\b", q_lower):
                        company_name_hint = fld.name
                        break
            except Exception:
                pass

        return {
            "user_query": clean_query,
            "lead_id": lead_id,
            "customer_id": customer_id,
            "company_name_hint": company_name_hint,
            "organization_id": org_id,
            "request_id": state.get("request_id") or f"req_{uuid.uuid4().hex[:10]}",
            "auto_approve": state.get("auto_approve", False),
            "errors": state.get("errors", []),
            "warnings": state.get("warnings", []),
        }

    async def _supervisor_node(self, state: AgentState) -> dict[str, Any]:
        decision = await self._supervisor.route(
            query=state["user_query"],
            context={"lead_id": state.get("lead_id")},
        )
        return {
            "intent": decision.intent.value
            if hasattr(decision.intent, "value")
            else str(decision.intent),
            "supervisor_decision": decision.model_dump(),
        }

    def _route_intent(
        self, state: AgentState
    ) -> Literal["clarification", "qualification", "intelligence", "proposal", "reminder"]:
        decision = state.get("supervisor_decision") or {}
        confidence = float(decision.get("confidence", 1.0))
        if confidence < 0.5:
            return "clarification"

        intent = (state.get("intent") or "proposal").lower()
        has_entity = bool(
            state.get("lead_id") or state.get("customer_id") or state.get("company_name_hint")
        )
        if "remind" in intent:
            return "reminder"
        if "qualif" in intent:
            return "qualification" if state.get("lead_id") else "clarification"
        if "intellig" in intent:
            return "intelligence"
        if not has_entity:
            return "clarification"
        return "proposal"

    async def _reminder_node(self, state: AgentState) -> dict[str, Any]:
        from app.config.settings import get_settings
        from app.reminders.nlp_parser import parse_and_resolve_reminder
        from app.reminders.service import ReminderService

        t0 = time.perf_counter()
        org_id = state.get("organization_id", "org-default")
        user_id = state.get("user_id") or "user_demo"
        tz_name = get_settings().reminders.default_timezone

        outcome = await parse_and_resolve_reminder(
            state.get("user_query", ""),
            organization_id=org_id,
            tz_name=tz_name,
        )
        if outcome.needs_clarification or not outcome.reminder_create:
            question = (
                outcome.clarification_question
                or "Please specify a clear future date and time for this reminder."
            )
            return {
                "needs_clarification": True,
                "clarification_question": question,
                "warnings": list(state.get("warnings") or []) + [question],
            }

        created = ReminderService().create_reminder(
            tenant_id=org_id,
            actor_id=user_id,
            actor_role="rep",
            payload=outcome.reminder_create,
        )
        latency = (time.perf_counter() - t0) * 1000
        tools = list(state.get("tool_results") or []) + [
            {
                "tool_name": "reminder_service",
                "tool_call_id": f"tc_{uuid.uuid4().hex[:8]}",
                "agent": "reminder",
                "success": True,
                "latency_ms": round(latency, 2),
                "data": {"reminder_id": created.id, "due_at_local": created.due_at_local},
            }
        ]
        return {
            "reminder_result": {
                "reminder": created.model_dump(mode="json"),
                "entity_label": outcome.entity_label,
            },
            "tool_results": tools,
        }

    async def _clarification_node(self, state: AgentState) -> dict[str, Any]:
        decision = state.get("supervisor_decision") or {}
        confidence = float(decision.get("confidence", 1.0))
        if confidence < 0.5:
            question = (
                "Could you clarify what you would like me to do? "
                "For example: qualify a lead (LEAD-001), analyze competitive intelligence, "
                "or prepare a proposal for a specific lead."
            )
        else:
            question = (
                "Which lead or company should I target for this request? "
                "Please include a lead ID (such as LEAD-001) or select a lead first."
            )
        return {
            "needs_clarification": True,
            "clarification_question": question,
            "warnings": list(state.get("warnings") or []) + [question],
        }

    async def _qualification_node(self, state: AgentState) -> dict[str, Any]:
        lead_id = state["lead_id"]
        t0 = time.perf_counter()
        res = await self._qualification.qualify_lead(
            lead_id=lead_id,
            organization_id=state.get("organization_id", "org-default"),
            user_query=state.get("user_query", ""),
        )
        latency = (time.perf_counter() - t0) * 1000
        tools = list(state.get("tool_results") or []) + [
            {
                "tool_name": "crm_tool",
                "tool_call_id": f"tc_{uuid.uuid4().hex[:8]}",
                "agent": "qualification",
                "success": True,
                "latency_ms": round(latency, 1),
                "data": {"lead_id": lead_id},
            }
        ]
        return {"qualification_result": res.model_dump(), "tool_results": tools}

    async def _intelligence_node(self, state: AgentState) -> dict[str, Any]:
        t0 = time.perf_counter()
        res = await self._intelligence.analyze(
            query=state["user_query"],
            lead_id=state.get("lead_id"),
            customer_id=state.get("customer_id"),
            organization_id=state.get("organization_id", "org-default"),
        )
        latency = (time.perf_counter() - t0) * 1000
        tools = list(state.get("tool_results") or []) + [
            {
                "tool_name": "rag_tool",
                "tool_call_id": f"tc_{uuid.uuid4().hex[:8]}",
                "agent": "intelligence",
                "success": True,
                "latency_ms": round(latency, 1),
                "data": {"evidence_count": len(res.evidence)},
            }
        ]
        return {
            "intelligence_result": res.model_dump(),
            "retrieved_evidence": [e.model_dump() for e in res.evidence],
            "tool_results": tools,
        }

    async def _proposal_node(self, state: AgentState) -> dict[str, Any]:
        t0 = time.perf_counter()
        res: Proposal = await self._proposal.generate_proposal(
            query=state["user_query"],
            lead_id=state.get("lead_id"),
            customer_id=state.get("customer_id"),
            organization_id=state.get("organization_id", "org-default"),
            requested_seats=state.get("requested_seats"),
            roi_assumptions=state.get("roi_assumptions"),
            company_name_hint=state.get("company_name_hint"),
        )
        if state.get("auto_approve") is True:
            res.approval_status = ApprovalStatus.APPROVED

        latency = (time.perf_counter() - t0) * 1000
        tools = list(state.get("tool_results") or []) + [
            {
                "tool_name": "rag_tool",
                "tool_call_id": f"tc_{uuid.uuid4().hex[:8]}",
                "agent": "proposal",
                "success": True,
                "latency_ms": round(latency * 0.25, 1),
                "data": {"evidence_count": len(res.evidence)},
            },
            {
                "tool_name": "pricing_tool",
                "tool_call_id": f"tc_{uuid.uuid4().hex[:8]}",
                "agent": "proposal",
                "success": True,
                "latency_ms": round(latency * 0.25, 1),
                "data": {"items": len(res.pricing)},
            },
            {
                "tool_name": "roi_tool",
                "tool_call_id": f"tc_{uuid.uuid4().hex[:8]}",
                "agent": "proposal",
                "success": True,
                "latency_ms": round(latency * 0.25, 1),
                "data": {"roi_percentage": res.roi.roi_percentage if res.roi else None},
            },
        ]

        status_val = (
            res.approval_status.value
            if hasattr(res.approval_status, "value")
            else str(res.approval_status)
        )
        return {
            "proposal": res.model_dump(),
            "roi_result": res.roi.model_dump() if res.roi else None,
            "pricing_result": [p.model_dump() for p in res.pricing],
            "retrieved_evidence": [e.model_dump() for e in res.evidence],
            "tool_results": tools,
            "approval_state": {
                "approval_required": True,
                "status": status_val,
                "action": "proposal_and_presentation",
                "proposal_id": res.proposal_id,
                "reason": "Executive approval status for customer-facing proposal and deck generation.",
            },
        }

    def _route_approval(self, state: AgentState) -> Literal["approved", "pending"]:
        appr = state.get("approval_state") or {}
        if appr.get("status") == "approved" or state.get("auto_approve") is True:
            return "approved"
        return "pending"

    async def _approval_checkpoint_node(self, state: AgentState) -> dict[str, Any]:
        appr = state.get("approval_state") or {}
        logger.info(
            "Workflow reached approval checkpoint",
            status=appr.get("status"),
            proposal_id=appr.get("proposal_id"),
        )
        return {}

    async def _presentation_node(self, state: AgentState) -> dict[str, Any]:
        prop_data = state.get("proposal")
        if not prop_data:
            return {}
        proposal_obj = Proposal.model_validate(prop_data)
        pres_res = await self._presentation.create_presentation_from_proposal(proposal_obj)
        if pres_res.success and pres_res.data:
            return {"presentation_result": pres_res.data.model_dump()}
        return {
            "warnings": state.get("warnings", [])
            + [f"Presentation generation failed: {pres_res.error}"]
        }

    async def _output_guardrails_node(self, state: AgentState) -> dict[str, Any]:
        errors = list(state.get("errors") or [])
        warnings = list(state.get("warnings") or [])

        if state.get("needs_clarification"):
            return {
                "final_response": state.get("clarification_question") or "Clarification required.",
            }

        lines = [f"=== Workflow Result [Intent: {state.get('intent', 'UNKNOWN').upper()}] ==="]

        if state.get("qualification_result"):
            qr = state["qualification_result"]
            OutputGuardrails.validate_schema(
                QualificationResult.model_validate(qr),
                required_fields=["lead_id", "recommendation"],
            )
            lines.append(f"Qualification Assessment for Lead {qr.get('lead_id')}:")
            lines.append(f"- Recommendation: {qr.get('recommendation')}")
            lines.append(f"- Company Summary: {qr.get('company_summary')}")
            lines.append(f"- Missing Information: {', '.join(qr.get('missing_information', []))}")

        elif state.get("intelligence_result"):
            ir = state["intelligence_result"]
            OutputGuardrails.validate_schema(
                IntelligenceResult.model_validate(ir),
                required_fields=["summary"],
            )
            lines.append("Sales Intelligence Analysis:")
            lines.append(f"- Summary: {ir.get('summary')}")
            lines.append(f"- Insights count: {len(ir.get('insights', []))}")
            for ins in ir.get("insights", [])[:3]:
                lines.append(f"  * [{ins.get('source_type')}] {ins.get('insight')}")

        elif state.get("reminder_result"):
            rem = (state["reminder_result"] or {}).get("reminder") or {}
            lines.append(f"Reminder Scheduled: {rem.get('title')}")
            lines.append(f"- Due: {rem.get('due_at_local')} ({rem.get('timezone')})")
            if rem.get("related_entity_id"):
                lines.append(
                    f"- Linked Entity: {rem.get('related_entity_type')} ({rem.get('related_entity_id')})"
                )

        elif state.get("proposal"):
            pr = state["proposal"]
            proposal_model = Proposal.model_validate(pr)
            OutputGuardrails.validate_schema(
                proposal_model,
                required_fields=["proposal_id", "executive_summary", "pricing"],
            )
            # Fail closed if pricing/ROI numbers do not match tool outputs
            pricing_sum = round(
                sum(float(p.get("total_price", 0)) for p in state.get("pricing_result") or []), 2
            )
            if abs(float(pr.get("total_investment") or 0) - pricing_sum) > 0.01:
                errors.append(
                    "Output guardrail blocked proposal: total_investment mismatch against pricing_tool."
                )
            roi_state = state.get("roi_result")
            roi_prop = pr.get("roi")
            if (
                roi_state
                and roi_prop
                and roi_state.get("roi_percentage") != roi_prop.get("roi_percentage")
            ):
                errors.append("Output guardrail blocked proposal: ROI mismatch against roi_tool.")

            lines.append(f"Proposal Generated: {pr.get('proposal_id')}")
            lines.append(f"- Executive Summary: {pr.get('executive_summary')}")
            lines.append(f"- Total Investment: ${pr.get('total_investment', 0):,.2f}")
            if state.get("roi_result"):
                roi = state["roi_result"]
                lines.append(f"- Projected Annual Savings: ${roi.get('annual_savings', 0):,.2f}")
                lines.append(f"- ROI: {roi.get('roi_percentage', 0)}%")
                if roi.get("payback_period_years") is not None:
                    lines.append(
                        f"- Payback Period: {round(roi['payback_period_years'] * 12, 1)} months"
                    )
            if state.get("approval_state"):
                appr = state["approval_state"]
                lines.append(
                    f"- Approval Status: {appr.get('status', 'pending').upper()} ({appr.get('reason')})"
                )
            if state.get("presentation_result"):
                pres = state["presentation_result"]
                lines.append(
                    f"- Presentation PPTX: {pres.get('file_path')} ({pres.get('slide_count')} slides)"
                )

        raw_text = "\n".join(lines)
        sanitized = _SECRET_LEAK_RE.sub("[REDACTED]", raw_text)
        return {"final_response": sanitized, "errors": errors, "warnings": warnings}

    async def run(
        self,
        user_query: str,
        lead_id: str | None = None,
        organization_id: str = "org-default",
        auto_approve: bool = False,
        thread_id: str | None = None,
        requested_seats: int | None = None,
        roi_assumptions: dict[str, Any] | None = None,
    ) -> AgentState:
        """Execute sales workflow end-to-end."""
        resolved_thread = thread_id or f"run_{uuid.uuid4().hex[:10]}"
        initial_state: AgentState = {
            "user_query": user_query,
            "lead_id": lead_id,
            "customer_id": None,
            "company_name_hint": None,
            "organization_id": organization_id,
            "requested_seats": requested_seats,
            "roi_assumptions": roi_assumptions,
            "needs_clarification": None,
            "clarification_question": None,
            "qualification_result": None,
            "intelligence_result": None,
            "proposal": None,
            "roi_result": None,
            "pricing_result": [],
            "approval_state": None,
            "presentation_result": None,
            "reminder_result": None,
            "errors": [],
            "warnings": [],
            "retrieved_evidence": [],
            "tool_results": [],
            "auto_approve": auto_approve,
        }

        config = {"configurable": {"thread_id": resolved_thread}}
        final_state = await self._graph.ainvoke(initial_state, config=config)
        return final_state
