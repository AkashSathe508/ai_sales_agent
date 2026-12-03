# Task Log — Frontend / Backend Integration and QA

Main task: connect the React frontend to the FastAPI/LangGraph backend, repair defects found in the repo, perform QA checks, and improve production readiness. Updated during implementation.

## Progress

- [x] 2026-11-20 — Repository inventory: React/Vite frontend, FastAPI adapter (`fastapi_app.py`), LangGraph workflow (`app/main.py`), existing pytest suite, no repository `AGENTS.md` found.
- [x] 2026-11-20 — Fixed API run request validation (3–2,000 characters), removed simulated agent success fallback, returned meaningful backend errors, and replaced wildcard credentialed CORS with configurable `CORS_ORIGINS` (safe localhost defaults).
- [x] 2026-11-20 — Workspace now calls `/health` and the live agent endpoint, sends snake_case request fields, unwraps the response, and surfaces errors. Removed fake-run fallback data and corrected actual intent/decision rendering; missing numbers no longer display invented values.
- [x] 2026-11-20 — Leads, customers, proposals, documents, and activities views now load API data with loading/error states. Document upload is clearly disabled because the backend does not implement it.
- [x] 2026-11-20 — Approval queue now reads proposal records from the API and persists approve/reject decisions; “request changes” is identified as unsupported by the current API.
- [x] 2026-11-20 — Activities view reads the activities API; removed unused local activity fixture data.
- [x] 2026-11-20 — `python -m py_compile fastapi_app.py`: passed.
- [x] 2026-11-20 — Final `npm run build`: passed; large-chunk advisory remains.
- [ ] Install the project's Python dependencies in an available environment and rerun the backend suite; current environment lacks `litellm`, `structlog`, and other declared packages.
- [x] 2026-11-20 — Follow-up QA: corrected agent workflow failures that were mislabeled as HTTP 422; only schema validation should return 422, while an accepted request that fails during execution returns 503 and logs the backend error. Frontend now normalizes the request contract and displays FastAPI validation details.
- [x] 2026-11-20 — Follow-up QA: accepted both camelCase and snake_case API fields for compatibility with an already-running/older frontend, declared FastAPI/Uvicorn in both backend dependency manifests, and added a working seeded-lead sample request plus frontend/API setup instructions to README.
- [ ] Replace remaining demo data in dashboard, lead/customer/proposal detail pages, and Intelligence page; these pages remain outside the completed API wiring.

## QA Findings

| ID | Severity | Finding | Status |
|---|---|---|---|
| QA-01 | High | Workspace expected an agent result at top level but API wraps it under `result`. | Fixed — response envelope unwrapped |
| QA-02 | High | Agent endpoint returned fabricated success after workflow failures. | Fixed — workflow failures return HTTP errors |
| QA-03 | Medium | `HEAD /docs` with `no-cors` was used as backend health. | Fixed — UI checks `/health` via API client |
| QA-04 | High | CORS allowed every origin together with credentials. | Fixed — configurable allowlist, localhost defaults |
| QA-05 | High | Leads/customers/proposals/activities/approvals used local fixture data. | Fixed — API-backed; unsupported request-changes action is called out |
| QA-06 | Medium | Document upload UI called an endpoint absent from the backend. | Fixed — control disabled and limitation stated |
| QA-07 | Medium | Result panels showed invented metrics when the backend omitted values. | Fixed — render unavailable values without fake metrics |
| QA-08 | Medium | Frontend production bundle exceeds Vite's 500 kB chunk warning threshold. | Open — build succeeds; code splitting recommended |
| QA-09 | High | Dashboard and several detail/intelligence screens still present hard-coded demo data. | Open |
| QA-10 | High | Backend uses process-local dictionaries for run/CRM/proposal state and has no authentication/authorization. | Open — requires infrastructure and identity decisions |
| QA-11 | High | Internal agent exceptions were translated into HTTP 422, obscuring the distinction between invalid input and unavailable workflow dependencies. | Fixed — returns 503 and logs internal error details |
| QA-12 | High | Older clients sending camelCase organization/user/approval fields were not accepted by the request model. | Fixed — request schema accepts both naming styles |

