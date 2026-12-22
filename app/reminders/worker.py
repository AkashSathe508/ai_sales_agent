"""Standalone reminder worker entrypoint (python -m app.reminders.worker)."""

from __future__ import annotations

import asyncio
import signal

from app.database.api_store import get_session_factory
from app.observability.logging import get_logger
from app.reminders.scheduler import ReminderScheduler

logger = get_logger(__name__)


async def _run_worker() -> None:
    get_session_factory()
    scheduler = ReminderScheduler()
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    scheduler.start()
    logger.info("Standalone reminder worker running")
    try:
        await stop_event.wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await scheduler.stop()


def main() -> None:
    try:
        asyncio.run(_run_worker())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
