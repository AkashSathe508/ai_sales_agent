"""Durable store for the FastAPI integration layer."""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import get_settings
from app.database.base import Base
from app.database.models.orm_models import (
    ActivityEvent,
    AgentRun,
    ApprovalHistory,
    Customer,
    Deal,
    Interaction,
    KnowledgeChunk,
    KnowledgeDocument,
    KnowledgeFolder,
    Lead,
    Organization,
    PresentationRecord,
    ProposalRecord,
    RefreshToken,
    ToolCallRecord,
    User,
)


_engine = None
_session_factory = None
_db_url = None


def _database_url() -> str:
    raw = os.getenv("API_DATABASE_URL", "").strip() or str(get_settings().database.sqlalchemy_url)
    url = make_url(raw)
    if url.drivername == "sqlite+aiosqlite":
        url = url.set(drivername="sqlite")
    if url.drivername in {"postgresql", "postgresql+psycopg2"}:
        url = url.set(drivername="postgresql+psycopg")
    return str(url)


def get_session_factory() -> sessionmaker[Session]:
    global _engine, _session_factory, _db_url
    url = _database_url()
    if _session_factory is None or url != _db_url:
        parsed = make_url(url)
        if parsed.drivername == "sqlite":
            database = parsed.database or "sales_ai.db"
            if database != ":memory:":
                Path(database).parent.mkdir(parents=True, exist_ok=True)
            _engine = create_engine(url, connect_args={"check_same_thread": False})
        else:
            _engine = create_engine(url, pool_pre_ping=True)
        _session_factory = sessionmaker(_engine, expire_on_commit=False)
        _db_url = url
    # The API persistence subset is portable. The RAG tables remain PostgreSQL only.
    core_tables = [
        Organization.__table__, User.__table__, RefreshToken.__table__,
        Lead.__table__, Customer.__table__, Deal.__table__, Interaction.__table__,
        KnowledgeFolder.__table__, KnowledgeDocument.__table__, KnowledgeChunk.__table__,
        AgentRun.__table__, ProposalRecord.__table__, ApprovalHistory.__table__,
        PresentationRecord.__table__, ActivityEvent.__table__, ToolCallRecord.__table__,
    ]
    Base.metadata.create_all(_engine, tables=core_tables)
    return _session_factory


def _roi_percent(data: dict[str, Any]) -> float | None:
    roi = data.get("roi") or data.get("roi_result")
    if not isinstance(roi, dict):
        return None
    value = roi.get("roi_percentage")
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


