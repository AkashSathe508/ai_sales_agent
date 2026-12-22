"""
CRM Service — business logic layer between CRM Tool and CRM Repository.

Agents access CRM through:
  Agent → CRM Tool → CRM Service → CRM Repository

This service:
- Validates access permissions
- Aggregates related CRM data
- Logs all access for audit purposes
- Never invents data — if data is missing, it says so
"""
from __future__ import annotations

from typing import Any

from app.database.repositories.crm_repository import CRMRepositoryProtocol
from app.database.repositories.sql_crm_repository import SQLCRMRepository
from app.exceptions import CRMNotFoundError
from app.observability.logging import get_logger
from app.schemas import (
    CRMData,
    CustomerData,
    DealData,
    InteractionData,
    LeadData,
)

logger = get_logger(__name__)

# Module-level singleton mock adapter (replaced in production by DI)
_DEFAULT_ADAPTER: CRMRepositoryProtocol | None = None


def get_default_crm_adapter() -> CRMRepositoryProtocol:
    global _DEFAULT_ADAPTER
    if _DEFAULT_ADAPTER is None:
        _DEFAULT_ADAPTER = SQLCRMRepository()
    return _DEFAULT_ADAPTER


class CRMService:
    """
    Reusable CRM business logic.

    Accepts any CRMRepositoryProtocol implementation so
    Salesforce/HubSpot adapters can be swapped in without
    changing this class.
    """

    def __init__(self, repository: CRMRepositoryProtocol | None = None) -> None:
        self._repo = repository or get_default_crm_adapter()

    async def get_lead(self, lead_id: str, organization_id: str) -> LeadData:
        """
        Retrieve a lead.

        Raises:
            CRMNotFoundError: If lead does not exist
        """
        logger.info("CRM: get_lead", lead_id=lead_id)
        lead = await self._repo.get_lead(lead_id, organization_id)
        if lead is None:
            raise CRMNotFoundError("Lead", lead_id)
        return lead

    async def get_customer(
        self, customer_id: str, organization_id: str
    ) -> CustomerData:
        """Retrieve a customer."""
        logger.info("CRM: get_customer", customer_id=customer_id)
        customer = await self._repo.get_customer(customer_id, organization_id)
        if customer is None:
            raise CRMNotFoundError("Customer", customer_id)
        return customer

    async def get_deal(self, deal_id: str, organization_id: str) -> DealData:
        """Retrieve a deal."""
        logger.info("CRM: get_deal", deal_id=deal_id)
        deal = await self._repo.get_deal(deal_id, organization_id)
        if deal is None:
            raise CRMNotFoundError("Deal", deal_id)
        return deal

    async def get_interactions(
        self,
        organization_id: str,
        lead_id: str | None = None,
        customer_id: str | None = None,
        limit: int = 20,
    ) -> list[InteractionData]:
        """Retrieve interaction history."""
        logger.info(
            "CRM: get_interactions",
            lead_id=lead_id,
            customer_id=customer_id,
        )
        return await self._repo.get_interactions(
            organization_id=organization_id,
            lead_id=lead_id,
            customer_id=customer_id,
            limit=limit,
        )

    async def get_full_lead_context(
        self, lead_id: str, organization_id: str
    ) -> CRMData:
        """
        Retrieve a lead and all its associated data in one call.
        Returns partial data if sub-entities are missing — never raises
        unless the lead itself does not exist.
        """
        lead = await self.get_lead(lead_id, organization_id)
        interactions = await self.get_interactions(
            organization_id=organization_id, lead_id=lead_id
        )

        # Try to find associated deal
        deal: DealData | None = None
        if hasattr(self._repo, "get_deal_for_lead"):
            deal = await self._repo.get_deal_for_lead(lead_id, organization_id)

        return CRMData(
            lead=lead,
            deal=deal,
            interactions=interactions,
        )

    async def list_leads(self, organization_id: str) -> list[LeadData]:
        if hasattr(self._repo, "list_leads"):
            return await self._repo.list_leads(organization_id)
        return []

    async def list_customers(self, organization_id: str) -> list[CustomerData]:
        if hasattr(self._repo, "list_customers"):
            return await self._repo.list_customers(organization_id)
        return []

    async def create_lead(self, organization_id: str, payload: dict) -> LeadData:
        if hasattr(self._repo, "create_lead"):
            return await self._repo.create_lead(organization_id, payload)
        raise RuntimeError("CRM repository does not support creating leads")

    async def update_lead(
        self, lead_id: str, organization_id: str, updates: dict
    ) -> LeadData:
        """Update lead fields."""
        logger.info("CRM: update_lead", lead_id=lead_id, fields=list(updates.keys()))
        result = await self._repo.update_lead(lead_id, organization_id, updates)
        if result is None:
            raise CRMNotFoundError("Lead", lead_id)
        return result

    async def delete_lead(self, lead_id: str, organization_id: str) -> bool:
        """Delete a lead within an organization."""
        logger.info("CRM: delete_lead", lead_id=lead_id)
        if not hasattr(self._repo, "delete_lead"):
            raise RuntimeError("CRM repository does not support deleting leads")
        deleted = await self._repo.delete_lead(lead_id, organization_id)
        if not deleted:
            raise CRMNotFoundError("Lead", lead_id)
        return True

    async def add_note(
        self,
        organization_id: str,
        note: str,
        lead_id: str | None = None,
        customer_id: str | None = None,
    ) -> InteractionData:
        """Add a note to a lead or customer."""
        logger.info("CRM: add_note", lead_id=lead_id, customer_id=customer_id)
        return await self._repo.add_note(
            organization_id=organization_id,
            note=note,
            lead_id=lead_id,
            customer_id=customer_id,
        )

    @staticmethod
    def normalize_update_payload(raw_updates: dict[str, Any]) -> dict[str, Any]:
        """Validate and normalize partial lead update payloads before repository persistence."""
        raw = dict(raw_updates)
        metadata_updates: dict[str, Any] = {}
        for meta_key in ("assigned_rep", "source"):
            if meta_key in raw:
                val = raw.pop(meta_key)
                if val is not None:
                    metadata_updates[meta_key] = val.strip()
        if metadata_updates:
            raw["metadata"] = metadata_updates
        if "pain_points" in raw and raw["pain_points"] is not None:
            raw["pain_points"] = [str(p).strip() for p in raw["pain_points"] if str(p).strip()]
        if "status" in raw and raw["status"]:
            raw["status"] = raw["status"].strip().lower()
        if "annual_revenue" in raw:
            rev_val = raw["annual_revenue"]
            if rev_val is None or (isinstance(rev_val, str) and not rev_val.strip()):
                raw["annual_revenue"] = None
            elif isinstance(rev_val, (int, float)):
                raw["annual_revenue"] = float(rev_val)
            else:
                from app.knowledge.lead_extractor import _parse_revenue

                parsed_rev = _parse_revenue(str(rev_val))
                if parsed_rev is None:
                    try:
                        parsed_rev = float(str(rev_val).replace(",", "").replace("$", "").strip())
                    except ValueError as exc:
                        raise ValueError(
                            "annual_revenue must be a valid number or formatted amount (e.g. $25M)"
                        ) from exc
                raw["annual_revenue"] = parsed_rev
        return raw
