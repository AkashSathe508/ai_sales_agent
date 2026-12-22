"""Tenant-scoped Knowledge Base service and API."""

from app.knowledge.router import router
from app.knowledge.service import knowledge_service

__all__ = ["router", "knowledge_service"]
