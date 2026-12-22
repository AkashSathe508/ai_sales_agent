"""
Sales Agent Graph factory with singleton engine reuse.
"""

from __future__ import annotations

from langgraph.graph.state import CompiledStateGraph

from app.graph.workflow import SalesWorkflowEngine

_WORKFLOW_ENGINE: SalesWorkflowEngine | None = None


def get_workflow_engine() -> SalesWorkflowEngine:
    """Return the shared singleton SalesWorkflowEngine."""
    global _WORKFLOW_ENGINE
    if _WORKFLOW_ENGINE is None:
        _WORKFLOW_ENGINE = SalesWorkflowEngine()
    return _WORKFLOW_ENGINE


def create_sales_agent_graph() -> CompiledStateGraph:
    """Return the compiled LangGraph StateGraph from the shared engine."""
    return get_workflow_engine()._graph
