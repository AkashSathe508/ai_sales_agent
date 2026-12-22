"""Unit tests for optional Render keep-alive self-ping."""

from __future__ import annotations

import asyncio
import contextlib

import httpx
import pytest

from app import keep_alive


def test_start_keep_alive_disabled_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KEEP_ALIVE", raising=False)
    monkeypatch.delenv("RENDER_EXTERNAL_URL", raising=False)
    assert keep_alive.start_keep_alive() is None


def test_start_keep_alive_requires_render_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KEEP_ALIVE", "true")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "   ")
    assert keep_alive.start_keep_alive() is None


async def test_keep_alive_pings_repeatedly_and_survives_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KEEP_ALIVE", "true")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://salespilot.onrender.com/")
    monkeypatch.setattr(keep_alive, "INTERVAL_SECONDS", 0)

    calls: list[str] = []
    done = asyncio.Event()

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if len(calls) == 1:
            return httpx.Response(503, request=request)
        if len(calls) >= 3:
            done.set()
        return httpx.Response(200, request=request)

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def mock_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(keep_alive.httpx, "AsyncClient", mock_client)

    task = keep_alive.start_keep_alive()
    assert task is not None
    try:
        await asyncio.wait_for(done.wait(), timeout=2.0)
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

    assert calls[:3] == [
        "https://salespilot.onrender.com/health",
        "https://salespilot.onrender.com/health",
        "https://salespilot.onrender.com/health",
    ]
