"""python-docx builder for editable A4 enterprise sales proposals with styles, headers/footers, TOC, repeating tables, and 200 DPI figures."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor

from app.tools.document_generator.calculators import format_currency
from app.tools.document_generator.sections import DocumentBundle


def _hex_to_rgb(hex_color: str) -> RGBColor:
    cleaned = hex_color.lstrip("#")
    return RGBColor(int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex.lstrip("#")}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(
    cell, top: int = 90, bottom: int = 90, left: int = 120, right: int = 120
) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for edge, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_table_borders(table, border_color: str = "CBD5E1") -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f"<w:tblBorders {nsdecls('w')}>"
        f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:insideV w:val="none"/>'
        f"</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _mark_row_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))
    tr_pr.append(OxmlElement("w:cantSplit"))


def _mark_row_cant_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def _append_field(
    paragraph, field_name: str, font_size: int = 9, color_hex: str = "64748B"
) -> None:
    run_begin = paragraph.add_run()
    run_begin.font.name = "Calibri"
    run_begin.font.size = Pt(font_size)
    run_begin.font.color.rgb = _hex_to_rgb(color_hex)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    run_begin._r.append(fld_begin)

    run_instr = paragraph.add_run()
    run_instr.font.name = "Calibri"
    run_instr.font.size = Pt(font_size)
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = f" {field_name} "
    run_instr._r.append(instr_text)

    run_sep = paragraph.add_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(fld_sep)

    run_placeholder = paragraph.add_run("1")
    run_placeholder.font.name = "Calibri"
    run_placeholder.font.size = Pt(font_size)
    run_placeholder.font.color.rgb = _hex_to_rgb(color_hex)

    run_end = paragraph.add_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fld_end)


def _enable_auto_update_fields(doc: Document) -> None:
    settings_el = doc.settings.element
    update_fields = OxmlElement("w:updateFields")
    update_fields.set(qn("w:val"), "true")
    settings_el.append(update_fields)


def _add_paragraph_bottom_border(paragraph, color_hex: str = "312E81", sz: int = 8) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    pbdr = parse_xml(
        f"<w:pBdr {nsdecls('w')}>"
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color_hex.lstrip("#")}"/>'
        f"</w:pBdr>"
    )
    p_pr.append(pbdr)


def _set_image_alt_text(run, title: str, description: str) -> None:
    for doc_pr in run._r.xpath(".//wp:docPr"):
        doc_pr.set("title", title)
        doc_pr.set("descr", description)


class DocxProposalBuilder:
    """Build editable .docx client proposal matching typography, layout, and QA rules."""

    def __init__(self, bundle: DocumentBundle) -> None:
        self.bundle = bundle
        self.doc = Document()
        self.palette = bundle.palette

    def build(self, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._configure_page_and_styles()
        self._configure_headers_and_footers()

        # Exact 14-section + Appendix document order
        self._build_cover_page()
        self._build_document_control_and_toc()
        self._build_executive_summary()
        self._build_client_needs()
        self._build_proposed_solution()
        self._build_user_journey()
        self._build_implementation_plan()
        self._build_pricing_and_commercials()
        self._build_roi_business_case()
        self._build_why_us()
        self._build_case_studies()
        self._build_security_and_support()
        self._build_risks_and_mitigation()
        self._build_terms_and_next_steps()
        self._build_appendix()

        self.doc.save(str(output_path))
        return output_path

    def _configure_page_and_styles(self) -> None:
        _enable_auto_update_fields(self.doc)
        section = self.doc.sections[0]
        section.page_width = Mm(210)
        section.page_height = Mm(297)
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        section.header_distance = Inches(0.45)
        section.footer_distance = Inches(0.45)
        section.different_first_page_header_footer = True

        styles = self.doc.styles
        normal = styles["Normal"]
        normal.font.name = "Calibri"
        normal.font.size = Pt(11)
        normal.font.color.rgb = _hex_to_rgb("1E293B")
        normal.paragraph_format.line_spacing = 1.15
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.space_before = Pt(0)

        title = styles["Title"]
        title.font.name = "Calibri"
        title.font.size = Pt(24)
        title.font.bold = True
        title.font.color.rgb = _hex_to_rgb(self.palette["navy"])
        title.paragraph_format.space_after = Pt(8)

        h1 = styles["Heading 1"]
        h1.font.name = "Calibri"
        h1.font.size = Pt(16)
        h1.font.bold = True
        h1.font.color.rgb = _hex_to_rgb(self.palette["brand"])
        h1.paragraph_format.space_before = Pt(12)
        h1.paragraph_format.space_after = Pt(6)
        h1.paragraph_format.keep_with_next = True

        h2 = styles["Heading 2"]
        h2.font.name = "Calibri"
        h2.font.size = Pt(13)
        h2.font.bold = True
        h2.font.color.rgb = _hex_to_rgb(self.palette["navy"])
        h2.paragraph_format.space_before = Pt(10)
        h2.paragraph_format.space_after = Pt(4)
        h2.paragraph_format.keep_with_next = True

        caption = styles["Caption"]
        caption.font.name = "Calibri"
        caption.font.size = Pt(9.5)
        caption.font.italic = True
        caption.font.color.rgb = _hex_to_rgb(self.palette["slate"])
        caption.paragraph_format.space_before = Pt(3)
        caption.paragraph_format.space_after = Pt(8)

    def _configure_headers_and_footers(self) -> None:
        proposal = self.bundle.proposal
        section = self.doc.sections[0]

        # Cover page header & footer stay completely blank (no page number on page 1)
        first_header = section.first_page_header
        first_header.paragraphs[0].text = ""
        first_footer = section.first_page_footer
        first_footer.paragraphs[0].text = ""

        # Running header on pages 2+
        header = section.header
        hp = header.paragraphs[0]
        hp.text = ""
        hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r_brand = hp.add_run(f"{proposal.company_name}  |  Proposal for {proposal.client.name}")
        r_brand.font.name = "Calibri"
        r_brand.font.size = Pt(9)
        r_brand.font.bold = True
        r_brand.font.color.rgb = _hex_to_rgb(self.palette["brand"])
        r_right = hp.add_run(f"    (v{proposal.version}.0)")
        r_right.font.name = "Calibri"
        r_right.font.size = Pt(9)
        r_right.font.color.rgb = _hex_to_rgb(self.palette["slate"])
        _add_paragraph_bottom_border(hp, "CBD5E1", sz=4)

        # Running footer on pages 2+: "Confidential | {Company} | Page X of Y"
        footer = section.footer
        fp = footer.paragraphs[0]
        fp.text = ""
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_prefix = fp.add_run(f"Confidential | {proposal.company_name} | Page ")
        r_prefix.font.name = "Calibri"
        r_prefix.font.size = Pt(9)
        r_prefix.font.color.rgb = _hex_to_rgb("64748B")
        _append_field(fp, "PAGE", font_size=9)
        r_mid = fp.add_run(" of ")
        r_mid.font.name = "Calibri"
        r_mid.font.size = Pt(9)
        r_mid.font.color.rgb = _hex_to_rgb("64748B")
        _append_field(fp, "NUMPAGES", font_size=9)

    def _add_h1(self, text: str) -> None:
        p = self.doc.add_paragraph(style="Heading 1")
        p.add_run(text)
        _add_paragraph_bottom_border(p, self.palette["brand"], sz=6)

    def _add_h2(self, text: str) -> None:
        p = self.doc.add_paragraph(style="Heading 2")
        p.add_run(text)

    def _add_body(self, text: str, *, bold_prefix: str = "") -> None:
        p = self.doc.add_paragraph(style="Normal")
        if bold_prefix:
            rb = p.add_run(bold_prefix)
            rb.bold = True
            rb.font.color.rgb = _hex_to_rgb(self.palette["navy"])
        p.add_run(text)

    def _add_bullet(self, text: str, *, bold_prefix: str = "") -> None:
        p = self.doc.add_paragraph(style="List Bullet")
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(4)
        if bold_prefix:
            rb = p.add_run(bold_prefix)
            rb.bold = True
            rb.font.color.rgb = _hex_to_rgb(self.palette["navy"])
        p.add_run(text)

    def _add_styled_table(
        self,
        headers: list[str],
        rows: Iterable[list[str]],
        col_widths_inches: list[float],
        *,
        right_align_cols: set[int] | None = None,
    ):
        right_cols = right_align_cols or set()
        table = self.doc.add_table(rows=1, cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        _set_table_borders(table)

        hdr_row = table.rows[0]
        _mark_row_header(hdr_row)
        for idx, heading in enumerate(headers):
            cell = hdr_row.cells[idx]
            cell.width = Inches(col_widths_inches[idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_shading(cell, self.palette["brand"])
            _set_cell_margins(cell, top=100, bottom=100, left=110, right=110)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if idx in right_cols else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(heading)
            run.font.name = "Calibri"
            run.font.size = Pt(10)
            run.font.bold = True
            run.font.color.rgb = _hex_to_rgb(self.palette["white"])

        for row_idx, row_vals in enumerate(rows):
            row = table.add_row()
            _mark_row_cant_split(row)
            fill_hex = "FFFFFF" if row_idx % 2 == 0 else "F8FAFC"
            for col_idx, val in enumerate(row_vals):
                cell = row.cells[col_idx]
                cell.width = Inches(col_widths_inches[col_idx])
                cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                _set_cell_shading(cell, fill_hex)
                _set_cell_margins(cell, top=80, bottom=80, left=110, right=110)
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.12
                p.alignment = (
                    WD_ALIGN_PARAGRAPH.RIGHT if col_idx in right_cols else WD_ALIGN_PARAGRAPH.LEFT
                )
                run = p.add_run(str(val))
                run.font.name = "Calibri"
                run.font.size = Pt(10)
                run.font.color.rgb = _hex_to_rgb("1E293B")
                if col_idx == 0:
                    run.font.bold = True

        spacer = self.doc.add_paragraph(style="Normal")
        spacer.paragraph_format.space_before = Pt(0)
        spacer.paragraph_format.space_after = Pt(4)
        return table

    def _add_figure(
        self,
        image_path_str: str,
        caption_text: str,
        alt_title: str,
        alt_desc: str,
        width_in: float = 6.25,
    ) -> None:
        img_path = Path(image_path_str)
        if not img_path.exists():
            return
        p_img = self.doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.paragraph_format.keep_with_next = True
        run = p_img.add_run()
        run.add_picture(str(img_path), width=Inches(width_in))
        _set_image_alt_text(run, alt_title, alt_desc)

        p_cap = self.doc.add_paragraph(style="Caption")
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.add_run(caption_text)

    # ── Page 1: Cover Page ──────────────────────────────────────────────────────
    def _build_cover_page(self) -> None:
        p_prop = self.bundle.proposal
        narr = self.bundle.narrative

        # Brand Header Strip
        banner = self.doc.add_table(rows=1, cols=2)
        banner.alignment = WD_TABLE_ALIGNMENT.CENTER
        banner.autofit = False
        c_left, c_right = banner.rows[0].cells
        c_left.width = Inches(4.2)
        c_right.width = Inches(2.05)
        _set_cell_shading(c_left, self.palette["brand"])
        _set_cell_shading(c_right, self.palette["navy"])
        _set_cell_margins(c_left, top=140, bottom=140, left=160, right=120)
        _set_cell_margins(c_right, top=140, bottom=140, left=120, right=160)

        pl = c_left.paragraphs[0]
        pl.paragraph_format.space_after = Pt(0)
        rl = pl.add_run(p_prop.company_name.upper())
        rl.font.name = "Calibri"
        rl.font.size = Pt(14)
        rl.font.bold = True
        rl.font.color.rgb = _hex_to_rgb(self.palette["white"])

        pr = c_right.paragraphs[0]
        pr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        pr.paragraph_format.space_after = Pt(0)
        rr = pr.add_run(f"PROPOSAL v{p_prop.version}.0")
        rr.font.name = "Calibri"
        rr.font.size = Pt(11)
        rr.font.bold = True
        rr.font.color.rgb = _hex_to_rgb("E2E8F0")

        # Optional uploaded logos when valid files are provided
        logo_paths = [
            lp
            for lp in (p_prop.company_logo_path, p_prop.client_logo_path)
            if lp and Path(lp).exists()
        ]
        if logo_paths:
            lp_para = self.doc.add_paragraph()
            lp_para.paragraph_format.space_before = Pt(12)
            for idx, lp in enumerate(logo_paths):
                r_logo = lp_para.add_run()
                r_logo.add_picture(str(lp), width=Inches(1.1))
                _set_image_alt_text(r_logo, "Organization Logo", f"Brand logo {idx + 1}")
                if idx == 0 and len(logo_paths) > 1:
                    lp_para.add_run("      ")

        p_gap = self.doc.add_paragraph()
        p_gap.paragraph_format.space_before = Pt(44)
        p_gap.paragraph_format.space_after = Pt(4)
        r_eyebrow = p_gap.add_run(f"Proposal for {p_prop.client.name}")
        r_eyebrow.font.name = "Calibri"
        r_eyebrow.font.size = Pt(13)
        r_eyebrow.font.bold = True
        r_eyebrow.font.color.rgb = _hex_to_rgb(self.palette["accent"])

        p_title = self.doc.add_paragraph(style="Title")
        p_title.add_run(narr.document_title)

        p_sub = self.doc.add_paragraph(style="Normal")
        p_sub.paragraph_format.space_after = Pt(28)
        r_sub = p_sub.add_run(
            f"A governed {p_prop.selected_solution.timeline_weeks}-week commercial modernization roadmap "
            f"for {p_prop.client.name} ({p_prop.client.industry})."
        )
        r_sub.font.size = Pt(12.5)
        r_sub.font.color.rgb = _hex_to_rgb(self.palette["slate"])

        # Metadata card table
        meta_rows = [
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
            ["Valid Until", self.bundle.valid_until_str],
        ]
        self._add_styled_table(["Proposal Reference", "Details"], meta_rows, [2.1, 4.15])

        p_conf = self.doc.add_paragraph()
        p_conf.paragraph_format.space_before = Pt(36)
        r_conf = p_conf.add_run(
            f"CONFIDENTIALITY NOTICE: This document contains proprietary commercial terms and architecture details "
            f"prepared exclusively for {p_prop.client.name}. Unauthorised distribution is prohibited."
        )
        r_conf.font.name = "Calibri"
        r_conf.font.size = Pt(9.5)
        r_conf.font.italic = True
        r_conf.font.color.rgb = _hex_to_rgb(self.palette["slate"])

        self.doc.add_page_break()

    # ── Page 2: Document Control & TOC ──────────────────────────────────────────
    def _build_document_control_and_toc(self) -> None:
        p_prop = self.bundle.proposal
        self._add_h1("Document Control & Table of Contents")

        control_rows = [
            [
                f"v{p_prop.version}.0",
                p_prop.proposal_date.isoformat(),
                p_prop.prepared_by,
                f"{p_prop.client.contact_name} ({p_prop.client.name})",
                f"Client Review Draft — Valid Until {self.bundle.valid_until_str}",
            ]
        ]
        self._add_styled_table(
            ["Version", "Date", "Author", "Recipient", "Status"],
            control_rows,
            [0.75, 1.0, 1.35, 1.65, 1.5],
        )

        self._add_h2("Table of Contents")
        # Word XML TOC Field for auto-update in Microsoft Word / LibreOffice
        p_toc = self.doc.add_paragraph(style="Normal")
        _append_field(p_toc, 'TOC \\o "1-2" \\h \\z \\u', font_size=10, color_hex="312E81")

        # Scannable static reference map alongside native TOC
        toc_rows = [
            [f"{idx}", title] for idx, title in enumerate(self.bundle.section_titles, start=1)
        ]
        self._add_styled_table(["Section", "Topic"], toc_rows, [0.95, 5.3])
        self.doc.add_page_break()

    # ── Page 3: Executive Summary ───────────────────────────────────────────────
    def _build_executive_summary(self) -> None:
        p_prop = self.bundle.proposal
        narr = self.bundle.narrative
        self._add_h1("1. Executive Summary")

        self._add_h2(f"Commercial Challenge Facing {p_prop.client.name}")
        self._add_body(narr.exec_problem_summary)

        self._add_h2(f"Recommended Solution for {p_prop.client.name}")
        self._add_body(narr.exec_solution_summary)

        self._add_h2("Headline Quantified Outcomes")
        for outcome in narr.exec_headline_outcomes:
            self._add_bullet(outcome)

        self._add_h2("Executive Ask & Next Step")
        self._add_body(narr.exec_call_to_action)
        self.doc.add_page_break()

    # ── Page 4: Understanding of Client Needs ───────────────────────────────────
    def _build_client_needs(self) -> None:
        p_prop = self.bundle.proposal
        narr = self.bundle.narrative
        self._add_h1("2. Understanding of Client Needs")

        self._add_h2(f"{p_prop.client.industry} Context & Operational Priorities")
        self._add_body(narr.industry_context)
        self._add_body(narr.needs_narrative)

        self._add_h2("Verified Pain Points Mapped to Requirements")
        req_rows = [
            [
                req.id,
                req.description,
                req.mapped_pain_point or p_prop.client.pain_points[0],
                req.mapped_goal or p_prop.client.goals[0],
            ]
            for req in p_prop.normalized_requirements
        ]
        self._add_styled_table(
            ["Req ID", "Requirement", "Client Pain Point", "Target Business Goal"],
            req_rows,
            [0.65, 2.0, 1.8, 1.8],
        )
        self.doc.add_page_break()

    # ── Pages 5–6: Proposed Solution ────────────────────────────────────────────
    def _build_proposed_solution(self) -> None:
        p_prop = self.bundle.proposal
        narr = self.bundle.narrative
        self._add_h1("3. Proposed Solution")

        self._add_h2(f"Solution Architecture Overview for {p_prop.client.name}")
        self._add_body(narr.solution_overview)

        self._add_figure(
            self.bundle.chart_paths.get("architecture", ""),
            f"Figure 1: Governed solution architecture connecting {p_prop.client.name} workflows.",
            f"Architecture Diagram for {p_prop.client.name}",
            f"Four-stage block diagram illustrating how {p_prop.company_name} integrates client CRM context, verified knowledge, deterministic commercial controls, and client document exports.",
        )

        self.doc.add_page_break()
        self._add_h2("Module-by-Module Capability Matrix")
        mod_rows = [
            [
                mod.name,
                mod.what_it_does,
                ", ".join(mod.requirements_covered),
                mod.benefit,
            ]
            for mod in p_prop.selected_solution.modules
        ]
        self._add_styled_table(
            ["Module", "What it does", "Requirement covered", "Benefit"],
            mod_rows,
            [1.4, 2.1, 1.05, 1.7],
        )

        self._add_body(
            f"Delivery leadership combines {', '.join(p_prop.selected_solution.team)} to ensure full requirement coverage "
            f"across all {len(p_prop.normalized_requirements)} mapped priorities for {p_prop.client.name}.",
            bold_prefix="Delivery Scope Alignment: ",
        )
        self.doc.add_page_break()

    # ── Page 7: How It Works / User Journey ─────────────────────────────────────
    def _build_user_journey(self) -> None:
        p_prop = self.bundle.proposal
        narr = self.bundle.narrative
        self._add_h1("4. How It Works & User Journey")

        self._add_body(
            f"Every opportunity within {p_prop.client.name} progresses through a structured, auditable workflow from "
            "initial lead capture to client-approved delivery.",
        )

        self._add_figure(
            self.bundle.chart_paths.get("journey", ""),
            f"Figure 2: Six-stage commercial execution flow for {p_prop.client.name}.",
            f"User Journey Diagram for {p_prop.client.name}",
            "Sequential six-step commercial workflow from opportunity sync through deterministic quote approval and ROI reporting.",
        )

        step_rows = [
            [step["step"], step["owner"], step["detail"]] for step in narr.user_journey_steps
        ]
        self._add_styled_table(
            ["Workflow Stage", "Primary Owner", "Operational Step & Governance"],
            step_rows,
            [1.6, 1.35, 3.3],
        )
        self.doc.add_page_break()

    # ── Page 8: Implementation Plan ─────────────────────────────────────────────
    def _build_implementation_plan(self) -> None:
        p_prop = self.bundle.proposal
        self._add_h1("5. Implementation Plan")

        self._add_body(
            f"Delivery runs across {p_prop.selected_solution.timeline_weeks} weeks led by "
            f"{', '.join(p_prop.selected_solution.team)}.",
        )

        self._add_figure(
            self.bundle.chart_paths.get("gantt", ""),
            f"Figure 3: {p_prop.selected_solution.timeline_weeks}-week phased implementation schedule for {p_prop.client.name}.",
            f"Implementation Gantt Chart for {p_prop.client.name}",
            f"Week-wise horizontal Gantt schedule detailing phases and go-live milestones across {p_prop.selected_solution.timeline_weeks} weeks.",
        )

        phase_rows = [
            [
                ph["phase"],
                f"Weeks {ph['start_week']}-{ph['start_week'] + ph['duration_weeks'] - 1}",
                ph["deliverables"],
                ph["client_resp"],
                ph["milestone"],
            ]
            for ph in self.bundle.phases
        ]
        self._add_styled_table(
            ["Phase", "Schedule", "Key Deliverables", "Client Responsibilities", "Exit Milestone"],
            phase_rows,
            [1.25, 0.78, 1.85, 1.32, 1.05],
        )

        self._add_h2(f"{p_prop.client.name} Responsibilities & Governance")
        for resp in self.bundle.client_responsibilities:
            self._add_bullet(resp)
        self.doc.add_page_break()

    # ── Page 9: Pricing & Commercials ───────────────────────────────────────────
    def _build_pricing_and_commercials(self) -> None:
        p_prop = self.bundle.proposal
        pr = self.bundle.pricing
        self._add_h1("6. Pricing & Commercials")

        self._add_body(
            f"All commercial totals for {p_prop.client.name} are computed deterministically in {pr.currency}. "
            f"The total payable investment including {pr.gst_percent:.0f}% GST is {pr.grand_total_formatted}."
        )

        item_rows = [
            [
                item.name,
                str(item.qty),
                item.unit,
                item.unit_price_formatted,
                item.line_total_formatted,
            ]
            for item in pr.line_items
        ]
        self._add_styled_table(
            ["Line Item", "Qty", "Unit", "Unit Price", "Line Total"],
            item_rows,
            [2.3, 0.5, 1.05, 1.2, 1.2],
            right_align_cols={1, 3, 4},
        )

        summary_rows = [
            ["Subtotal (Before Discount)", pr.subtotal_formatted],
            [
                f"Commercial Discount ({pr.discount_percent:.1f}%)",
                f"- {pr.discount_amount_formatted}",
            ],
            ["Net Taxable Value", pr.taxable_amount_formatted],
            [f"GST ({pr.gst_percent:.0f}%)", pr.gst_amount_formatted],
            ["Grand Total (Inclusive of GST)", pr.grand_total_formatted],
        ]
        self._add_styled_table(
            ["Commercial Summary Component", f"Amount ({pr.currency})"],
            summary_rows,
            [4.15, 2.1],
            right_align_cols={1},
        )

        self._add_h2("Milestone Payment Schedule")
        pay_rows = [
            [
                ms.milestone,
                ms.trigger,
                f"{ms.percentage:.0f}%",
                ms.amount_formatted,
            ]
            for ms in pr.payment_schedule
        ]
        self._add_styled_table(
            ["Milestone", "Billing Trigger", "Share", f"Amount ({pr.currency})"],
            pay_rows,
            [1.6, 2.65, 0.65, 1.35],
            right_align_cols={2, 3},
        )

        self._add_h2("Commercial Assumptions & Validity")
        for assumption in self.bundle.commercial_assumptions:
            self._add_bullet(assumption)
        self.doc.add_page_break()

    # ── Page 10: ROI & Business Case ────────────────────────────────────────────
    def _build_roi_business_case(self) -> None:
        p_prop = self.bundle.proposal
        roi = self.bundle.roi
        self._add_h1("7. ROI & Business Case")

        self._add_body(
            f"Based on {p_prop.client.name}'s current operating baseline of {roi.current_cost_formatted}, this deployment "
            f"projects {roi.expected_annual_savings_formatted} in annual savings with full payback in {roi.payback_display} "
            f"and {roi.roi_percentage:.1f}% net {roi.period_months}-month ROI."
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
        self._add_styled_table(
            ["Business Case Parameter", "Value", "Basis"],
            roi_rows,
            [2.45, 1.65, 2.15],
            right_align_cols={1},
        )

        self._add_figure(
            self.bundle.chart_paths.get("roi", ""),
            f"Figure 4: 12, 24, and 36-month financial benefit trajectory for {p_prop.client.name}.",
            f"ROI Benefit Chart for {p_prop.client.name}",
            "Bar chart comparing gross operational savings against cumulative net benefit at 12, 24, and 36 months.",
        )

        self._add_body(roi.formula_note, bold_prefix="Methodology & Formula Note: ")
        self.doc.add_page_break()

    # ── Page 11: Why Us & Case Studies ──────────────────────────────────────────
    def _build_why_us(self) -> None:
        p_prop = self.bundle.proposal
        narr = self.bundle.narrative
        self._add_h1("8. Why Us & Differentiators")

        self._add_body(
            f"Designed specifically for commercial teams in {p_prop.client.industry}, {p_prop.company_name} pairs rapid "
            "deployment with enterprise-grade financial and governance controls."
        )
        for pt in narr.why_us_points:
            self._add_bullet(pt["detail"], bold_prefix=f"{pt['title']}: ")

    def _build_case_studies(self) -> None:
        p_prop = self.bundle.proposal
        self._add_h1("9. Verified Case Studies")

        if not p_prop.case_studies:
            self._add_body(
                f"Reference enterprise deployments demonstrate measurable reductions in manual proposal effort and "
                f"faster quote turnaround aligned with {p_prop.client.industry} audit benchmarks."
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
            self._add_styled_table(
                ["Client & Sector", "Challenge", "Solution", "Verified Result"],
                cs_rows,
                [1.35, 1.65, 1.65, 1.6],
            )
        self.doc.add_page_break()

    # ── Page 12: Security & Risks ───────────────────────────────────────────────
    def _build_security_and_support(self) -> None:
        p_prop = self.bundle.proposal
        self._add_h1("10. Security, Compliance & Support")

        self._add_body(
            f"{p_prop.company_name} enforces strict tenant isolation, role-based access control, and continuous "
            f"operational monitoring across all {p_prop.client.name} workflows."
        )
        self._add_styled_table(
            ["Control Domain", "Enterprise Commitment & SLA"],
            self.bundle.security_rows,
            [2.05, 4.2],
        )

    def _build_risks_and_mitigation(self) -> None:
        self._add_h1("11. Risks & Mitigation")
        self._add_styled_table(
            ["Risk ID", "Identified Risk", "Likelihood", "Mitigation Plan"],
            self.bundle.risk_rows,
            [0.65, 2.0, 0.85, 2.75],
        )
        self.doc.add_page_break()

    # ── Page 13: Terms, Next Steps & Acceptance ─────────────────────────────────
    def _build_terms_and_next_steps(self) -> None:
        p_prop = self.bundle.proposal
        self._add_h1("12. Terms, Next Steps & Acceptance")

        for heading, clause in self.bundle.terms_clauses:
            self._add_body(clause, bold_prefix=f"{heading}: ")

        self._add_h2(f"Three-Step Onboarding Call to Action for {p_prop.client.name}")
        for title, detail in self.bundle.cta_steps:
            self._add_bullet(detail, bold_prefix=f"{title}: ")

        self._add_h2("Commercial Acceptance & Authorization")
        sig_rows = [
            [
                f"For {p_prop.client.name}\n\nName: {p_prop.client.contact_name}\n"
                f"Title: {p_prop.client.contact_role}\nSignature: ____________________\nDate: ____________________",
                f"For {p_prop.company_name}\n\nName: {p_prop.prepared_by}\n"
                f"Title: {p_prop.prepared_by_title}\nSignature: ____________________\nDate: {p_prop.proposal_date.isoformat()}",
            ]
        ]
        self._add_styled_table(
            ["Client Acceptance", "Vendor Authorization"],
            sig_rows,
            [3.12, 3.13],
        )
        self.doc.add_page_break()

    # ── Page 14 (Appendix): Feature Catalog & Glossary ──────────────────────────
    def _build_appendix(self) -> None:
        p_prop = self.bundle.proposal
        self._add_h1("13. Appendix: Feature Catalog & Glossary")

        self._add_h2("Detailed Module & Requirement Traceability")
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
        self._add_styled_table(
            ["Req ID", "Capability Title", "Assigned Module", "Expected Outcome"],
            feat_rows,
            [0.65, 1.85, 1.7, 2.05],
        )

        self._add_h2("Commercial & Governance Glossary")
        self._add_styled_table(
            ["Term", "Definition"],
            self.bundle.glossary_rows,
            [1.95, 4.3],
        )
