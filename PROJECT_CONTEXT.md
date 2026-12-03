# AI Sales Intelligence & Proposal Automation Platform — Project Context

## 1. System Overview

This platform integrates a multi-agent Python backend (FastAPI + LangGraph + LiteLLM + Hybrid RAG + MCP) with a 5-screen React (JSX) frontend. It automates lead qualification, sales intelligence synthesis, and enterprise proposal generation with deterministic ROI and catalog pricing.

```
USER
  │
  ▼
React Frontend (Vite + Tailwind + TanStack Query + React.lazy)
  │  5 Screens: Command Center | AI Workspace | Leads | Proposals | Knowledge
  ▼ (REST + SSE /api/v1/*)
FastAPI Backend (fastapi_app.py on Port 8000, APIAuthMiddleware)
  │
  ├── SQLAlchemy Persistence (SQLite default / PostgreSQL via DATABASE_URL)
  │     └── agent_runs, proposals, approval_history, activity_events, tool_calls
  ├── CRMService (MockCRMAdapter: LEAD-001, LEAD-002, CUSTOMER-001)
  ├── PresentationTool (LocalPresentationAdapter -> .pptx via python-pptx)
  └── LangGraph StateGraph (app/graph/workflow.py)
        ├── Input Guardrails
        ├── Supervisor Agent (intent routing)
        ├── Qualification | Sales Intelligence | Proposal Agents
        ├── Approval Checkpoint
        └── Output Guardrails
```

## 2. Frontend Architecture (JavaScript / JSX Only)

- **Stack**: React 18, Vite 6, Tailwind CSS, TanStack Query v5, React Router v6 (`React.lazy` route splitting + Vite `manualChunks`), Lucide icons, Axios + Fetch SSE.
- **5 Navigation Screens**:
  1. **Command Center (`/`)**: 4 KPI cards (`open_leads`, `proposals`, `pending_approvals`, `average_roi_percentage`), "Awaiting your approval" list, recent runs, and 3 prompt shortcuts — all from `GET /api/v1/dashboard/summary`.
  2. **AI Workspace (`/workspace`)**: Live SSE stage timeline (`POST /api/v1/agent/run/stream`), routing card, polymorphic `StructuredResultCard` (Proposal, Qualification, and Sales Intelligence variants), tool telemetry, evidence citations, inline Approve / Download PPTX bar, and Run History drawer (`GET /api/v1/agent/runs`).
  3. **Leads (`/leads`)**: Filterable CRM table + right-side Lead Details & BANT scorecard drawer with deep-links into AI Workspace.
  4. **Proposals (`/proposals`, `/proposals/:id`)**: Status tabs (`All`, `Pending approval`, `Approved`, `Rejected`), detail page with ROI, pricing, implementation timeline, evidence, approval history, approve/reject controls, and `.pptx` download.
  5. **Knowledge (`/knowledge`)**: Read-only document list + chunk viewer (`GET /api/v1/documents`, `GET /api/v1/documents/{name}/chunks`).

## 3. Verified vs. Unverified Components

- **Verified Offline**:
  - Deterministic ROI (`app/tools/roi`) and catalog pricing (`app/tools/pricing`), guardrails (`app/guardrails`), `InMemoryDocumentStore` + BM25 RAG, `MockCRMAdapter`, `LocalPresentationAdapter` (`.pptx`), SQLite persistence + Alembic `0002_api_persistence`, FastAPI persistence & golden-path E2E tests (`tests/integration/test_golden_path_e2e.py`), and `npm run build` (< 500 kB chunks).
- **Unverified (Requires External Services)**:
  - Live Gemini (`GOOGLE_API_KEY`) and Groq (`GROQ_API_KEY`) LLM/embedding calls.
  - Live PostgreSQL + `pgvector` database (`RAG_STORAGE_BACKEND=postgres`, `DATABASE_URL`).
  - External MCP presentation server (`MCP_USE_MOCK=false`).