- [x] 2026-12-03 — Phase 1 (Auth, Users & Tenancy): Replaced header auth with JWT access tokens + rotating SHA-256 refresh cookies, bcrypt passwords, sliding-window rate limit + DB lockout, Settings user management, and DB-backed `SQLCRMRepository`.
- [x] 2026-12-03 — Phase 2 (Knowledge Base): Added org-scoped company folders, multi-format uploads (PDF/DOCX/CSV/MD/TXT/JSON) & ZIP import, sha256 dedupe, company-scoped RAG priority search, and two-pane Knowledge UI.
- [x] 2026-12-03 — Phase 3 (Pipeline Fixes B1–B18): Wired singleton `SalesWorkflowEngine` + `RAGTool`, scored keyword/regex router, `extract_deal_params` (seats/term/budget), `roi_assumptions`, clarification gating, `auto_approve` sync, `OutputGuardrails` enforcement, `request-changes` state, unified `SalesPilot AI` branding, and structured API errors.
- [x] 2026-12-03 — Phase 4 (12-Slide Deck Builder & Versioning): Built deterministic 12-slide themed PPTX deck via allowlisted MCP ops (`add_table`, `add_chart`, `add_notes`, `add_slide`), `PresentationRecord` versioning, `/presentation` metadata + `/presentation/download`, and `ProposalDetails` deck controls & slide preview.
- [x] 2026-12-03 — Phase 5 (Modern UI, Global Search & Command Center): Extended `/api/v1/dashboard/summary` and added `/api/v1/search`, upgraded `Dashboard.jsx` (time-aware greeting, KPIs, Recharts charts, recent runs & activities), added `CommandPalette.jsx` (`Ctrl/Cmd+K`), live sidebar pending badge, FOUC-free theme script + OS listener, and Workspace lead picker / ROI & seat overrides / `Summary|Evidence|Tool Telemetry|Raw JSON` tabs / copy & JSON export.
- [x] 2026-12-03 — Phase 6 (Production Readiness): Added `/ready` probe and structured `X-Request-ID` request middleware in `fastapi_app.py`, hardened `Dockerfile.api` (non-root `appuser` + healthcheck), `frontend/Dockerfile`, `docker-compose.yml` (healthchecks + optional `redis` profile), added `Makefile`, updated `.github/workflows/ci.yml`, `.env.example`, `scripts/rag_db.py`, and `README.md`.

## Test Runs

- 2026-12-03 — Full backend suite (`$env:GOOGLE_API_KEY=' '; $env:GROQ_API_KEY=' '; $env:RAG_STORAGE_BACKEND='memory'; $env:MCP_USE_MOCK='true'; $env:LITELLM_LOCAL_MODEL_COST_MAP='true'; .venv\Scripts\python.exe -m pytest tests -q`): **69 passed, 0 failed** in 38.05s.
- 2026-12-03 — Frontend production build (`cd frontend && npm.cmd run build`): **passed** in 5.26s (`index` 62.87 kB, largest chunk `recharts` 395.55 kB, all chunks < 500 kB).
- 2026-12-03 — Playwright browser E2E (`cd frontend && npm.cmd run e2e`): **passed** (exit 0) across checks `(a)`–`(h)`: registration/greeting/charts, Knowledge Base `Tata` folder upload & indexing, `Ctrl+K` global search, 50-seat Tata proposal + Result Tabs + Intelligence routing, Approve -> 12-slide preview -> `.pptx` download -> reload persistence via refresh cookie, Leads drawer/deep-link, `360`/`768`/`1280` light & dark responsive check, and Settings + offline error state.
- 2026-12-03 — SQLite Alembic migrations (`alembic upgrade head`): **passed** (exit 0).
- 2026-12-03 — Docker Compose validation (`docker compose config -q`): **passed** (exit 0).
- 2026-12-03 — Forbidden-string scan across `app/`, `frontend/src/`, `scripts/`: **0 matches** for `Sarah Chen`, `/tmp/sales`, and `2 Pending`.

## Scope Notes

- **Verified offline**: Multi-tenant JWT + HTTP-only refresh rotation + RBAC, SQLite + Alembic migrations `0001`–`0005`, DB-backed `SQLCRMRepository`, company-folder Knowledge Base uploads & RAG priority retrieval, scored router + deal param extraction + guardrails, deterministic 12-slide PPTX versioning/download, `/ready` + structured HTTP request logging, React 18 UI (`360`/`768`/`1280`, light/dark, zero post-login console/page errors).
- **Not run / unverified (external dependencies unavailable in this environment)**:
  - Live Gemini (`GOOGLE_API_KEY`) and Groq (`GROQ_API_KEY`) LLM/embedding calls.
  - Live PostgreSQL + `pgvector` database (`RAG_STORAGE_BACKEND=postgres`, `DATABASE_URL`).
  - External MCP presentation server (`MCP_USE_MOCK=false`).
  - `docker compose build` / `docker compose up` (Docker Desktop daemon not running locally) and `ruff` linter (`ruff` not installed in `.venv`).
