"""Rule engine placeholder for Phase 2 automatic event-based reminders."""
from __future__ import annotations

from typing import Any


async def on_event(event: dict[str, Any]) -> None:
    """Phase 2 event subscription entrypoint (no-op in Phase 1 MVP)."""
    _ = event
