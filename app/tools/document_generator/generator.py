"""End-to-end orchestrator for validating input, computing financials, rendering charts, building DOCX & PDF, and running QA."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import tempfile
from pathlib import Path
from typing import Any

from app.observability.logging import get_logger

PROJECT_ROOT = Path(__file__).resolve().parents[3]
from app.tools.document_generator.calculators import (
    calculate_pricing,
    calculate_roi,
    calculate_valid_until,
)
from app.tools.document_generator.charts import (
    build_implementation_phases,
    generate_architecture_diagram,
    generate_gantt_chart,
    generate_roi_chart,
    generate_user_journey_diagram,
)
from app.tools.document_generator.content import generate_narrative
from app.tools.document_generator.docx_builder import DocxProposalBuilder
from app.tools.document_generator.pdf_builder import build_proposal_pdf
from app.tools.document_generator.qa import DocumentQAFailedError, run_qa_checks
from app.tools.document_generator.schemas import (
    DocumentGenerationResult,
    ProposalInput,
    validate_proposal_input,
)
from app.tools.document_generator.sections import build_document_bundle

logger = get_logger(__name__)


def next_version_for_proposal(proposal_dir: Path, proposal_id: str) -> int:
    """Return next available version number v{n} under a company output folder."""
    if not proposal_dir.exists():
        return 1
    pattern = re.compile(rf"^{re.escape(proposal_id)}_v(\d+)\.(?:docx|pdf)$", re.IGNORECASE)
    versions: list[int] = []
    for entry in proposal_dir.iterdir():
        m = pattern.match(entry.name)
        if m:
            versions.append(int(m.group(1)))
    return (max(versions) + 1) if versions else 1


def find_proposal_document_paths(
    outputs_root: Path,
    proposal_id: str,
    doc_format: str = "pdf",
    version: int | None = None,
) -> Path | None:
    """Locate a generated DOCX or PDF file across company output folders by proposal_id."""
    ext = doc_format.lower().lstrip(".")
    if ext not in {"docx", "pdf"} or not outputs_root.exists():
        return None

    if version is not None:
        target_name = f"{proposal_id}_v{version}.{ext}"
        for match in outputs_root.rglob(target_name):
            if match.is_file():
                return match
        return None

    pattern = re.compile(rf"^{re.escape(proposal_id)}_v(\d+)\.{ext}$", re.IGNORECASE)
    best: tuple[int, Path] | None = None
    for match in outputs_root.rglob(f"{proposal_id}_v*.{ext}"):
        m = pattern.match(match.name)
        if m and match.is_file():
            ver = int(m.group(1))
            if best is None or ver > best[0]:
                best = (ver, match)
    return best[1] if best else None


class ProposalDocumentGenerator:
    """Orchestrates validated input -> deterministic math -> narrative -> charts -> DOCX -> PDF -> QA."""

    def __init__(self, outputs_root: Path | None = None) -> None:
        self.outputs_root = outputs_root or (PROJECT_ROOT / "outputs" / "proposals")

    async def generate(
        self,
        payload: dict[str, Any] | ProposalInput,
        *,
        use_llm: bool = True,
        strict_qa: bool = True,
        auto_increment_version: bool = False,
    ) -> DocumentGenerationResult:
        """Validate ProposalInput, build DOCX + PDF, run QA checks, and return paths + QAReport."""
        proposal = validate_proposal_input(payload)

        # Deterministic commercial & ROI computations (never performed by LLM)
        pricing = calculate_pricing(proposal.pricing)
        roi = calculate_roi(proposal.roi_inputs, pricing)
        valid_until = calculate_valid_until(proposal.proposal_date, proposal.validity_days)

        # Narrative generation (Jinja2 + optional schema-constrained LLM prose without numbers)
        narrative = await generate_narrative(
            proposal,
            pricing,
            roi,
            valid_until.isoformat(),
            use_llm=use_llm,
        )
        phases = build_implementation_phases(proposal.selected_solution.timeline_weeks)

        company_dir = self.outputs_root / proposal.company_slug
        company_dir.mkdir(parents=True, exist_ok=True)
        version = (
            next_version_for_proposal(company_dir, proposal.proposal_id)
            if auto_increment_version
            else proposal.version
        )
        proposal.version = version

        stem = f"{proposal.proposal_id}_v{version}"
        docx_path = company_dir / f"{stem}.docx"
        pdf_path = company_dir / f"{stem}.pdf"

        with tempfile.TemporaryDirectory(prefix="doc_charts_") as tmp_dir:
            tmp = Path(tmp_dir)
            chart_paths = {
                "architecture": str(generate_architecture_diagram(proposal, tmp / "arch.png")),
                "journey": str(
                    generate_user_journey_diagram(
                        narrative.user_journey_steps, proposal.client.name, tmp / "journey.png"
                    )
                ),
                "gantt": str(
                    generate_gantt_chart(
                        phases,
                        proposal.selected_solution.timeline_weeks,
                        proposal.client.name,
                        tmp / "gantt.png",
                    )
                ),
                "roi": str(generate_roi_chart(roi, proposal.client.name, tmp / "roi.png")),
            }

            bundle = build_document_bundle(
                proposal=proposal,
                pricing=pricing,
                roi=roi,
                narrative=narrative,
                phases=phases,
                chart_paths=chart_paths,
            )

            DocxProposalBuilder(bundle).build(docx_path)
            pdf_path, pdf_engine = build_proposal_pdf(bundle, docx_path, pdf_path)
            qa_report = run_qa_checks(bundle, docx_path, pdf_path)

        logger.info(
            "Generated proposal documents",
            proposal_id=proposal.proposal_id,
            version=version,
            company_slug=proposal.company_slug,
            pdf_engine=pdf_engine,
            page_count=qa_report.metrics.get("page_count"),
            qa_passed=qa_report.passed,
        )

        if strict_qa and not qa_report.passed:
            raise DocumentQAFailedError(qa_report)

        return DocumentGenerationResult(
            proposal_id=proposal.proposal_id,
            version=version,
            company_slug=proposal.company_slug,
            docx_path=str(docx_path),
            pdf_path=str(pdf_path),
            docx_size_bytes=docx_path.stat().st_size,
            pdf_size_bytes=pdf_path.stat().st_size,
            page_count=int(qa_report.metrics.get("page_count", 0)),
            pdf_engine=pdf_engine,
            qa_report=qa_report,
            pricing=pricing,
            roi=roi,
        )


def _cli() -> None:
    parser = argparse.ArgumentParser(
        description="Generate client-facing DOCX + PDF proposal from JSON."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).with_name("sample_proposal_input.json"),
        help="Path to ProposalInput JSON payload",
    )
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Allow optional structured LLM prose generation (defaults to offline Jinja2 templates)",
    )
    args = parser.parse_args()

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    gen = ProposalDocumentGenerator()
    result = asyncio.run(gen.generate(payload, use_llm=args.use_llm, strict_qa=True))
    print(json.dumps(result.model_dump(), indent=2))


if __name__ == "__main__":
    _cli()
