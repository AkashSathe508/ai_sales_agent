"""PDF proposal generator: LibreOffice docx->pdf primary converter with embedded-font ReportLab fallback."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import matplotlib
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    Image,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

from app.observability.logging import get_logger
from app.tools.document_generator.calculators import format_currency
from app.tools.document_generator.sections import DocumentBundle

logger = get_logger(__name__)

_FONT_REGULAR = "ProposalSans"
_FONT_BOLD = "ProposalSans-Bold"
_FONT_ITALIC = "ProposalSans-Italic"


def _resolve_and_register_fonts() -> tuple[str, str, str]:
    """Register embeddable TrueType fonts (Calibri on Windows or DejaVuSans bundled with matplotlib)."""
    if _FONT_REGULAR in pdfmetrics.getRegisteredFontNames():
        return _FONT_REGULAR, _FONT_BOLD, _FONT_ITALIC

    mpl_ttf_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    win_fonts_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    linux_dejavu = Path("/usr/share/fonts/truetype/dejavu")

    candidates = [
        (
            win_fonts_dir / "calibri.ttf",
            win_fonts_dir / "calibrib.ttf",
            win_fonts_dir / "calibrii.ttf",
        ),
        (
            mpl_ttf_dir / "DejaVuSans.ttf",
            mpl_ttf_dir / "DejaVuSans-Bold.ttf",
            mpl_ttf_dir / "DejaVuSans-Oblique.ttf",
        ),
        (
            linux_dejavu / "DejaVuSans.ttf",
            linux_dejavu / "DejaVuSans-Bold.ttf",
            linux_dejavu / "DejaVuSans-Oblique.ttf",
        ),
    ]

    for reg_p, bold_p, ital_p in candidates:
        if reg_p.exists() and bold_p.exists():
            pdfmetrics.registerFont(TTFont(_FONT_REGULAR, str(reg_p)))
            pdfmetrics.registerFont(TTFont(_FONT_BOLD, str(bold_p)))
            italic_src = str(ital_p if ital_p.exists() else reg_p)
            pdfmetrics.registerFont(TTFont(_FONT_ITALIC, italic_src))
            registerFontFamily(
                _FONT_REGULAR,
                normal=_FONT_REGULAR,
                bold=_FONT_BOLD,
                italic=_FONT_ITALIC,
                boldItalic=_FONT_BOLD,
            )
            return _FONT_REGULAR, _FONT_BOLD, _FONT_ITALIC

    return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"


class _NumberedProposalCanvas(canvas.Canvas):
    """Canvas that suppresses page number on cover page (page 1) and renders running header + Page X of Y on 2+."""

    def __init__(
        self,
        *args,
        company_name: str = "SalesPilot AI",
        client_name: str = "",
        version: int = 1,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []
        self._company_name = company_name
        self._client_name = client_name
        self._version = version

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        font_reg, font_bold, _ = _resolve_and_register_fonts()
        for idx, state in enumerate(self._saved_page_states, start=1):
            self.__dict__.update(state)
            if idx > 1:
                self._draw_running_chrome(idx, total_pages, font_reg, font_bold)
            super().showPage()
        super().save()

    def _draw_running_chrome(
        self, page_num: int, total_pages: int, font_reg: str, font_bold: str
    ) -> None:
        width, height = A4
        margin = 1.0 * inch
        self.saveState()

        # Running Header (pages 2+)
        y_hdr = height - 0.62 * inch
        self.setFont(font_bold, 8.5)
        self.setFillColor(colors.HexColor("#312E81"))
        self.drawString(margin, y_hdr, f"{self._company_name}  |  Proposal for {self._client_name}")
        self.setFont(font_reg, 8.5)
        self.setFillColor(colors.HexColor("#475569"))
        self.drawRightString(width - margin, y_hdr, f"Version {self._version}.0")
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(margin, y_hdr - 5, width - margin, y_hdr - 5)

        # Running Footer (pages 2+): "Confidential | {Company} | Page X of Y"
        y_ftr = 0.55 * inch
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.line(margin, y_ftr + 11, width - margin, y_ftr + 11)
        self.setFont(font_reg, 8.5)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawCentredString(
            width / 2.0,
            y_ftr,
            f"Confidential | {self._company_name} | Page {page_num} of {total_pages}",
        )
        self.restoreState()


class _ProposalDocTemplate(BaseDocTemplate):
    """Two-pass DocTemplate populating TableOfContents automatically from H1/H2 headings."""

    def __init__(self, filename: str, **kwargs):
        super().__init__(filename, **kwargs)
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="main_frame",
            topPadding=0,
            bottomPadding=0,
            leftPadding=0,
            rightPadding=0,
        )
        self.addPageTemplates(
            [
                PageTemplate(id="Cover", frames=[frame]),
                PageTemplate(id="Body", frames=[frame]),
            ]
        )

    def afterFlowable(self, flowable: Any) -> None:
        if isinstance(flowable, Paragraph):
            style_name = flowable.style.name
            text = flowable.getPlainText()
            if style_name == "ProposalH1":
                self.notify("TOCEntry", (0, text, self.page))


def _try_libreoffice_convert(docx_path: Path, pdf_path: Path) -> bool:
    """Convert DOCX to PDF with LibreOffice headless if installed on the system."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return False

    try:
        proc = subprocess.run(
            [
                soffice,
                "--headless",
                "--norestore",
                "--convert-to",
                "pdf",
                "--outdir",
                str(pdf_path.parent),
                str(docx_path),
            ],
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        expected_pdf = pdf_path.parent / f"{docx_path.stem}.pdf"
        if proc.returncode == 0 and expected_pdf.exists():
            if expected_pdf.resolve() != pdf_path.resolve():
                shutil.move(str(expected_pdf), str(pdf_path))
            return pdf_path.exists() and pdf_path.stat().st_size > 1024
        logger.warning(
            "LibreOffice PDF conversion fell back to ReportLab",
            rc=proc.returncode,
            stderr=proc.stderr[:250],
        )
    except Exception as exc:
        logger.warning("LibreOffice conversion error, falling back to ReportLab", error=str(exc))
    return False


def _esc(text: Any) -> str:
    return str(text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _build_reportlab_pdf(bundle: DocumentBundle, pdf_path: Path) -> None:
    """Build A4, 1-inch margin ReportLab PDF with embedded TTF fonts from the exact same DocumentBundle."""
    font_reg, font_bold, font_ital = _resolve_and_register_fonts()
    pal = bundle.palette
    p_prop = bundle.proposal
    pr = bundle.pricing
    roi = bundle.roi
    narr = bundle.narrative

    doc = _ProposalDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=1.0 * inch,
        rightMargin=1.0 * inch,
        topMargin=1.0 * inch,
        bottomMargin=1.0 * inch,
        title=narr.document_title,
        author=p_prop.prepared_by,
        subject=f"Enterprise Sales Proposal for {p_prop.client.name}",
    )
    content_width = doc.width  # ~6.27 inches on A4 with 1-inch margins

    base_styles = getSampleStyleSheet()
    s_title = ParagraphStyle(
        "ProposalTitle",
        parent=base_styles["Title"],
        fontName=font_bold,
        fontSize=22,
        leading=27,
        textColor=colors.HexColor(pal["navy"]),
        alignment=TA_LEFT,
        spaceAfter=8,
    )
    s_h1 = ParagraphStyle(
        "ProposalH1",
        parent=base_styles["Heading1"],
        fontName=font_bold,
        fontSize=15,
        leading=19,
        textColor=colors.HexColor(pal["brand"]),
        spaceBefore=6,
        spaceAfter=6,
        keepWithNext=True,
    )
    s_h2 = ParagraphStyle(
        "ProposalH2",
        parent=base_styles["Heading2"],
        fontName=font_bold,
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor(pal["navy"]),
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=True,
    )
    s_body = ParagraphStyle(
        "ProposalBody",
        parent=base_styles["Normal"],
        fontName=font_reg,
        fontSize=10.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=5,
    )
    s_bullet = ParagraphStyle(
        "ProposalBullet",
        parent=s_body,
        leftIndent=14,
        firstLineIndent=-8,
        spaceAfter=3.5,
    )
    s_caption = ParagraphStyle(
        "ProposalCaption",
        parent=s_body,
        fontName=font_ital,
        fontSize=9,
        leading=11.5,
        textColor=colors.HexColor(pal["slate"]),
        alignment=TA_CENTER,
        spaceBefore=2,
        spaceAfter=7,
    )
    s_tbl_hdr = ParagraphStyle(
        "TblHdr",
        fontName=font_bold,
        fontSize=9.2,
        leading=11.5,
        textColor=colors.white,
    )
    s_tbl_hdr_right = ParagraphStyle("TblHdrR", parent=s_tbl_hdr, alignment=TA_RIGHT)
    s_tbl_cell = ParagraphStyle(
        "TblCell",
        fontName=font_reg,
        fontSize=9.0,
        leading=11.5,
        textColor=colors.HexColor("#1E293B"),
    )
    s_tbl_cell_bold = ParagraphStyle("TblCellB", parent=s_tbl_cell, fontName=font_bold)
    s_tbl_cell_right = ParagraphStyle("TblCellR", parent=s_tbl_cell, alignment=TA_RIGHT)

    def make_table(
        headers: list[str],
        rows: list[list[str]],
        col_fracs: list[float],
        right_cols: set[int] | None = None,
    ) -> Table:
        rcols = right_cols or set()
        col_widths = [content_width * f for f in col_fracs]
        data = [
            [
                Paragraph(_esc(h), s_tbl_hdr_right if idx in rcols else s_tbl_hdr)
                for idx, h in enumerate(headers)
            ]
        ]
        for row in rows:
            data.append(
                [
                    Paragraph(
                        _esc(val),
                        s_tbl_cell_right
                        if idx in rcols
                        else (s_tbl_cell_bold if idx == 0 else s_tbl_cell),
                    )
                    for idx, val in enumerate(row)
                ]
            )
        tbl = Table(data, colWidths=col_widths, repeatRows=1)
        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(pal["brand"])),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("LINEABOVE", (0, 0), (-1, 0), 0.6, colors.HexColor(pal["brand"])),
            ("LINEBELOW", (0, -1), (-1, -1), 0.7, colors.HexColor("#CBD5E1")),
            ("LINEBELOW", (0, 1), (-1, -2), 0.35, colors.HexColor("#E2E8F0")),
        ]
        for r_idx in range(1, len(data)):
            bg = "#FFFFFF" if r_idx % 2 == 1 else "#F8FAFC"
            style_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), colors.HexColor(bg)))
        tbl.setStyle(TableStyle(style_cmds))
        return tbl

    def add_figure(key: str, caption: str, max_w: float | None = None) -> list[Any]:
        p_str = bundle.chart_paths.get(key, "")
        if not p_str or not Path(p_str).exists():
            return []
        w = max_w or (content_width * 0.98)
        img = Image(p_str, width=w, height=w * 0.46, kind="proportional")
        return [Spacer(1, 4), img, Paragraph(_esc(caption), s_caption)]

    def add_bullets(items: list[str]) -> list[Any]:
        return [Paragraph(f"&bull;  {_esc(item)}", s_bullet) for item in items]

    story: list[Any] = []

    # ── Page 1: Cover Page ──────────────────────────────────────────────────────
    banner_tbl = Table(
        [
            [
                Paragraph(
                    f"<b>{_esc(p_prop.company_name.upper())}</b>",
                    ParagraphStyle("BnrL", fontName=font_bold, fontSize=13, textColor=colors.white),
                ),
                Paragraph(
                    f"<b>PROPOSAL v{p_prop.version}.0</b>",
                    ParagraphStyle(
                        "BnrR",
                        fontName=font_bold,
                        fontSize=10,
                        textColor=colors.HexColor("#E2E8F0"),
                        alignment=TA_RIGHT,
                    ),
                ),
            ]
        ],
        colWidths=[content_width * 0.68, content_width * 0.32],
    )
    banner_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), colors.HexColor(pal["brand"])),
                ("BACKGROUND", (1, 0), (1, 0), colors.HexColor(pal["navy"])),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(banner_tbl)
    story.append(Spacer(1, 0.55 * inch))

    eyebrow = ParagraphStyle(
        "Eyebrow",
        fontName=font_bold,
        fontSize=11,
        textColor=colors.HexColor(pal["accent"]),
        spaceAfter=6,
    )
    story.append(Paragraph(f"Proposal for {_esc(p_prop.client.name)}", eyebrow))
    story.append(Paragraph(_esc(narr.document_title), s_title))
    story.append(
        Paragraph(
            _esc(
                f"A governed {p_prop.selected_solution.timeline_weeks}-week commercial modernization roadmap "
                f"for {p_prop.client.name} ({p_prop.client.industry})."
            ),
            ParagraphStyle(
                "CoverSub",
                parent=s_body,
                fontSize=12,
                leading=16,
                textColor=colors.HexColor(pal["slate"]),
                spaceAfter=22,
            ),
        )
    )

    cover_meta = [
        [
            "Prepared For",
            f"{p_prop.client.contact_name}, {p_prop.client.contact_role} ({p_prop.client.name})",
        ],
        [
            "Prepared By",
            f"{p_prop.prepared_by} — {p_prop.prepared_by_title}, {p_prop.company_name}",
        ],
        ["Primary Contact", f"{p_prop.prepared_by_email}  |  {p_prop.prepared_by_phone}"],
        ["Proposal ID & Version", f"{p_prop.proposal_id}  |  Version {p_prop.version}.0"],
        ["Proposal Date", p_prop.proposal_date.isoformat()],
        ["Valid Until", bundle.valid_until_str],
    ]
    story.append(make_table(["Proposal Reference", "Details"], cover_meta, [0.34, 0.66]))
    story.append(Spacer(1, 0.65 * inch))
    story.append(
        Paragraph(
            _esc(
                f"CONFIDENTIALITY NOTICE: This document contains proprietary commercial terms and architecture details "
                f"prepared exclusively for {p_prop.client.name}. Unauthorised distribution is prohibited."
            ),
            ParagraphStyle(
                "ConfNotice",
                parent=s_body,
                fontName=font_ital,
                fontSize=9,
                leading=12,
                textColor=colors.HexColor(pal["slate"]),
            ),
        )
    )
    story.append(NextPageTemplate("Body"))
    story.append(PageBreak())

    # ── Page 2: Document Control & Table of Contents ────────────────────────────
    story.append(Paragraph("Document Control &amp; Table of Contents", s_h1))
    control_rows = [
        [
            f"v{p_prop.version}.0",
            p_prop.proposal_date.isoformat(),
            p_prop.prepared_by,
            f"{p_prop.client.contact_name} ({p_prop.client.name})",
            f"Client Review Draft — Valid Until {bundle.valid_until_str}",
        ]
    ]
    story.append(
        make_table(
            ["Version", "Date", "Author", "Recipient", "Status"],
            control_rows,
            [0.12, 0.16, 0.21, 0.27, 0.24],
        )
    )
    story.append(Spacer(1, 10))
    story.append(Paragraph("Table of Contents", s_h2))

    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle(
            "TOCL1",
            fontName=font_bold,
            fontSize=10,
            leading=14,
            textColor=colors.HexColor(pal["navy"]),
            leftIndent=0,
            spaceBefore=3,
        ),
        ParagraphStyle(
            "TOCL2",
            fontName=font_reg,
            fontSize=9,
            leading=12,
            textColor=colors.HexColor(pal["slate"]),
            leftIndent=14,
            spaceBefore=1,
        ),
    ]
    story.append(toc)
    story.append(PageBreak())

    # ── Page 3: Executive Summary ───────────────────────────────────────────────
    story.append(Paragraph("1. Executive Summary", s_h1))
    story.append(Paragraph(_esc(f"Commercial Challenge Facing {p_prop.client.name}"), s_h2))
    story.append(Paragraph(_esc(narr.exec_problem_summary), s_body))
    story.append(Paragraph(_esc(f"Recommended Solution for {p_prop.client.name}"), s_h2))
    story.append(Paragraph(_esc(narr.exec_solution_summary), s_body))
    story.append(Paragraph("Headline Quantified Outcomes", s_h2))
    story.extend(add_bullets(narr.exec_headline_outcomes))
    story.append(Paragraph("Executive Ask &amp; Next Step", s_h2))
    story.append(Paragraph(_esc(narr.exec_call_to_action), s_body))
    story.append(PageBreak())

    # ── Page 4: Understanding of Client Needs ───────────────────────────────────
    story.append(Paragraph("2. Understanding of Client Needs", s_h1))
    story.append(
        Paragraph(_esc(f"{p_prop.client.industry} Context & Operational Priorities"), s_h2)
    )
    story.append(Paragraph(_esc(narr.industry_context), s_body))
    story.append(Paragraph(_esc(narr.needs_narrative), s_body))
    story.append(Paragraph("Verified Pain Points Mapped to Requirements", s_h2))
    req_rows = [
        [
            r.id,
            r.description,
            r.mapped_pain_point or p_prop.client.pain_points[0],
            r.mapped_goal or p_prop.client.goals[0],
        ]
        for r in p_prop.normalized_requirements
    ]
    story.append(
        make_table(
            ["Req ID", "Requirement", "Client Pain Point", "Target Business Goal"],
            req_rows,
            [0.10, 0.34, 0.28, 0.28],
        )
    )
    story.append(PageBreak())

    # ── Pages 5–6: Proposed Solution ────────────────────────────────────────────
    story.append(Paragraph("3. Proposed Solution", s_h1))
    story.append(Paragraph(_esc(f"Solution Architecture Overview for {p_prop.client.name}"), s_h2))
    story.append(Paragraph(_esc(narr.solution_overview), s_body))
    story.extend(
        add_figure(
            "architecture",
            f"Figure 1: Governed solution architecture connecting {p_prop.client.name} workflows.",
        )
    )
    story.append(CondPageBreak(2.6 * inch))

    story.append(Paragraph("3.1 Module-by-Module Capability Matrix", s_h2))
    mod_rows = [
        [m.name, m.what_it_does, ", ".join(m.requirements_covered), m.benefit]
        for m in p_prop.selected_solution.modules
    ]
    story.append(
        make_table(
            ["Module", "What it does", "Requirement covered", "Benefit"],
            mod_rows,
            [0.22, 0.34, 0.17, 0.27],
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"<b>Delivery Scope Alignment:</b> {_esc('Delivery leadership combines ' + ', '.join(p_prop.selected_solution.team) + ' across all ' + str(len(p_prop.normalized_requirements)) + ' mapped priorities for ' + p_prop.client.name + '.')}",
            s_body,
        )
    )
    story.append(PageBreak())

    # ── Page 7: How It Works & User Journey ─────────────────────────────────────
    story.append(Paragraph("4. How It Works &amp; User Journey", s_h1))
    story.append(
        Paragraph(
            _esc(
                f"Every opportunity within {p_prop.client.name} progresses through a structured, auditable workflow from "
                "initial lead capture to client-approved delivery."
            ),
            s_body,
        )
    )
    story.extend(
        add_figure(
            "journey", f"Figure 2: Six-stage commercial execution flow for {p_prop.client.name}."
        )
    )
    step_rows = [[s["step"], s["owner"], s["detail"]] for s in narr.user_journey_steps]
    story.append(
        make_table(
            ["Workflow Stage", "Primary Owner", "Operational Step & Governance"],
            step_rows,
            [0.26, 0.22, 0.52],
        )
    )
    story.append(PageBreak())

    # ── Page 8: Implementation Plan ─────────────────────────────────────────────
    story.append(Paragraph("5. Implementation Plan", s_h1))
    story.append(
        Paragraph(
            _esc(
                f"Delivery runs across {p_prop.selected_solution.timeline_weeks} weeks led by "
                f"{', '.join(p_prop.selected_solution.team)}."
            ),
            s_body,
        )
    )
    story.extend(
        add_figure(
            "gantt",
            f"Figure 3: {p_prop.selected_solution.timeline_weeks}-week phased implementation schedule for {p_prop.client.name}.",
        )
    )
    phase_rows = [
        [
            ph["phase"],
            f"Weeks {ph['start_week']}-{ph['start_week'] + ph['duration_weeks'] - 1}",
            ph["deliverables"],
            ph["client_resp"],
            ph["milestone"],
        ]
        for ph in bundle.phases
    ]
    story.append(
        make_table(
            ["Phase", "Schedule", "Key Deliverables", "Client Responsibilities", "Exit Milestone"],
            phase_rows,
            [0.20, 0.12, 0.30, 0.21, 0.17],
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph(_esc(f"{p_prop.client.name} Responsibilities & Governance"), s_h2))
    story.extend(add_bullets(bundle.client_responsibilities))
    story.append(PageBreak())

    # ── Page 9: Pricing & Commercials ───────────────────────────────────────────
    story.append(Paragraph("6. Pricing &amp; Commercials", s_h1))
    story.append(
        Paragraph(
            _esc(
                f"All commercial totals for {p_prop.client.name} are computed deterministically in {pr.currency}. "
                f"The total payable investment including {pr.gst_percent:.0f}% GST is {pr.grand_total_formatted}."
            ),
            s_body,
        )
    )
    item_rows = [
        [it.name, str(it.qty), it.unit, it.unit_price_formatted, it.line_total_formatted]
        for it in pr.line_items
    ]
    story.append(
        make_table(
            ["Line Item", "Qty", "Unit", "Unit Price", "Line Total"],
            item_rows,
            [0.37, 0.08, 0.17, 0.19, 0.19],
            right_cols={1, 3, 4},
        )
    )
    story.append(Spacer(1, 6))
    summary_rows = [
        ["Subtotal (Before Discount)", pr.subtotal_formatted],
        [f"Commercial Discount ({pr.discount_percent:.1f}%)", f"- {pr.discount_amount_formatted}"],
        ["Net Taxable Value", pr.taxable_amount_formatted],
        [f"GST ({pr.gst_percent:.0f}%)", pr.gst_amount_formatted],
        ["Grand Total (Inclusive of GST)", pr.grand_total_formatted],
    ]
    story.append(
        make_table(
            ["Commercial Summary Component", f"Amount ({pr.currency})"],
            summary_rows,
            [0.66, 0.34],
            right_cols={1},
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("Milestone Payment Schedule", s_h2))
    pay_rows = [
        [ms.milestone, ms.trigger, f"{ms.percentage:.0f}%", ms.amount_formatted]
        for ms in pr.payment_schedule
    ]
    story.append(
        make_table(
            ["Milestone", "Billing Trigger", "Share", f"Amount ({pr.currency})"],
            pay_rows,
            [0.25, 0.43, 0.10, 0.22],
            right_cols={2, 3},
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("Commercial Assumptions &amp; Validity", s_h2))
    story.extend(add_bullets(bundle.commercial_assumptions))
    story.append(PageBreak())

    # ── Page 10: ROI & Business Case ────────────────────────────────────────────
    story.append(Paragraph("7. ROI &amp; Business Case", s_h1))
    story.append(
        Paragraph(
            _esc(
                f"Based on {p_prop.client.name}'s current operating baseline of {roi.current_cost_formatted}, this deployment "
                f"projects {roi.expected_annual_savings_formatted} in annual savings with full payback in {roi.payback_display} "
                f"and {roi.roi_percentage:.1f}% net {roi.period_months}-month ROI."
            ),
            s_body,
        )
    )
    roi_rows = [
        ["Current Annual Operating Cost", roi.current_cost_formatted, "Client baseline input"],
        [
            "Expected Annual Savings",
            roi.expected_annual_savings_formatted,
            "Verified productivity & margin impact",
        ],
        [
            "Initial Investment (Year 1)",
            roi.investment_formatted,
            f"Includes Year 1 rollout ({p_prop.selected_solution.timeline_weeks} weeks)",
        ],
        [
            "Ongoing Annual Cost (Years 2-3)",
            format_currency(roi.ongoing_annual_cost, roi.currency),
            "Subscription & enterprise support",
        ],
        ["Estimated Payback Period", roi.payback_display, "Investment / monthly savings"],
        [
            "12-Month Net Cumulative Benefit",
            roi.benefit_12m_net_formatted,
            "After Year 1 investment",
        ],
        [
            "24-Month Net Cumulative Benefit",
            roi.benefit_24m_net_formatted,
            "After ongoing Year 2 cost",
        ],
        [
            "36-Month Net Cumulative Benefit",
            roi.benefit_36m_net_formatted,
            "3-year cumulative net value",
        ],
    ]
    story.append(
        make_table(
            ["Business Case Parameter", "Value", "Basis"],
            roi_rows,
            [0.39, 0.27, 0.34],
            right_cols={1},
        )
    )
    story.extend(
        add_figure(
            "roi",
            f"Figure 4: 12, 24, and 36-month financial benefit trajectory for {p_prop.client.name}.",
        )
    )
    story.append(
        Paragraph(f"<b>Methodology &amp; Formula Note:</b> {_esc(roi.formula_note)}", s_body)
    )
    story.append(PageBreak())

    # ── Page 11: Why Us & Case Studies ──────────────────────────────────────────
    story.append(Paragraph("8. Why Us &amp; Differentiators", s_h1))
    story.append(
        Paragraph(
            _esc(
                f"Designed specifically for commercial teams in {p_prop.client.industry}, {p_prop.company_name} pairs rapid "
                "deployment with enterprise-grade financial and governance controls."
            ),
            s_body,
        )
    )
    for pt in narr.why_us_points:
        story.append(
            Paragraph(f"&bull;  <b>{_esc(pt['title'])}:</b> {_esc(pt['detail'])}", s_bullet)
        )

    story.append(Spacer(1, 8))
    story.append(Paragraph("9. Verified Case Studies", s_h1))
    if not p_prop.case_studies:
        story.append(
            Paragraph(
                _esc(
                    f"Reference enterprise deployments demonstrate measurable reductions in manual proposal effort and "
                    f"faster quote turnaround aligned with {p_prop.client.industry} audit benchmarks."
                ),
                s_body,
            )
        )
    else:
        cs_rows = [
            [
                f"{cs.client_name} ({cs.industry})",
                cs.challenge,
                cs.solution,
                f"{cs.result_metric} [{cs.source}]",
            ]
            for cs in p_prop.case_studies[:2]
        ]
        story.append(
            make_table(
                ["Client & Sector", "Challenge", "Solution", "Verified Result"],
                cs_rows,
                [0.22, 0.26, 0.26, 0.26],
            )
        )
    story.append(PageBreak())

    # ── Page 12: Security & Risks ───────────────────────────────────────────────
    story.append(Paragraph("10. Security, Compliance &amp; Support", s_h1))
    story.append(
        Paragraph(
            _esc(
                f"{p_prop.company_name} enforces strict tenant isolation, role-based access control, and continuous "
                f"operational monitoring across all {p_prop.client.name} workflows."
            ),
            s_body,
        )
    )
    story.append(
        make_table(
            ["Control Domain", "Enterprise Commitment & SLA"], bundle.security_rows, [0.33, 0.67]
        )
    )
    story.append(Spacer(1, 10))
    story.append(Paragraph("11. Risks &amp; Mitigation", s_h1))
    story.append(
        make_table(
            ["Risk ID", "Identified Risk", "Likelihood", "Mitigation Plan"],
            bundle.risk_rows,
            [0.10, 0.33, 0.14, 0.43],
        )
    )
    story.append(PageBreak())

    # ── Page 13+: Terms, Next Steps & Appendix ──────────────────────────────────
    story.append(Paragraph("12. Terms, Next Steps &amp; Acceptance", s_h1))
    for heading, clause in bundle.terms_clauses:
        story.append(Paragraph(f"<b>{_esc(heading)}:</b> {_esc(clause)}", s_body))
    story.append(
        Paragraph(_esc(f"Three-Step Onboarding Call to Action for {p_prop.client.name}"), s_h2)
    )
    for title, detail in bundle.cta_steps:
        story.append(Paragraph(f"&bull;  <b>{_esc(title)}:</b> {_esc(detail)}", s_bullet))
    story.append(Paragraph("Commercial Acceptance &amp; Authorization", s_h2))
    sig_rows = [
        [
            f"For {p_prop.client.name}\n\nName: {p_prop.client.contact_name}\n"
            f"Title: {p_prop.client.contact_role}\nSignature: ____________________\nDate: ____________________",
            f"For {p_prop.company_name}\n\nName: {p_prop.prepared_by}\n"
            f"Title: {p_prop.prepared_by_title}\nSignature: ____________________\nDate: {p_prop.proposal_date.isoformat()}",
        ]
    ]
    story.append(make_table(["Client Acceptance", "Vendor Authorization"], sig_rows, [0.5, 0.5]))

    story.append(PageBreak())
    story.append(Paragraph("13. Appendix: Feature Catalog &amp; Glossary", s_h1))
    story.append(Paragraph("Detailed Module &amp; Requirement Traceability", s_h2))
    feat_rows = [
        [
            req.id,
            req.title,
            next(
                (
                    m.name
                    for m in p_prop.selected_solution.modules
                    if req.id in m.requirements_covered
                ),
                p_prop.selected_solution.modules[0].name,
            ),
            req.mapped_goal or p_prop.client.goals[0],
        ]
        for req in p_prop.normalized_requirements
    ]
    story.append(
        make_table(
            ["Req ID", "Capability Title", "Assigned Module", "Expected Outcome"],
            feat_rows,
            [0.10, 0.30, 0.27, 0.33],
        )
    )
    story.append(Spacer(1, 4))
    story.append(Paragraph("Commercial &amp; Governance Glossary", s_h2))
    story.append(make_table(["Term", "Definition"], bundle.glossary_rows, [0.31, 0.69]))

    doc.multiBuild(
        story,
        canvasmaker=lambda *args, **kwargs: _NumberedProposalCanvas(
            *args,
            company_name=p_prop.company_name,
            client_name=p_prop.client.name,
            version=p_prop.version,
            **kwargs,
        ),
    )


def inspect_pdf_metadata(pdf_path: Path) -> dict[str, Any]:
    """Read generated PDF using pypdf and extract page count, full text, and font embedding metadata."""
    reader = PdfReader(str(pdf_path))
    pages_text: list[str] = []
    embedded_fonts: set[str] = set()
    declared_fonts: set[str] = set()

    for page in reader.pages:
        pages_text.append(page.extract_text() or "")
        resources = page.get("/Resources") or {}
        if hasattr(resources, "get_object"):
            resources = resources.get_object()
        fonts = resources.get("/Font") if isinstance(resources, dict) else None
        if fonts:
            if hasattr(fonts, "get_object"):
                fonts = fonts.get_object()
            for font_ref in fonts.values():
                font_obj = font_ref.get_object() if hasattr(font_ref, "get_object") else font_ref
                if not isinstance(font_obj, dict):
                    continue
                base_font = str(font_obj.get("/BaseFont", ""))
                if base_font:
                    declared_fonts.add(base_font)
                desc = font_obj.get("/FontDescriptor")
                if desc:
                    desc_obj = desc.get_object() if hasattr(desc, "get_object") else desc
                    if isinstance(desc_obj, dict) and any(
                        k in desc_obj for k in ("/FontFile", "/FontFile2", "/FontFile3")
                    ):
                        embedded_fonts.add(base_font or "EmbeddedTTF")

    return {
        "page_count": len(reader.pages),
        "pages_text": pages_text,
        "full_text": "\n".join(pages_text),
        "declared_fonts": sorted(declared_fonts),
        "embedded_fonts": sorted(embedded_fonts),
        "file_size_bytes": pdf_path.stat().st_size,
    }


def build_proposal_pdf(bundle: DocumentBundle, docx_path: Path, pdf_path: Path) -> tuple[Path, str]:
    """Generate PDF via LibreOffice headless docx conversion, or fallback to ReportLab from the same bundle."""
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if _try_libreoffice_convert(docx_path, pdf_path):
        return pdf_path, "libreoffice"

    _build_reportlab_pdf(bundle, pdf_path)
    return pdf_path, "reportlab"
