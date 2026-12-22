"""FastAPI entrypoint for the SalesPilot AI Sales Intelligence & Proposal Automation Platform."""

from __future__ import annotations

import asyncio
import contextlib
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.routers import agent, dashboard, leads, proposals
from app.auth.router import router as auth_router
from app.auth.security import _secret_key
from app.config.settings import get_settings
from app.database.api_store import get_session_factory
from app.keep_alive import start_keep_alive
from app.knowledge.router import router as knowledge_router
from app.observability.logging import get_logger
from app.reminders.router import health_router as reminders_health_router
from app.reminders.router import router as reminders_router
from app.reminders.scheduler import get_reminder_scheduler
from app.services.email_service import EmailService  # noqa: F401 (monkeypatch hook for tests)
from app.services.proposal_service import (
    resolve_outputs_root as _proposal_doc_outputs_root,  # noqa: F401
)

logger = get_logger("fastapi_app")
BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.is_production and _secret_key() in {
        "change_this_in_production",
        "change_this_secret_key_in_production",
        "replace_me",
        "dev-secret",
        "secret",
        "",
    }:
        raise RuntimeError("SECRET_KEY must be set to a strong non-default value in production")
    get_session_factory()
    from app.graph.graph import get_workflow_engine

    get_workflow_engine()
    scheduler = get_reminder_scheduler()
    if settings.reminders.scheduler_enabled:
        scheduler.start()
    keep_alive = start_keep_alive()
    try:
        yield
    finally:
        if keep_alive:
            keep_alive.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await keep_alive
        await scheduler.stop()


app = FastAPI(
    title="SalesPilot AI — Sales Intelligence & Proposal Automation API",
    version="2.0.0",
    description="Tenant-scoped API for the LangGraph multi-agent sales platform.",
    lifespan=lifespan,
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or f"req_{os.urandom(6).hex()}"
    request.state.request_id = req_id
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    response.headers["X-Request-ID"] = req_id
    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=duration_ms,
        request_id=req_id,
    )
    return response


cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(
        ","
    )
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "X-Request-ID"],
)

app.include_router(auth_router)
app.include_router(knowledge_router)
app.include_router(reminders_router, prefix="/api/v1")
app.include_router(reminders_health_router)
app.include_router(agent.router)
app.include_router(leads.router)
app.include_router(proposals.router)
app.include_router(dashboard.router)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    req_id = (
        getattr(request.state, "request_id", None)
        or request.headers.get("X-Request-ID")
        or "req_api"
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "error": {
                "code": f"http_{exc.status_code}",
                "message": str(exc.detail),
                "request_id": req_id,
            },
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    from fastapi.encoders import jsonable_encoder

    req_id = (
        getattr(request.state, "request_id", None)
        or request.headers.get("X-Request-ID")
        or "req_api"
    )
    return JSONResponse(
        status_code=422,
        content={
            "detail": jsonable_encoder(exc.errors(), custom_encoder={Exception: str}),
            "error": {
                "code": "validation_error",
                "message": "Request validation failed",
                "request_id": req_id,
            },
        },
    )


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "brand": get_settings().app.brand_name,
        "agent_backend": "LangGraph StateGraph",
    }


@app.get("/ready")
async def readiness_check():
    settings = get_settings()
    checks: dict[str, Any] = {
        "database": "ok",
        "storage": "ok",
        "llm_mode": "live"
        if (settings.llm.has_valid_google_key or settings.llm.has_valid_groq_key)
        else "offline_fallback",
    }
    ok = True
    try:
        factory = get_session_factory()
        with factory() as session:
            session.execute(text("SELECT 1"))
    except Exception as exc:
        checks["database"] = f"error: {exc}"
        ok = False

    try:
        upload_dir = Path(settings.app.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        checks["storage"] = f"error: {exc}"
        ok = False

    status_code = 200 if ok else 503
    return JSONResponse(
        status_code=status_code,
        content={"status": "ready" if ok else "degraded", "checks": checks},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("fastapi_app:app", host="0.0.0.0", port=8000, reload=True)
