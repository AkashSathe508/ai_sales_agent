# Client-Facing Proposal Document & PDF Generator

Generates editable `.docx` (`python-docx`) and print-ready `.pdf` (`LibreOffice headless` with embedded-font `ReportLab` fallback) B2B sales proposals calibrated to **10–14 A4 pages**, backed by deterministic commercial/ROI calculators, 200 DPI `matplotlib` figures, and automated QA verification.

## Stack

- **`python-docx`**: Editable master DOCX with A4 1-inch margins, Calibri typography, repeating table headers (`w:tblHeader`), XML `PAGE`/`NUMPAGES` footers (`Confidential | {Company} | Page X of Y`), suppressed cover page numbering, native Word TOC field, and alt-text figures.
- **`LibreOffice` / `ReportLab` + `pypdf`**: Converts `.docx` via `soffice --headless --convert-to pdf` when installed; automatically falls back to an A4 `ReportLab` two-pass TOC build with embedded TrueType fonts (`Calibri` / `DejaVuSans`) from the exact same validated `DocumentBundle`.
- **`matplotlib`**: Generates 200 DPI PNG architecture diagrams, 6-step workflow diagrams, week-wise Gantt charts, and 12/24/36-month ROI trajectory charts.
- **`Jinja2` + `Pydantic`**: Schema validation (`ProposalInput`) and strict prose sanitization (never delegates math, discounts, taxes, or dates to an LLM).

## CLI Quickstart (Sample Client)

Run directly against the bundled fixture [`sample_proposal_input.json`](./sample_proposal_input.json) (`Vanguard Logistics Pvt. Ltd.`):

```powershell
python -m app.tools.document_generator.generator
```

Outputs are saved under:

```text
outputs/proposals/{company_slug}/{proposal_id}_v{n}.docx
outputs/proposals/{company_slug}/{proposal_id}_v{n}.pdf
```

## FastAPI Endpoints

- `POST /api/v1/proposals/generate` (alias: `POST /proposals/generate`): Validates a `ProposalInput` JSON payload (returns `422` with clear field errors if mandatory fields are missing), generates `.docx` + `.pdf`, runs QA checks, and returns paths, download URLs, calculated pricing/ROI, and `qa_report`.
- `POST /api/v1/proposals/{proposal_id}/documents`: Generates versioned `.docx` + `.pdf` documents from an approved CRM proposal stored in SQLite/PostgreSQL.
- `GET /api/v1/proposals/{proposal_id}/document/download?format=pdf|docx&version={n}`: Tenant-isolated binary download endpoint.

## Automated QA Checks (`QAReport`)

Every generation run executes automated verification (`run_qa_checks`) and fails loudly on violations:
1. No unresolved placeholders (`{{...}}`, `TBD`, `None`, `null`) or markdown/internal stack leaks.
2. Grand total matches identically across body prose, pricing summary table, milestone payment schedule sum, and PDF text.
3. PDF page count strictly within `10–14` pages.
4. TOC headings match DOCX H1 headings and appear cleanly in PDF.
5. Every requirement ID (`R1`, `R2`, ...) appears in the Solution Capability Matrix.
6. Client name spelled identically across DOCX and PDF.
7. Narrative word limits & readability bounds respected.
8. PDF opens cleanly via `pypdf`, fonts embedded, file size `< 5 MB`.
9. Embedded figures carry accessibility alt-text metadata.