class APIStore:
    def save_run(
        self, *, run_id: str, request_id: str, organization_id: str,
        user_id: str, query: str, result: dict[str, Any], latency_ms: float,
    ) -> None:
        factory = get_session_factory()
        run = AgentRun(
            id=run_id,
            request_id=request_id,
            correlation_id=request_id,
            organization_id=organization_id,
            user_id=user_id,
            intent=result.get("intent"),
            status="failed" if result.get("errors") else "completed",
            latency_ms=latency_ms,
            input_query=query,
            result=result,
            errors=result.get("errors") or [],
            completed_at=datetime.now(timezone.utc),
        )
        with factory.begin() as session:
            session.merge(run)
            for item in result.get("tool_results") or []:
                item = item if isinstance(item, dict) else {}
                tool_id = str(item.get("tool_call_id") or f"{run_id}:{len(session.new)}")
                session.merge(ToolCallRecord(
                    id=tool_id,
                    agent_run_id=run_id,
                    organization_id=organization_id,
                    correlation_id=request_id,
                    agent=item.get("agent") or result.get("intent"),
                    entity_id=result.get("lead_id") or result.get("customer_id"),
                    tool_name=item.get("tool_name") or "unknown",
                    status="success" if item.get("success") else "error",
                    latency_ms=item.get("latency_ms"),
                    input_data=item.get("input_data"),
                    output_data=item.get("data"),
                    error=item.get("error"),
                ))
            session.merge(ActivityEvent(
                id=f"activity:{run_id}", organization_id=organization_id,
                agent_run_id=run_id, correlation_id=request_id,
                agent=result.get("intent") or "supervisor",
                action=f"Agent run: {query[:400]}",
                entity_id=result.get("lead_id") or result.get("customer_id"),
                status="error" if result.get("errors") else "success",
                latency_ms=latency_ms,
            ))
            for index, item in enumerate(result.get("tool_results") or []):
                if not isinstance(item, dict):
                    continue
                session.merge(ActivityEvent(
                    id=f"activity:{run_id}:tool:{index}",
                    organization_id=organization_id, agent_run_id=run_id,
                    correlation_id=request_id,
                    agent=item.get("agent") or result.get("intent") or "agent",
                    action=f"Tool call: {item.get('tool_name') or 'unknown'}",
                    entity_id=result.get("lead_id") or result.get("customer_id"),
                    status="success" if item.get("success") else "error",
                    latency_ms=item.get("latency_ms"),
                ))

    def upsert_proposal(
        self, *, proposal: dict[str, Any], organization_id: str, run_id: str,
        status: str, lead_id: str | None = None, customer_id: str | None = None,
        presentation_path: str | None = None,
    ) -> None:
        factory = get_session_factory()
        proposal_id = str(proposal["proposal_id"])
        with factory.begin() as session:
            existing = session.get(ProposalRecord, proposal_id)
            session.merge(ProposalRecord(
                id=proposal_id,
                organization_id=organization_id,
                lead_id=lead_id or proposal.get("lead_id"),
                customer_id=customer_id or proposal.get("customer_id"),
                run_id=run_id,
                proposal_data=proposal,
                status=status,
                version=(existing.version + 1 if existing else 1),
                presentation_path=presentation_path or (existing.presentation_path if existing else None),
            ))

    @staticmethod
    def _proposal_dict(record: ProposalRecord, history: list[ApprovalHistory]) -> dict[str, Any]:
        data = dict(record.proposal_data or {})
        roi = data.get("roi") or {}
        pricing = data.get("pricing") or []
        annual_value = data.get("total_investment")
        if annual_value is None:
            totals = [p.get("total_price") for p in pricing if p.get("total_price") is not None]
            annual_value = sum(totals) if totals else None
        customer = (data.get("customer_information") or {}).get("company_name")
        data.update({
            "id": record.id,
            "proposal_id": record.id,
            "organization_id": record.organization_id,
            "run_id": record.run_id,
            "lead_id": record.lead_id,
            "customer_id": record.customer_id,
            "customer": customer or "Not available",
            "leadId": record.lead_id or "Not available",
            "created_at": record.created_at.isoformat() if record.created_at else None,
            "annualValue": annual_value,
            "status": record.status,
            "approval_status": record.status.lower(),
            "approvalStatus": record.status,
            "roi": data.get("roi"),
            "presentation_path": record.presentation_path,
            "approvalHistory": [{
                "action": h.action, "reviewer": h.reviewer, "reason": h.reason,
                "notes": h.reason, "timestamp": h.created_at.isoformat() if h.created_at else None,
            } for h in history],
        })
        return data

    def list_proposals(self, organization_id: str) -> list[dict[str, Any]]:
        factory = get_session_factory()
        with factory() as session:
            records = session.scalars(select(ProposalRecord).where(
                ProposalRecord.organization_id == organization_id
            ).order_by(ProposalRecord.created_at.desc())).all()
            return [self._proposal_dict(record, session.scalars(select(ApprovalHistory).where(
                ApprovalHistory.organization_id == organization_id,
                ApprovalHistory.proposal_id == record.id,
            ).order_by(ApprovalHistory.created_at)).all()) for record in records]

    def get_proposal(self, proposal_id: str, organization_id: str) -> dict[str, Any] | None:
        factory = get_session_factory()
        with factory() as session:
            record = session.scalar(select(ProposalRecord).where(
                ProposalRecord.id == proposal_id,
                ProposalRecord.organization_id == organization_id,
            ))
            if not record:
                return None
            history = session.scalars(select(ApprovalHistory).where(
                ApprovalHistory.proposal_id == proposal_id,
                ApprovalHistory.organization_id == organization_id,
            ).order_by(ApprovalHistory.created_at)).all()
            return self._proposal_dict(record, history)

    def decide(self, proposal_id: str, organization_id: str, reviewer: str,
               reason: str | None, action: str, presentation_path: str | None = None) -> dict[str, Any] | None:
        factory = get_session_factory()
        with factory.begin() as session:
            record = session.scalar(select(ProposalRecord).where(
                ProposalRecord.id == proposal_id,
                ProposalRecord.organization_id == organization_id,
            ))
            if not record:
                return None
            status_map = {
                "approved": "Approved",
                "rejected": "Rejected",
                "changes_requested": "Changes Requested",
            }
            record.status = status_map.get(action, "Rejected")
            if presentation_path:
                record.presentation_path = presentation_path
            session.add(ApprovalHistory(
                organization_id=organization_id, proposal_id=proposal_id,
                reviewer=reviewer, action=action, reason=reason,
            ))
        return self.get_proposal(proposal_id, organization_id)

    def set_presentation(self, proposal_id: str, organization_id: str,
                         presentation_path: str) -> dict[str, Any] | None:
        factory = get_session_factory()
        with factory.begin() as session:
            record = session.scalar(select(ProposalRecord).where(
                ProposalRecord.id == proposal_id,
                ProposalRecord.organization_id == organization_id,
            ))
            if not record:
                return None
            record.presentation_path = presentation_path
        return self.get_proposal(proposal_id, organization_id)

    def save_presentation_version(
        self,
        *,
        proposal_id: str,
        organization_id: str,
        storage_path: str,
        slide_count: int,
        size_bytes: int,
        slide_titles: list[str],
        created_by: str | None = None,
    ) -> dict[str, Any]:
        factory = get_session_factory()
        with factory.begin() as session:
            max_ver = (
                session.scalar(
                    select(func.max(PresentationRecord.version)).where(
                        PresentationRecord.proposal_id == proposal_id,
                        PresentationRecord.organization_id == organization_id,
                    )
                )
                or 0
            )
            next_ver = max_ver + 1
            rec = PresentationRecord(
                id=f"pres_{proposal_id.replace('prop_', '')}_v{next_ver}",
                proposal_id=proposal_id,
                organization_id=organization_id,
                version=next_ver,
                storage_path=storage_path,
                slide_count=slide_count,
                size_bytes=size_bytes,
                slide_titles=slide_titles,
                created_by=created_by,
            )
            session.add(rec)
            prop = session.scalar(
                select(ProposalRecord).where(
                    ProposalRecord.id == proposal_id,
                    ProposalRecord.organization_id == organization_id,
                )
            )
            if prop:
                prop.presentation_path = storage_path
            session.flush()
            return {
                "id": rec.id,
                "proposal_id": rec.proposal_id,
                "version": rec.version,
                "storage_path": rec.storage_path,
                "slide_count": rec.slide_count,
                "size_bytes": rec.size_bytes,
                "slide_titles": rec.slide_titles or [],
                "created_by": rec.created_by,
                "created_at": rec.created_at.isoformat() if rec.created_at else None,
            }

    def list_presentations(self, proposal_id: str, organization_id: str) -> list[dict[str, Any]]:
        factory = get_session_factory()
        with factory() as session:
            rows = session.scalars(
                select(PresentationRecord)
                .where(
                    PresentationRecord.proposal_id == proposal_id,
                    PresentationRecord.organization_id == organization_id,
                )
                .order_by(PresentationRecord.version.desc())
            ).all()
            return [
                {
                    "id": rec.id,
                    "proposal_id": rec.proposal_id,
                    "version": rec.version,
                    "storage_path": rec.storage_path,
                    "slide_count": rec.slide_count,
                    "size_bytes": rec.size_bytes,
                    "slide_titles": rec.slide_titles or [],
                    "created_by": rec.created_by,
                    "created_at": rec.created_at.isoformat() if rec.created_at else None,
                }
                for rec in rows
            ]

    def get_run(self, run_id: str, organization_id: str) -> dict[str, Any] | None:
        factory = get_session_factory()
        with factory() as session:
            run = session.scalar(select(AgentRun).where(
                AgentRun.id == run_id, AgentRun.organization_id == organization_id
            ))
            if not run:
                return None
            return run.result or {}

    def list_runs(self, organization_id: str, limit: int = 50) -> list[dict[str, Any]]:
        factory = get_session_factory()
        with factory() as session:
            rows = session.scalars(select(AgentRun).where(
                AgentRun.organization_id == organization_id
            ).order_by(AgentRun.created_at.desc()).limit(limit)).all()
            return [{
                "run_id": run.id,
                "request_id": run.request_id,
                "intent": run.intent,
                "status": run.status,
                "query": run.input_query,
                "latency_ms": run.latency_ms,
                "created_at": run.created_at.isoformat() if run.created_at else None,
            } for run in rows]

    def activities(self, organization_id: str) -> list[dict[str, Any]]:
        factory = get_session_factory()
        with factory() as session:
            rows = session.scalars(select(ActivityEvent).where(
                ActivityEvent.organization_id == organization_id
            ).order_by(ActivityEvent.created_at.desc()).limit(200)).all()
            return [{
                "id": event.id,
                "correlationId": event.correlation_id or "Not available",
                "agent": event.agent,
                "action": event.action,
                "entity": event.entity_id or "Not available",
                "status": event.status,
                "latency_ms": event.latency_ms,
                "duration": f"{event.latency_ms:.0f}ms" if event.latency_ms is not None else "Not available",
                "timestamp": event.created_at.isoformat() if event.created_at else None,
            } for event in rows]

    def dashboard_summary(self, organization_id: str) -> dict[str, Any]:
        factory = get_session_factory()
        with factory() as session:
            runs = session.scalar(select(func.count()).select_from(AgentRun).where(
                AgentRun.organization_id == organization_id
            )) or 0
            completed = session.scalar(select(func.count()).select_from(AgentRun).where(
                AgentRun.organization_id == organization_id, AgentRun.status == "completed"
            )) or 0
            proposals = session.scalars(select(ProposalRecord).where(
                ProposalRecord.organization_id == organization_id
            ).order_by(ProposalRecord.created_at.desc())).all()
            roi_values = [value for value in (_roi_percent(p.proposal_data or {}) for p in proposals) if value is not None]
            pending_count = sum(p.status.lower() == "pending" for p in proposals)
            approved_count = sum(p.status.lower() == "approved" for p in proposals)
            rejected_count = sum(p.status.lower() == "rejected" for p in proposals)
            changes_count = sum(p.status.lower() in {"changes requested", "changes_requested"} for p in proposals)
            pipeline_values: list[float] = []
            for p in proposals:
                if p.status.lower() == "rejected":
                    continue
                data = p.proposal_data or {}
                inv = data.get("total_investment")
                if inv is not None:
                    try:
                        pipeline_values.append(float(inv))
                    except (TypeError, ValueError):
                        pass
            recent_events = session.scalars(
                select(ActivityEvent)
                .where(ActivityEvent.organization_id == organization_id)
                .order_by(ActivityEvent.created_at.desc())
                .limit(8)
            ).all()
            return {
                "total_runs": runs,
                "completed_runs": completed,
                "proposals": len(proposals),
                "pending_approvals": pending_count,
                "approved_proposals": approved_count,
                "rejected_proposals": rejected_count,
                "changes_requested_proposals": changes_count,
                "total_pipeline_value": round(sum(pipeline_values), 2),
                "proposals_by_status": [
                    {"status": "Pending", "count": pending_count},
                    {"status": "Approved", "count": approved_count},
                    {"status": "Changes Requested", "count": changes_count},
                    {"status": "Rejected", "count": rejected_count},
                ],
                "average_roi_percentage": sum(roi_values) / len(roi_values) if roi_values else None,
                "roi_sample_count": len(roi_values),
                "recent_runs": [{
                    "run_id": run.id, "intent": run.intent, "status": run.status,
                    "query": run.input_query, "created_at": run.created_at.isoformat() if run.created_at else None,
                } for run in session.scalars(select(AgentRun).where(
                    AgentRun.organization_id == organization_id
                ).order_by(AgentRun.created_at.desc()).limit(10)).all()],
                "awaiting_approval": [self._proposal_dict(p, []) for p in proposals if p.status.lower() == "pending"],
                "recent_activities": [{
                    "id": event.id,
                    "correlationId": event.correlation_id or "Not available",
                    "agent": event.agent,
                    "action": event.action,
                    "entity": event.entity_id or "Not available",
                    "status": event.status,
                    "latency_ms": event.latency_ms,
                    "duration": f"{event.latency_ms:.0f}ms" if event.latency_ms is not None else "Not available",
                    "timestamp": event.created_at.isoformat() if event.created_at else None,
                } for event in recent_events],
            }

    def search_org_resources(self, organization_id: str, query: str, limit: int = 5) -> dict[str, list[dict[str, Any]]]:
        needle = (query or "").strip().lower()
        factory = get_session_factory()
        with factory() as session:
            prop_rows = session.scalars(
                select(ProposalRecord)
                .where(ProposalRecord.organization_id == organization_id)
                .order_by(ProposalRecord.created_at.desc())
                .limit(100)
            ).all()
            matching_proposals: list[dict[str, Any]] = []
            for p in prop_rows:
                pdata = p.proposal_data or {}
                cust_info = pdata.get("customer_information") or {}
                company_name = (
                    cust_info.get("company_name")
                    or pdata.get("customer")
                    or p.lead_id
                    or "Not available"
                )
                pid = (p.id or "").lower()
                if not needle or needle in company_name.lower() or needle in pid or needle in (p.status or "").lower():
                    matching_proposals.append({
                        "proposal_id": p.id,
                        "company_name": company_name,
                        "status": p.status,
                        "lead_id": p.lead_id,
                        "created_at": p.created_at.isoformat() if p.created_at else None,
                    })
                    if len(matching_proposals) >= limit:
                        break

            doc_rows = session.scalars(
                select(KnowledgeDocument)
                .where(KnowledgeDocument.organization_id == organization_id)
                .order_by(KnowledgeDocument.created_at.desc())
                .limit(100)
            ).all()
            folder_map = {
                f.id: f.name
                for f in session.scalars(
                    select(KnowledgeFolder).where(KnowledgeFolder.organization_id == organization_id)
                ).all()
            }
            matching_docs: list[dict[str, Any]] = []
            for doc in doc_rows:
                folder_name = folder_map.get(doc.folder_id, "General")
                hay = f"{doc.filename} {doc.doc_type} {folder_name}".lower()
                if not needle or needle in hay:
                    matching_docs.append({
                        "id": doc.id,
                        "title": doc.filename,
                        "filename": doc.filename,
                        "folder": folder_name,
                        "status": doc.status,
                    })
                    if len(matching_docs) >= limit:
                        break

            return {
                "proposals": matching_proposals,
                "documents": matching_docs,
            }

    def record_email_activity(
        self,
        *,
        organization_id: str,
        proposal_id: str,
        recipient: str,
        subject: str,
        status: str,
        run_id: str | None = None,
        request_id: str | None = None,
        latency_ms: float | None = None,
        detail: str | None = None,
    ) -> str:
        """Persist an email dispatch audit event in the existing activity_events table."""
        factory = get_session_factory()
        event_id = f"activity:email:{uuid.uuid4().hex[:16]}"
        summary = f"Proposal email ({status}) to {recipient} — {subject}"
        if detail:
            summary = f"{summary}: {detail}"
        with factory.begin() as session:
            session.add(
                ActivityEvent(
                    id=event_id,
                    organization_id=organization_id,
                    agent_run_id=run_id or proposal_id,
                    correlation_id=request_id,
                    agent="email_dispatch",
                    action=summary[:1000],
                    entity_id=proposal_id,
                    status=status,
                    latency_ms=latency_ms,
                )
            )
        return event_id


store = APIStore()
