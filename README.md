# SalesPilot AI — Sales Intelligence & Proposal Automation Platform

Multi-agent sales intelligence and proposal generation platform powered by **LangGraph**, **FastAPI**, **SQLAlchemy + Alembic**, and **React 18 + Vite + Tailwind CSS**.

LLM agents handle reasoning and synthesis while deterministic Python engines compute CRM reads, catalog pricing, ROI/payback math, schema/integrity guardrails, and branded 12-slide PowerPoint decks.

---

## Architecture Overview

```
React 18 UI (Vite + Tailwind + TanStack Query + React.lazy)
   │  JWT Access Token (in-memory) + HTTP-only Refresh Cookie
   │  SSE Stage Streaming + Global Search (Ctrl/Cmd+K)
   ▼
FastAPI Adapter (fastapi_app.py + domain routers under app/api/routers/)
   ├── /api/v1/auth/*        ──► Register, Login, Refresh Rotation, Logout, Users (RBAC)
   ├── /api/v1/knowledge/*   ──► Org-Scoped Folders, Multi-Format Uploads, ZIP Import
   ├── /api/v1/agent/run*    ──► LangGraph Supervisor -> Qualification / Intelligence / Proposal / Reminder
   ├── /api/v1/proposals/*   ──► Approval Workflow + 12-Slide PPTX + DOCX/PDF Docs + Email Dispatch
   ├── /api/v1/leads/*       ──► DB-Backed CRMService (SQLCRMRepository)
   ├── /api/v1/reminders*    ──► Follow-up Reminders & Notifications
   ├── /api/v1/dashboard/*   ──► Live Aggregates, Pipeline Charts, Recent Activities
   └── /health & /ready      ──► Liveness & DB/Storage/LLM Readiness Probes
```

### Design Principles & Pipeline
- **Tool-First, No Hallucinated Numbers**: Pricing (`app/tools/pricing`), ROI/payback (`app/tools/roi`), CRM records (`CRMService`), and slide/document math are computed deterministically in Python; every RAG claim carries a traceable source chunk evaluated by the Self-RAG quality gate.
- **UI Screens (`/`, `/workspace`, `/leads`, `/leads/:id`, `/proposals`, `/proposals/:id`, `/reminders`, `/knowledge`, `/team`, `/settings`, `/change-password`)**: Command Center KPIs & charts, AI Workspace (SSE live stages, lead picker, `Summary | Evidence | Tool Telemetry | Raw JSON` tabs), Leads CRM + BANT drawer, Proposals approval + PPTX/DOCX/PDF export + email dispatch, Reminders, org-scoped Knowledge Base, admin-only Team Management, and Settings.

---

## Quick Start (Local Development — SQLite Default)

### Prerequisites
- Python 3.12+
- Node.js 20+

### Linux / macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

alembic upgrade head
python scripts/seed_admin.py

# Terminal 1 — Backend API
GOOGLE_API_KEY='' GROQ_API_KEY='' RAG_STORAGE_BACKEND=memory MCP_USE_MOCK=true LITELLM_LOCAL_MODEL_COST_MAP=true \
  uvicorn fastapi_app:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend Dev Server
cd frontend && npm install && npm run dev
```

### Windows PowerShell
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\seed_admin.py

# Terminal 1 — Backend API (offline deterministic mode)
$env:GOOGLE_API_KEY = " "
$env:GROQ_API_KEY = " "
$env:RAG_STORAGE_BACKEND = "memory"
$env:MCP_USE_MOCK = "true"
$env:LITELLM_LOCAL_MODEL_COST_MAP = "true"
.\.venv\Scripts\python.exe -m uvicorn fastapi_app:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend Dev Server
cd frontend
npm.cmd install
npm.cmd run dev
```

Open `http://127.0.0.1:5173`, register a new workspace account at `/register` (auto-seeds CRM demo leads & `General/` knowledge docs for your organization) or log in with the seeded admin credentials from `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD`.

