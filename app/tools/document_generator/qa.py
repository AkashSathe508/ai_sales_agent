"""Automated QA verifier for generated DOCX and PDF proposals."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from docx import Document

from app.tools.document_generator.pdf_builder import inspect_pdf_metadata
from app.tools.document_generator.schemas import QACheckResult, QAReport
from app.tools.document_generator.sections import DocumentBundle

_PLACEHOLDER_PATTERNS = [
    re.compile(r"\{\{.*?\}\}"),
    re.compile(r"\bTBD\b", re.IGNORECASE),
    re.compile(r"\bLorem\s+ipsum\b", re.IGNORECASE),
    re.compile(r"(?<![A-Za-z0-9_])(?:None|null)(?![A-Za-z0-9_])"),
]
_MARKDOWN_LEAK_RE = re.compile(r"(\*\*|##+|```)")
_INTERNAL_LEAK_RE = re.compile(
    r"\b(langgraph|chromadb|litellm|fastapi|pydantic|sqlite|pgvector|stategraph|"
    r"supervisoragent|qualificationagent|proposalagent|api_key|secret_key)\b",
    re.IGNORECASE,
)
_BANNED_CLAIMS_RE = re.compile(
    r"\b(best\s+in\s+(?:the\s+)?market|100%\s+accuracy|world'?s\s+best)\b",
    re.IGNORECASE,
)


class DocumentQAFailedError(RuntimeError):
    """Raised loudly when generated DOCX/PDF proposal fails automated QA checks."""

    def __init__(self, qa_report: QAReport) -> None:
        self.qa_report = qa_report
        super().__init__(f"Proposal document QA failed: {'; '.join(qa_report.errors)}")


def _extract_docx_text_and_tables(docx_path: Path) -> dict[str, Any]:
    doc = Document(str(docx_path))
    paras = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    h1s = [
        p.text.strip()
        for p in doc.paragraphs
        if p.style and p.style.name == "Heading 1" and p.text.strip()
    ]

    table_texts: list[list[list[str]]] = []
    for tbl in doc.tables:
        rows_data: list[list[str]] = []
        for row in tbl.rows:
            rows_data.append([cell.text.strip() for cell in row.cells])
        table_texts.append(rows_data)

    footer_texts = []
    for sec in doc.sections:
        for p in sec.footer.paragraphs:
            if p.text.strip():
                footer_texts.append(p.text.strip())

    # Count images with alt-text descr attribute
    doc_xml = doc.element.xml
    alt_texts = re.findall(r'descr="([^"]+)"', doc_xml)

    all_table_str = "\n".join(cell for tbl in table_texts for row in tbl for cell in row)
    return {
        "paragraphs": paras,
        "headings_h1": h1s,
        "tables": table_texts,
        "footer_texts": footer_texts,
        "alt_text_count": len(alt_texts),
        "full_text": "\n".join(paras + [all_table_str] + footer_texts),
    }


def _compute_readability_metrics(paragraphs: list[str]) -> dict[str, float]:
    prose = [p for p in paragraphs if len(p.split()) >= 6]
    text = " ".join(prose)
    words = re.findall(r"[A-Za-z0-9']+", text)
    sentences = [s for s in re.split(r"[.!?]+", text) if len(s.strip().split()) >= 2]
    word_count = len(words)
    sent_count = max(len(sentences), 1)
    avg_sentence_len = round(word_count / sent_count, 2)
    max_para_words = max((len(p.split()) for p in prose), default=0)
    return {
        "total_prose_words": word_count,
        "sentence_count": len(sentences),
        "avg_words_per_sentence": avg_sentence_len,
        "max_paragraph_words": max_para_words,
    }


def run_qa_checks(
    bundle: DocumentBundle,
    docx_path: Path,
    pdf_path: Path,
) -> QAReport:
    """Execute strict end-to-end QA verification over both DOCX and PDF outputs."""
    checks: list[QACheckResult] = []
    errors: list[str] = []
    warnings: list[str] = []

    docx_info = _extract_docx_text_and_tables(docx_path)
    pdf_info = inspect_pdf_metadata(pdf_path)
    combined_text = f"{docx_info['full_text']}\n{pdf_info['full_text']}"

    # 1. No unresolved placeholders, None, null, markdown leaks, internal terms, or banned claims
    placeholder_hits: list[str] = []
    for pat in _PLACEHOLDER_PATTERNS:
        placeholder_hits.extend(pat.findall(combined_text))
    md_hits = _MARKDOWN_LEAK_RE.findall(combined_text)
    internal_hits = _INTERNAL_LEAK_RE.findall(combined_text)
    banned_hits = _BANNED_CLAIMS_RE.findall(combined_text)
    clean_ok = not (placeholder_hits or md_hits or internal_hits or banned_hits)
    checks.append(
        QACheckResult(
            name="no_placeholders_or_leaks",
            passed=clean_ok,
            detail=(
                "All text clean"
                if clean_ok
                else f"Leaks detected: placeholders={placeholder_hits[:3]}, md={md_hits[:3]}, "
                f"internal={internal_hits[:3]}, banned={banned_hits[:3]}"
            ),
        )
    )
    if not clean_ok:
        errors.append(checks[-1].detail)

    # 2. Grand total consistency: prose text == summary pricing table == payment schedule sum
    expected_gt_str = bundle.pricing.grand_total_formatted
    expected_gt_val = round(bundle.pricing.grand_total, 2)
    pay_sum = round(sum(ms.amount for ms in bundle.pricing.payment_schedule), 2)

    prose_has_gt = any(expected_gt_str in p for p in docx_info["paragraphs"])
    summary_table_has_gt = any(
        expected_gt_str in cell
        for tbl in docx_info["tables"]
        for row in tbl
        for cell in row
        if any("Grand Total" in c for c in row)
    )
    pdf_has_gt = expected_gt_str in pdf_info["full_text"]
    gt_ok = (
        prose_has_gt
        and summary_table_has_gt
        and pdf_has_gt
        and abs(pay_sum - expected_gt_val) <= 0.02
    )
    checks.append(
        QACheckResult(
            name="grand_total_consistency",
            passed=gt_ok,
            detail=(
                f"Grand total {expected_gt_str} verified across prose, summary table, payment schedule ({pay_sum:.2f}), and PDF"
                if gt_ok
                else f"Grand total mismatch: prose={prose_has_gt}, table={summary_table_has_gt}, pdf={pdf_has_gt}, pay_sum={pay_sum} vs {expected_gt_val}"
            ),
        )
    )
    if not gt_ok:
        errors.append(checks[-1].detail)

    # 3. Page count within 10-14
    page_count = pdf_info["page_count"]
    pages_ok = 10 <= page_count <= 14
    checks.append(
        QACheckResult(
            name="page_count_10_to_14",
            passed=pages_ok,
            detail=f"PDF page count is {page_count} (required 10-14)",
        )
    )
    if not pages_ok:
        errors.append(checks[-1].detail)

    # 4. TOC entries match headings
    h1_normalized = [re.sub(r"^\d+\.\s*", "", h).strip() for h in docx_info["headings_h1"]]
    missing_headings = [
        title
        for title in bundle.section_titles
        if not any(title.lower() == h.lower() for h in h1_normalized)
    ]
    missing_in_pdf = [
        title
        for title in bundle.section_titles
        if title.lower() not in pdf_info["full_text"].lower()
    ]
    toc_ok = not missing_headings and not missing_in_pdf
    checks.append(
        QACheckResult(
            name="toc_matches_headings",
            passed=toc_ok,
            detail=(
                f"All {len(bundle.section_titles)} TOC section headings verified in DOCX and PDF"
                if toc_ok
                else f"Missing headings: docx={missing_headings}, pdf={missing_in_pdf}"
            ),
        )
    )
    if not toc_ok:
        errors.append(checks[-1].detail)

    # 5. Every Requirement ID R# appears in the Module-by-Module Solution table
    solution_tables = [
        tbl
        for tbl in docx_info["tables"]
        if tbl and tbl[0][:4] == ["Module", "What it does", "Requirement covered", "Benefit"]
    ]
    covered_cells = " ".join(row[2] for tbl in solution_tables for row in tbl[1:] if len(row) >= 3)
    req_ids = [r.id for r in bundle.proposal.normalized_requirements]
    missing_reqs = [
        rid for rid in req_ids if not re.search(rf"\b{re.escape(rid)}\b", covered_cells)
    ]
    reqs_ok = len(solution_tables) == 1 and not missing_reqs
    checks.append(
        QACheckResult(
            name="all_requirements_in_solution_table",
            passed=reqs_ok,
            detail=(
                f"All requirements ({', '.join(req_ids)}) appear in Solution Capability Matrix"
                if reqs_ok
                else f"Missing requirements in solution table: {missing_reqs}"
            ),
        )
    )
    if not reqs_ok:
        errors.append(checks[-1].detail)

    # 6. Client name spelled identically everywhere
    canonical_name = bundle.proposal.client.name
    docx_hits = len(re.findall(re.escape(canonical_name), docx_info["full_text"]))
    pdf_hits = len(re.findall(re.escape(canonical_name), pdf_info["full_text"]))
    # Check if case-insensitive occurrences exist that do not match canonical casing
    ci_hits = len(re.findall(re.escape(canonical_name), docx_info["full_text"], re.IGNORECASE))
    client_ok = docx_hits >= 5 and pdf_hits >= 5 and docx_hits == ci_hits
    checks.append(
        QACheckResult(
            name="client_name_consistency",
            passed=client_ok,
            detail=(
                f"'{canonical_name}' appears cleanly ({docx_hits} DOCX, {pdf_hits} PDF occurrences)"
                if client_ok
                else f"Client name inconsistency or insufficient personalization: exact={docx_hits}, ci={ci_hits}, pdf={pdf_hits}"
            ),
        )
    )
    if not client_ok:
        errors.append(checks[-1].detail)

    # 7. Word limits & reading-level check
    narr = bundle.narrative
    word_counts = {
        "exec_problem_summary": len(narr.exec_problem_summary.split()),
        "exec_solution_summary": len(narr.exec_solution_summary.split()),
        "industry_context": len(narr.industry_context.split()),
        "needs_narrative": len(narr.needs_narrative.split()),
        "solution_overview": len(narr.solution_overview.split()),
    }
    over_limits = {k: v for k, v in word_counts.items() if v > 95}
    readability = _compute_readability_metrics(docx_info["paragraphs"])
    words_ok = not over_limits and readability["max_paragraph_words"] <= 105
    if readability["avg_words_per_sentence"] > 28:
        warnings.append(
            f"Average sentence length is slightly high ({readability['avg_words_per_sentence']} words)"
        )
    checks.append(
        QACheckResult(
            name="word_limits_and_readability",
            passed=words_ok,
            detail=(
                f"Narrative word limits respected (avg {readability['avg_words_per_sentence']} words/sentence, "
                f"max paragraph {readability['max_paragraph_words']} words)"
                if words_ok
                else f"Word limit exceeded: {over_limits}, max_paragraph={readability['max_paragraph_words']}"
            ),
        )
    )
    if not words_ok:
        errors.append(checks[-1].detail)

    # 8. PDF opens, fonts embedded, file size < 5 MB
    pdf_size_bytes = pdf_info["file_size_bytes"]
    max_bytes = 5 * 1024 * 1024
    fonts_embedded = len(pdf_info["embedded_fonts"]) > 0
    size_ok = 1024 < pdf_size_bytes < max_bytes
    pdf_ok = fonts_embedded and size_ok and page_count > 0
    checks.append(
        QACheckResult(
            name="pdf_integrity_fonts_size",
            passed=pdf_ok,
            detail=(
                f"PDF readable ({page_count} pages, {pdf_size_bytes / 1024:.1f} KB < 5 MB, "
                f"embedded fonts={pdf_info['embedded_fonts']})"
            ),
        )
    )
    if not pdf_ok:
        errors.append(checks[-1].detail)

    # 9. Accessibility alt text check for embedded figures
    alt_ok = docx_info["alt_text_count"] >= 4
    checks.append(
        QACheckResult(
            name="figures_have_alt_text",
            passed=alt_ok,
            detail=f"DOCX contains {docx_info['alt_text_count']} figure alt-text descriptions",
        )
    )
    if not alt_ok:
        warnings.append("Fewer than 4 figure alt-text attributes detected in DOCX")

    metrics = {
        "page_count": page_count,
        "docx_size_bytes": docx_path.stat().st_size,
        "pdf_size_bytes": pdf_size_bytes,
        "embedded_fonts": pdf_info["embedded_fonts"],
        "declared_fonts": pdf_info["declared_fonts"],
        "narrative_word_counts": word_counts,
        **readability,
    }
    return QAReport(
        passed=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        metrics=metrics,
        checks=checks,
    )
