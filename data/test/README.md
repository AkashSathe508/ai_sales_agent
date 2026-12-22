# Test Company Bundle — OrionCloud Systems

Synthetic company documents inside `data/test/OrionCloud/` to test every Knowledge Base ingestion format, folder-scoped RAG retrieval, lead qualification, proposal generation, and 12-slide PPTX export.

## Files Included
- `OrionCloud/company_profile.md` (`.md` account profile & buying committee)
- `OrionCloud/case_study_orioncloud.md` (`.md` 90-day pilot metrics & ROI outcomes)
- `OrionCloud/implementation_roadmap.txt` (`.txt` 6-week SSO/CRM rollout plan)
- `OrionCloud/roi_baseline_metrics.csv` (`.csv` regional baseline headcount & cost data)
- `OrionCloud/lead_and_deal_context.json` (`.json` structured lead & objection context)
- `OrionCloud/security_and_compliance_brief.docx` (`.docx` SOC 2 & tenant isolation brief)
- `orioncloud_bundle.zip` (ready-to-import archive creating the `OrionCloud` folder automatically)

## How to Test in the App
1. **Knowledge Base (`/knowledge`)**:
   - Click **Import Zip** and upload `data/test/orioncloud_bundle.zip` (creates the `OrionCloud` folder and indexes all 6 files), **or** type `OrionCloud` in *"Or new company folder"* and drag-and-drop files from `data/test/OrionCloud/`.
   - Inspect **View Chunks** and **Preview** on each indexed document.
2. **Leads (`/leads`)**:
   - Click **Add Lead** and create a lead for `OrionCloud Systems Inc.` (e.g. contact `Marcus Patel`, industry `Cloud Infrastructure & FinOps`, budget `$75,000 - $120,000`), or test directly with seeded `LEAD-001`.
3. **AI Workspace (`/workspace`)**:
   - Try Intelligence routing: `"What competitive advantages and pilot results do we have for OrionCloud?"`
   - Try Proposal generation: `"Prepare a proposal for LEAD-001 for 60 seats using the OrionCloud case study"` (or substitute the new Lead ID you created).
   - Check the **Evidence** tab for `OrionCloud` citations, approve in **Proposals**, and download the generated 12-slide `.pptx`.

---

## Test Bundle 2 — ApexHealth Diagnostics (`apexhealth_bundle.zip`)

Synthetic Healthcare SaaS bundle inside `data/test/ApexHealth/` covering **all 6 supported Knowledge Base ingestion formats** (`.md`, `.txt`, `.pdf`, `.docx`, `.csv`, `.json`).

### Files Included
- `ApexHealth/company_profile.md` (`.md` account profile & buying committee)
- `ApexHealth/case_study_apexhealth.md` (`.md` 90-day pilot metrics & ROI outcomes)
- `ApexHealth/hipaa_soc2_architecture.pdf` (`.pdf` HIPAA & SOC 2 security architecture brief)
- `ApexHealth/implementation_roadmap.txt` (`.txt` 6-week enterprise rollout plan)
- `ApexHealth/roi_baseline_metrics.csv` (`.csv` regional baseline headcount & cost data)
- `ApexHealth/lead_and_deal_context.json` (`.json` structured lead & objection context)
- `ApexHealth/security_and_compliance_brief.docx` (`.docx` tenant isolation & deterministic guardrails brief)
- `apexhealth_bundle.zip` (ready-to-import archive creating the `ApexHealth` folder automatically)

### How to Test
- **Knowledge Base (`/documents`)**: Click **Import Zip** and upload `data/test/apexhealth_bundle.zip` (creates the `ApexHealth` folder and indexes all 7 files).
- **AI Workspace (`/workspace`)**:
  - `"What security controls and pilot outcomes do we have for ApexHealth Diagnostics?"`
  - `"Prepare a proposal for LEAD-001 for 75 seats referencing the ApexHealth case study"`

---

## Test Bundle 3 — NovaRetail Commerce (`novaretail_bundle.zip`)

Synthetic Enterprise Retail & E-Commerce bundle inside `data/test/NovaRetail/` covering **all 6 supported Knowledge Base ingestion formats** (`.md`, `.txt`, `.pdf`, `.docx`, `.csv`, `.json`).

### Files Included
- `NovaRetail/company_profile.md` (`.md` account profile & buying committee)
- `NovaRetail/case_study_novaretail.md` (`.md` 90-day pilot metrics & ROI outcomes)
- `NovaRetail/erp_integration_architecture.pdf` (`.pdf` ERP integration & GDPR architecture brief)
- `NovaRetail/implementation_roadmap.txt` (`.txt` 6-week enterprise rollout plan)
- `NovaRetail/roi_baseline_metrics.csv` (`.csv` regional baseline headcount & cost data)
- `NovaRetail/lead_and_deal_context.json` (`.json` structured lead & objection context)
- `NovaRetail/security_and_gdpr_brief.docx` (`.docx` GDPR tenant isolation & deterministic guardrails brief)
- `novaretail_bundle.zip` (ready-to-import archive creating the `NovaRetail` folder automatically)

### How to Test
- **Knowledge Base (`/documents`)**: Click **Import Zip** and upload `data/test/novaretail_bundle.zip` (creates the `NovaRetail` folder and indexes all 7 files).
- **AI Workspace (`/workspace`)**:
  - `"What GDPR tenant isolation controls, ERP architecture, and pilot outcomes do we have for NovaRetail?"`
  - `"Prepare a 90-seat enterprise proposal for NovaRetail using the case study and 6-week implementation roadmap."`