---

## Roles & Team Management

### Role Permissions (Enforced Server-Side)

| Action | Admin | Manager | Rep |
|---|---|---|---|
| View company leads, proposals, files, reminders | Yes | Yes | Yes |
| Create & edit leads, proposals, uploads | Yes | Yes | Yes |
| Approve or reject proposals, delete records | Yes | Yes | No |
| Create, edit, deactivate team members | Yes | No | No |

### Team Management Workflow (`/team` — Admin Only)
- **Add Member**: Admins create `admin`, `manager`, or `rep` accounts in **Team Management** (`POST /api/v1/auth/users`). Leaving password blank auto-generates a one-time `temporary_password` displayed once at creation.
- **Forced First-Login Password Change**: Users created or reset with a temporary password have `must_change_password=true`. Workspace API endpoints reject calls with `403` and redirect the UI to `/change-password` until updated.
- **Role Changes & Last-Admin Guard**: Admins can update member roles (`PATCH /api/v1/auth/users/{id}`) or deactivate/reactivate accounts. Demoting or deactivating the last active `admin` in an organization is blocked (`409 Conflict`).
- **Session Revocation & Audit Trail**: Changing a password, resetting a member password (`POST /api/v1/auth/users/{id}/reset-password`), or deactivating a member immediately revokes all active refresh tokens for that user and writes an `AuditLog` entry visible in `GET /api/v1/auth/users/audit`.

---

## Key Features & Endpoints

- **Multi-Tenant Authentication & RBAC**: Bcrypt password hashing, 15-minute HS256 JWT access tokens (`Authorization: Bearer` header only — URL query tokens are rejected), rotating SHA-256 HTTP-only refresh cookies, sliding-window IP/email rate limiting (429), DB account lockout (423), and fail-closed production startup check if `SECRET_KEY` is left at its default placeholder.
- **Knowledge Base & Company-Scoped RAG**: Create folders (e.g., `Tata/`, `Windows/`), upload `.md`, `.txt`, `.pdf`, `.docx`, `.csv`, `.json` files or bulk `.zip` archives with magic-byte validation, SHA-256 deduplication, and background chunk ingestion. Prompts mentioning a folder name prioritize evidence from that folder.
- **12-Slide Deterministic PPTX Builder**: Approving a proposal (or clicking **Generate / Regenerate Deck**) invokes allowlisted MCP operations (`create_presentation`, `add_slide`, `add_table`, `add_chart`, `add_notes`, `export_pptx`) via `LocalPresentationAdapter` (`python-pptx`) to produce a themed, versioned `.pptx` deck (`v1`, `v2`, ...) stored cleanly under `data/presentations/`.
- **AI Workspace & Global Search**: Pick a CRM lead, optionally set `requested_seats` and `roi_assumptions`, watch real-time SSE stages, switch across `Summary`, `Evidence`, `Tool Telemetry`, and `Raw JSON` tabs, copy/export outputs, or press `Ctrl+K` / `Cmd+K` anywhere to search leads, proposals, and knowledge documents.

---

## Testing & Verification

```bash
# Offline deterministic pytest suite (Windows PowerShell: use " " instead of "" for keys)
GOOGLE_API_KEY='' GROQ_API_KEY='' RAG_STORAGE_BACKEND=memory MCP_USE_MOCK=true LITELLM_LOCAL_MODEL_COST_MAP=true \
  python -m pytest tests -q

# Backend lint (ruff)
ruff check app fastapi_app.py scripts tests --select E9,F63,F7,F82,F401,F841

# Frontend unit tests, ESLint, and production build
cd frontend && npm test -- --run && npm run lint && npm run build

# Playwright end-to-end verification
cd frontend && npm run e2e

# CLI workflow check (offline)
python -m app.main "Qualify LEAD-001 for our enterprise solution"
python -m app.main "Prepare a proposal for LEAD-001" --auto-approve
```

