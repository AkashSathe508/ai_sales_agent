"""Optional self-ping that stops a free Render web service from idling.

Enabled only when KEEP_ALIVE=true. Render sets RENDER_EXTERNAL_URL automatically.
"""

from __future__ import annotations

import asyncio
import os

import httpx

from app.observability.logging import get_logger

logger = get_logger(__name__)

INTERVAL_SECONDS = 600  # Render idles a free service after 15 minutes without traffic.


async def _ping_forever(url: str) -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        while True:
            await asyncio.sleep(INTERVAL_SECONDS)
            try:
                response = await client.get(url)
                response.raise_for_status()
            except httpx.HTTPError as exc:
                logger.warning("keep_alive_failed", error=str(exc))


def start_keep_alive() -> asyncio.Task | None:
    base_url = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    if os.getenv("KEEP_ALIVE", "").strip().lower() != "true" or not base_url:
        return None
    logger.info("keep_alive_started", url=base_url)
    return asyncio.create_task(_ping_forever(f"{base_url}/health"))
