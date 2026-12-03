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
