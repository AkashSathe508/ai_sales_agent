"""SQLAlchemy-backed CRM repository (single source of truth for API and agents)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, inspect, select, update

from app.database.api_store import get_session_factory
from app.database.models.orm_models import Contact, Customer, Deal, Interaction, Lead
from app.database.repositories.mock_crm_adapter import (
    _SEED_CUSTOMERS,
    _SEED_DEALS,
    _SEED_INTERACTIONS,
    _SEED_LEADS,
)
from app.schemas import CustomerData, DealData, InteractionData, LeadData


def _to_lead_data(row: Lead) -> LeadData:
    return LeadData(
        lead_id=row.id,
        company_name=row.company_name,
        industry=row.industry,
        company_size=row.company_size,
        annual_revenue=row.annual_revenue,
        contact_name=row.contact_name,
        contact_email=row.contact_email,
        contact_title=row.contact_title,
        pain_points=list(row.pain_points or []),
        budget_range=row.budget_range,
        timeline=row.timeline,
        current_solution=row.current_solution,
        status=row.status,
        score=row.score,
        metadata=dict(row.meta_data or {}),
    )


def _to_customer_data(row: Customer) -> CustomerData:
    return CustomerData(
        customer_id=row.id,
        company_name=row.company_name,
        industry=row.industry,
        contract_value=row.contract_value,
        contact_name=row.contact_name,
        contact_email=row.contact_email,
        account_manager=row.account_manager,
        products=list(row.products or []),
        metadata=dict(row.meta_data or {}),
    )


def _to_deal_data(row: Deal) -> DealData:
    return DealData(
        deal_id=row.id,
        name=row.name,
        stage=row.stage,
        value=row.value,
        currency=row.currency,
        lead_id=row.lead_id,
        customer_id=row.customer_id,
        probability=row.probability,
        close_date=row.close_date,
        metadata=dict(row.meta_data or {}),
    )


def _to_interaction_data(row: Interaction) -> InteractionData:
    return InteractionData(
        interaction_id=row.id,
        type=row.type,
        subject=row.subject,
        notes=row.notes or "",
        occurred_at=row.occurred_at,
        lead_id=row.lead_id,
        customer_id=row.customer_id,
    )


def seed_demo_crm_for_org(organization_id: str) -> None:
    """Seed initial CRM leads/customers/deals/interactions for an organization if none exist."""
    factory = get_session_factory()
    with factory.begin() as session:
        existing = session.scalar(select(Lead.id).limit(1))
        if existing is not None:
            return
        for lead_id, data in _SEED_LEADS.items():
            session.add(
                Lead(
                    id=lead_id,
                    organization_id=organization_id,
                    company_name=data["company_name"],
                    industry=data.get("industry"),
                    company_size=data.get("company_size"),
                    annual_revenue=data.get("annual_revenue"),
                    contact_name=data.get("contact_name"),
                    contact_email=data.get("contact_email"),
                    contact_title=data.get("contact_title"),
                    pain_points=data.get("pain_points", []),
                    budget_range=data.get("budget_range"),
                    timeline=data.get("timeline"),
                    current_solution=data.get("current_solution"),
                    status=data.get("status", "new"),
                    score=data.get("score"),
                    meta_data=data.get("metadata", {}),
                )
            )
        for cust_id, data in _SEED_CUSTOMERS.items():
            session.add(
                Customer(
                    id=cust_id,
                    organization_id=organization_id,
                    company_name=data["company_name"],
                    industry=data.get("industry"),
                    contract_value=data.get("contract_value"),
                    contact_name=data.get("contact_name"),
                    contact_email=data.get("contact_email"),
                    account_manager=data.get("account_manager"),
                    products=data.get("products", []),
                    meta_data=data.get("metadata", {}),
                )
            )
        for deal_id, data in _SEED_DEALS.items():
            session.add(
                Deal(
                    id=deal_id,
                    organization_id=organization_id,
                    name=data["name"],
                    stage=data.get("stage", "prospecting"),
                    value=data.get("value"),
                    currency=data.get("currency", "USD"),
                    lead_id=data.get("lead_id"),
                    customer_id=data.get("customer_id"),
                    probability=data.get("probability"),
                    close_date=data.get("close_date"),
                    meta_data=data.get("metadata", {}),
                )
            )
        for item in _SEED_INTERACTIONS:
            session.add(
                Interaction(
                    id=item["interaction_id"],
                    organization_id=organization_id,
                    type=item["type"],
                    subject=item.get("subject"),
                    notes=item.get("notes"),
                    occurred_at=item.get("occurred_at"),
                    lead_id=item.get("lead_id"),
                    customer_id=item.get("customer_id"),
                )
            )


class SQLCRMRepository:
    """Tenant-scoped SQLAlchemy CRM repository."""

    def _maybe_seed_default_org(self, organization_id: str) -> None:
        if organization_id in {"org_demo", "org-default"}:
            seed_demo_crm_for_org(organization_id)

    async def list_leads(self, organization_id: str) -> list[LeadData]:
        self._maybe_seed_default_org(organization_id)
        factory = get_session_factory()
        with factory() as session:
            rows = session.scalars(
                select(Lead).where(Lead.organization_id == organization_id).order_by(Lead.id)
            ).all()
            return [_to_lead_data(r) for r in rows]

    async def list_customers(self, organization_id: str) -> list[CustomerData]:
        self._maybe_seed_default_org(organization_id)
        factory = get_session_factory()
        with factory() as session:
            rows = session.scalars(
                select(Customer).where(Customer.organization_id == organization_id).order_by(Customer.id)
            ).all()
            return [_to_customer_data(r) for r in rows]

    async def get_lead(self, lead_id: str, organization_id: str) -> LeadData | None:
        self._maybe_seed_default_org(organization_id)
        factory = get_session_factory()
        with factory() as session:
            row = session.scalar(
                select(Lead).where(Lead.id == lead_id, Lead.organization_id == organization_id)
            )
            return _to_lead_data(row) if row else None

    async def get_customer(self, customer_id: str, organization_id: str) -> CustomerData | None:
        factory = get_session_factory()
        with factory() as session:
            row = session.scalar(
                select(Customer).where(
                    Customer.id == customer_id, Customer.organization_id == organization_id
                )
            )
            return _to_customer_data(row) if row else None

    async def get_deal(self, deal_id: str, organization_id: str) -> DealData | None:
        factory = get_session_factory()
        with factory() as session:
            row = session.scalar(
                select(Deal).where(Deal.id == deal_id, Deal.organization_id == organization_id)
            )
            return _to_deal_data(row) if row else None

    async def get_deal_for_lead(self, lead_id: str, organization_id: str) -> DealData | None:
        factory = get_session_factory()
        with factory() as session:
            row = session.scalar(
                select(Deal).where(
                    Deal.lead_id == lead_id, Deal.organization_id == organization_id
                )
            )
            return _to_deal_data(row) if row else None

    async def get_interactions(
        self,
        organization_id: str,
        lead_id: str | None = None,
        customer_id: str | None = None,
        limit: int = 20,
    ) -> list[InteractionData]:
        factory = get_session_factory()
        with factory() as session:
            stmt = select(Interaction).where(Interaction.organization_id == organization_id)
            if lead_id:
                stmt = stmt.where(Interaction.lead_id == lead_id)
            if customer_id:
                stmt = stmt.where(Interaction.customer_id == customer_id)
            rows = session.scalars(stmt.limit(limit)).all()
            return [_to_interaction_data(r) for r in rows]

    async def create_lead(self, organization_id: str, payload: dict[str, Any]) -> LeadData:
        factory = get_session_factory()
        lead_id = payload.get("lead_id") or f"LEAD-{uuid.uuid4().hex[:6].upper()}"
        with factory.begin() as session:
            row = Lead(
                id=lead_id,
                organization_id=organization_id,
                company_name=payload["company_name"],
                industry=payload.get("industry"),
                company_size=payload.get("company_size"),
                annual_revenue=payload.get("annual_revenue"),
                contact_name=payload.get("contact_name"),
                contact_email=payload.get("contact_email"),
                contact_title=payload.get("contact_title"),
                pain_points=payload.get("pain_points") or [],
                budget_range=payload.get("budget_range"),
                timeline=payload.get("timeline"),
                current_solution=payload.get("current_solution"),
                status=payload.get("status") or "new",
                score=payload.get("score"),
                meta_data=payload.get("metadata") or {},
            )
            session.add(row)
            session.flush()
            return _to_lead_data(row)

    async def delete_lead(self, lead_id: str, organization_id: str) -> bool:
        factory = get_session_factory()
        with factory.begin() as session:
            row = session.scalar(
                select(Lead).where(Lead.id == lead_id, Lead.organization_id == organization_id)
            )
            if not row:
                return False
            session.execute(
                delete(Interaction).where(
                    Interaction.lead_id == lead_id,
                    Interaction.organization_id == organization_id,
                )
            )
            session.execute(
                update(Deal)
                .where(Deal.lead_id == lead_id, Deal.organization_id == organization_id)
                .values(lead_id=None)
            )
            if inspect(session.get_bind()).has_table(Contact.__tablename__):
                session.execute(
                    update(Contact)
                    .where(Contact.lead_id == lead_id, Contact.organization_id == organization_id)
                    .values(lead_id=None)
                )
            session.delete(row)
            return True

    async def update_lead(
        self,
        lead_id: str,
        organization_id: str,
        updates: dict,
    ) -> LeadData | None:
        factory = get_session_factory()
        with factory.begin() as session:
            row = session.scalar(
                select(Lead).where(Lead.id == lead_id, Lead.organization_id == organization_id)
            )
            if not row:
                return None
            for key, value in updates.items():
                if key == "metadata" and isinstance(value, dict):
                    merged = dict(row.meta_data or {})
                    merged.update(value)
                    row.meta_data = merged
                elif hasattr(row, key):
                    setattr(row, key, value)
            session.flush()
            return _to_lead_data(row)

    async def delete_lead(self, lead_id: str, organization_id: str) -> bool:
        factory = get_session_factory()
        with factory.begin() as session:
            row = session.scalar(
                select(Lead).where(Lead.id == lead_id, Lead.organization_id == organization_id)
            )
            if not row:
                return False
            session.execute(
                delete(Interaction).where(
                    Interaction.lead_id == lead_id,
                    Interaction.organization_id == organization_id,
                )
            )
            session.execute(
                update(Deal)
                .where(Deal.lead_id == lead_id, Deal.organization_id == organization_id)
                .values(lead_id=None)
            )
            if inspect(session.get_bind()).has_table(Contact.__tablename__):
                session.execute(
                    update(Contact)
                    .where(Contact.lead_id == lead_id, Contact.organization_id == organization_id)
                    .values(lead_id=None)
                )
            session.delete(row)
            return True

    async def add_note(
        self,
        organization_id: str,
        note: str,
        lead_id: str | None = None,
        customer_id: str | None = None,
    ) -> InteractionData:
        factory = get_session_factory()
        with factory.begin() as session:
            row = Interaction(
                id=f"INT-{uuid.uuid4().hex[:6].upper()}",
                organization_id=organization_id,
                type="note",
                subject="Agent Note",
                notes=note,
                occurred_at=datetime.now(timezone.utc).isoformat(),
                lead_id=lead_id,
                customer_id=customer_id,
            )
            session.add(row)
            session.flush()
            return _to_interaction_data(row)
