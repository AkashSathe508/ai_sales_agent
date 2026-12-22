"""Async 60-second reminder scheduler with Redis distributed lock, retry backoff, and Prometheus metrics."""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from prometheus_client import Counter, Histogram

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.reminders.delivery import ReminderDelivery
from app.reminders.repository import ReminderRepository
from app.reminders.service import ReminderService

logger = get_logger(__name__)

REMINDERS_PROCESSED_TOTAL = Counter(
    "salespilot_reminders_processed_total",
    "Total reminders processed by scheduler ticks",
    labelnames=("outcome",),
)
REMINDERS_TICK_LATENCY_SECONDS = Histogram(
    "salespilot_reminders_tick_latency_seconds",
    "Latency of reminder scheduler ticks in seconds",
)


class ReminderScheduler:
    """Periodic 60s due-reminder worker safe for single or multi-instance execution."""

    def __init__(
        self,
        *,
        service: ReminderService | None = None,
        delivery: ReminderDelivery | None = None,
        tick_seconds: int | None = None,
        batch_size: int | None = None,
        max_retries: int | None = None,
        redis_url: str | None = None,
    ) -> None:
        cfg = get_settings().reminders
        self._repo = ReminderRepository()
        self._service = service or ReminderService(self._repo)
        self._delivery = delivery or ReminderDelivery(self._repo)
        self._tick_seconds = max(5, int(tick_seconds or cfg.tick_seconds))
        self._batch_size = max(1, int(batch_size or cfg.batch_size))
        self._max_retries = max(1, int(max_retries or cfg.max_retries))
        self._redis_url = (redis_url if redis_url is not None else cfg.redis_url).strip()

        self._running = False
        self._task: asyncio.Task[None] | None = None
        self._last_tick_at: datetime | None = None
        self._last_tick_stats: dict[str, Any] = {
            "due": 0,
            "sent": 0,
            "failed": 0,
            "latency_ms": 0.0,
        }
        self._last_error: str | None = None
        self._tick_lock = asyncio.Lock()

    async def _acquire_redis_lock(self, lock_token: str) -> tuple[bool, Any | None]:
        """Try acquiring distributed Redis tick lock if REDIS_URL is configured."""
        if not self._redis_url:
            return True, None
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(self._redis_url, decode_responses=True)
            ttl = max(10, self._tick_seconds - 5)
            acquired = await client.set(
                "salespilot:reminders:tick_lock", lock_token, nx=True, ex=ttl
            )
            if not acquired:
                await client.aclose()
                return False, None
            return True, client
        except Exception as exc:
            logger.warning(
                "Redis lock unavailable; proceeding with DB row-level locks", error=str(exc)
            )
            return True, None

    async def _release_redis_lock(self, client: Any | None, lock_token: str) -> None:
        if client is None:
            return
        try:
            script = (
                "if redis.call('get', KEYS[1]) == ARGV[1] then "
                "return redis.call('del', KEYS[1]) else return 0 end"
            )
            await client.eval(script, 1, "salespilot:reminders:tick_lock", lock_token)
            await client.aclose()
        except Exception:
            pass

    async def run_tick(
        self,
        *,
        now_utc: datetime | None = None,
        worker_id: str | None = None,
    ) -> dict[str, Any]:
        """Execute one deterministic poll-and-dispatch tick across due reminders."""
        started = time.perf_counter()
        token = worker_id or uuid.uuid4().hex
        due_count = 0
        sent_count = 0
        failed_count = 0

        async with self._tick_lock:
            locked, redis_client = await self._acquire_redis_lock(token)
            if not locked:
                return {"skipped": True, "due": 0, "sent": 0, "failed": 0, "latency_ms": 0.0}

            try:
                due_batch = self._service.get_due_batch(
                    batch_size=self._batch_size,
                    now_utc=now_utc,
                    worker_token=token,
                )
                due_count = len(due_batch)
                for reminder in due_batch:
                    try:
                        await self._delivery.deliver(reminder)
                        self._service.mark_sent(reminder)
                        sent_count += 1
                        REMINDERS_PROCESSED_TOTAL.labels(outcome="sent").inc()
                        logger.info(
                            "Reminder dispatched",
                            reminder_id=reminder.id,
                            channel=reminder.channel,
                            type=reminder.type,
                        )
                    except Exception as exc:
                        failed_count += 1
                        updated = self._service.mark_failed(
                            reminder.id,
                            error_msg=str(exc),
                            attempts_so_far=int(reminder.attempts or 0),
                            max_retries=self._max_retries,
                        )
                        outcome = (
                            "failed"
                            if updated and updated.status == "FAILED"
                            else "retry_scheduled"
                        )
                        REMINDERS_PROCESSED_TOTAL.labels(outcome=outcome).inc()
                        logger.warning(
                            "Reminder dispatch attempt failed",
                            reminder_id=reminder.id,
                            attempts=updated.attempts if updated else None,
                            status=updated.status if updated else None,
                            error=str(exc),
                        )
                self._last_error = None
            except Exception as exc:
                self._last_error = str(exc)
                logger.exception("Reminder scheduler tick failed", error=str(exc))
            finally:
                await self._release_redis_lock(redis_client, token)

        elapsed_s = time.perf_counter() - started
        REMINDERS_TICK_LATENCY_SECONDS.observe(elapsed_s)
        stats = {
            "due": due_count,
            "sent": sent_count,
            "failed": failed_count,
            "latency_ms": round(elapsed_s * 1000, 2),
        }
        self._last_tick_at = datetime.now(timezone.utc)
        self._last_tick_stats = stats
        return stats

    async def _loop(self) -> None:
        while self._running:
            await self.run_tick()
            for _ in range(self._tick_seconds):
                if not self._running:
                    break
                await asyncio.sleep(1)

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop(), name="reminder-scheduler-loop")
        logger.info("Reminder scheduler started", tick_seconds=self._tick_seconds)

    async def stop(self) -> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Reminder scheduler stopped")

    def get_health(self) -> dict[str, Any]:
        return {
            "status": "degraded" if self._last_error else ("running" if self._running else "idle"),
            "running": self._running,
            "tick_seconds": self._tick_seconds,
            "batch_size": self._batch_size,
            "redis_lock_configured": bool(self._redis_url),
            "last_tick_at": self._last_tick_at.isoformat() if self._last_tick_at else None,
            "last_tick_stats": self._last_tick_stats,
            "last_error": self._last_error,
        }


_SCHEDULER: ReminderScheduler | None = None


def get_reminder_scheduler() -> ReminderScheduler:
    global _SCHEDULER
    if _SCHEDULER is None:
        _SCHEDULER = ReminderScheduler()
    return _SCHEDULER