---

## Docker Compose (API + PostgreSQL/pgvector + Frontend + Optional Redis)

```bash
docker compose up --build
# Include optional Redis service:
docker compose --profile redis up --build
```

- `api` runs `alembic upgrade head` on startup as non-root `appuser`, serves on `http://localhost:8000`, and exposes `/health` and `/ready`.
- `frontend` serves the Vite build via Nginx on `http://localhost:3000`.
- `postgres` uses `pgvector/pgvector:pg16` on port `5432`.

---

## Reminder & Follow-Up System (Phase 1)

```text
Chat ("remind me...") ──► Supervisor (REMINDER) ──► nlp_parser (LLM/Rule + dateparser IST->UTC + CRM match)
                                                              │
UI / POST /api/v1/reminders ──────────────────────────────────┴──► ReminderService (PostgreSQL/SQLite UTC + Audit)
                                                                           │
Worker Tick (60s, Redis NX lock + DB SKIP LOCKED / CAS claim) ◄────────────┘
         ├──► In-App Notification Bell (/api/v1/notifications, 30s poll)
         ├──► Email Delivery (EmailService SMTP / Mock)
         └──► Recurrence (DAILY/WEEKLY/MONTHLY/RRULE) or Backoff Retry -> FAILED
```

### ADR: Scheduler & Locking Choice
The repository runs locally on SQLite or in Docker with PostgreSQL and an optional Redis profile without Celery Beat/APScheduler installed. Phase 1 uses a lightweight asyncio 60-second loop (`ReminderScheduler`, embedded in FastAPI lifespan or runnable standalone via `python -m app.reminders.worker`) paired with an optional distributed Redis tick lock (`REDIS_URL` `SET ... NX EX`) and DB-level atomic claiming (`SELECT ... FOR UPDATE SKIP LOCKED` on PostgreSQL, atomic CAS `processing_token` on SQLite). This prevents double-firing across workers while keeping zero external broker requirement for local development.

### Worker & Environment Variables
- Run standalone worker: `python -m app.reminders.worker` (set `REMINDER_SCHEDULER_ENABLED=false` on the API container if running workers out-of-process).
- Env vars (see `.env.example`): `REDIS_URL`, `REMINDER_SCHEDULER_ENABLED`, `REMINDER_TICK_SECONDS`, `REMINDER_BATCH_SIZE`, `REMINDER_DEFAULT_TIMEZONE` (`Asia/Kolkata`), `REMINDER_MAX_RETRIES` (`3`), `REMINDER_RATE_LIMIT_PER_MINUTE`.

### Reminder & Notification API (`/api/v1`)
- `POST /api/v1/reminders` — Create reminder (validates future `due_at`, rate-limited, audit-logged)
- `GET /api/v1/reminders` — Paginated, sorted list (`status`, `type`, `priority`, `entity_id`, `due_from`, `due_to`, `search`)
- `GET /api/v1/reminders/summary` — Counts (`overdue`, `due_today`, `upcoming_7d`, `total_pending`)
- `GET /api/v1/reminders/{id}` / `PATCH /api/v1/reminders/{id}` / `DELETE /api/v1/reminders/{id}` (soft cancel)
- `POST /api/v1/reminders/{id}/snooze` (`{minutes}` or `{until}`, max 30 days) & `POST /api/v1/reminders/{id}/complete`
- `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`, `POST /api/v1/notifications/read-all`
- `GET /health/scheduler` — Scheduler state and last tick metrics

---

## Unverified External Integrations (In Offline Dev Environment)

- Live Gemini (`GOOGLE_API_KEY`) and Groq (`GROQ_API_KEY`) API calls
- Live PostgreSQL + `pgvector` vector search (`RAG_STORAGE_BACKEND=postgres`)
- External MCP presentation server (`MCP_USE_MOCK=false`)
