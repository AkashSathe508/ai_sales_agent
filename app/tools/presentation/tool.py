"""
Presentation Tool — controlled interface for PPTX generation via MCP Gateway.
"""

from __future__ import annotations

import time

from app.mcp.gateway import MCPGateway
from app.observability.correlation import new_tool_call_id
from app.observability.logging import get_logger
from app.observability.metrics import tool_calls_total, tool_latency_seconds
from app.presentation.deck_builder import build_proposal_deck
from app.schemas import Proposal, ToolResult

logger = get_logger(__name__)

TOOL_NAME = "presentation_tool"


class PresentationTool:
    """Generates PowerPoint presentations from validated Proposal models via MCP Gateway."""

    def __init__(self, mcp_gateway: MCPGateway | None = None) -> None:
        self._gateway = mcp_gateway or MCPGateway()

    async def create_presentation_from_proposal(
        self,
        proposal: Proposal,
        *,
        prepared_by: str | None = None,
        version: int = 1,
    ) -> ToolResult:
        """Build a 12-slide themed PPTX deck from a Proposal object."""
        call_id = new_tool_call_id()
        start = time.time()
        logger.info(
            "Generating presentation from proposal",
            tool_call_id=call_id,
            proposal_id=proposal.proposal_id,
            version=version,
        )

        try:
            result, slide_titles = await build_proposal_deck(
                proposal=proposal,
                gateway=self._gateway,
                prepared_by=prepared_by,
                version=version,
            )

            latency_ms = (time.time() - start) * 1000
            tool_calls_total.labels(tool_name=TOOL_NAME, agent="proposal", status="success").inc()
            tool_latency_seconds.labels(tool_name=TOOL_NAME).observe(latency_ms / 1000)

            return ToolResult(
                tool_name=TOOL_NAME,
                tool_call_id=call_id,
                success=True,
                data=result,
                latency_ms=latency_ms,
                metadata={"slide_titles": slide_titles},
            )
        except Exception as exc:
            latency_ms = (time.time() - start) * 1000
            tool_calls_total.labels(tool_name=TOOL_NAME, agent="proposal", status="error").inc()
            logger.error("Presentation generation failed", error=str(exc))
            return ToolResult(
                tool_name=TOOL_NAME,
                tool_call_id=call_id,
                success=False,
                error=f"Presentation generation error: {exc}",
                latency_ms=latency_ms,
            )
