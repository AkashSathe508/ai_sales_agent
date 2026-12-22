"""
Presentation Adapters for MCP presentation tool calls.

Provides:
- PresentationAdapterProtocol
- LocalPresentationAdapter (uses python-pptx to generate themed 16:9 decks)
- MockPresentationAdapter (in-memory adapter for testing without disk/external deps)
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from app.config.settings import get_settings
from app.observability.logging import get_logger

logger = get_logger(__name__)


@runtime_checkable
class PresentationAdapterProtocol(Protocol):
    """Protocol for presentation generation adapters."""

    async def execute_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Execute an allowlisted presentation operation."""
        ...


class MockPresentationAdapter:
    """Mock adapter with identical interface for testing and isolated verification."""

    def __init__(self) -> None:
        self.presentations: dict[str, dict[str, Any]] = {}

    async def execute_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        match tool_name:
            case "create_presentation":
                pres_id = arguments.get("presentation_id") or f"pres_{uuid.uuid4().hex[:8]}"
                self.presentations[pres_id] = {
                    "presentation_id": pres_id,
                    "title": arguments["title"],
                    "subtitle": arguments.get("subtitle", ""),
                    "slides": [{"title": arguments["title"], "notes": ""}],
                }
                return {"presentation_id": pres_id, "status": "created"}

            case "add_slide" | "add_table" | "add_chart":
                pres_id = arguments["presentation_id"]
                pres = self.presentations.setdefault(pres_id, {"slides": []})
                pres["slides"].append({"title": arguments["title"], "notes": ""})
                return {"presentation_id": pres_id, "slide_index": len(pres["slides"]) - 1}

            case "add_notes":
                pres_id = arguments["presentation_id"]
                idx = int(arguments["slide_index"])
                pres = self.presentations.get(pres_id)
                if pres and 0 <= idx < len(pres["slides"]):
                    pres["slides"][idx]["notes"] = arguments["notes"]
                return {"presentation_id": pres_id, "status": "notes_added"}

            case "add_title":
                pres_id = arguments["presentation_id"]
                if pres_id in self.presentations:
                    self.presentations[pres_id]["title"] = arguments["title"]
                return {"presentation_id": pres_id, "status": "title_updated"}

            case "add_content" | "add_image":
                return {"presentation_id": arguments["presentation_id"], "status": "ok"}

            case "export_pptx":
                pres_id = arguments["presentation_id"]
                pres = self.presentations.get(pres_id, {"slides": []})
                return {
                    "presentation_id": pres_id,
                    "status": "exported",
                    "file_path": str(Path("data") / "presentations" / f"{pres_id}.pptx"),
                    "file_size_bytes": 1024 * (len(pres.get("slides", [])) + 1),
                    "slide_count": len(pres.get("slides", [])),
                }

            case _:
                return {"status": "unhandled"}


class LocalPresentationAdapter:
    """
    Themed 16:9 PowerPoint generator utilizing python-pptx.
    Enforces slide bounds, consistent typography, brand colors, tables, charts, and footers.
    """

    SLIDE_WIDTH_IN = 13.333
    SLIDE_HEIGHT_IN = 7.5

    def __init__(self, output_dir: str | Path = Path("data") / "presentations") -> None:
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._active_decks: dict[str, Any] = {}
        self._deck_metadata: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _colors():
        from pptx.dml.color import RGBColor

        return {
            "indigo": RGBColor(0x4F, 0x46, 0xE5),
            "navy": RGBColor(0x0F, 0x17, 0x2A),
            "slate": RGBColor(0x33, 0x41, 0x55),
            "muted": RGBColor(0x64, 0x74, 0x8B),
            "emerald": RGBColor(0x05, 0x96, 0x69),
            "surface": RGBColor(0xF8, 0xFA, 0xFC),
            "border": RGBColor(0xCB, 0xD5, 0xE1),
            "white": RGBColor(0xFF, 0xFF, 0xFF),
        }

    def _add_chrome(self, slide, title_text: str, slide_num: int, company: str, brand: str) -> None:
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches, Pt

        c = self._colors()
        # Top accent strip
        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(self.SLIDE_WIDTH_IN), Inches(0.12)
        )
        bar.fill.solid()
        bar.fill.fore_color.rgb = c["indigo"]
        bar.line.fill.background()

        # Header title box
        tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.28), Inches(12.1), Inches(0.75))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = title_text[:110]
        p.font.name = "Calibri"
        p.font.size = Pt(24)
        p.font.bold = True
        p.font.color.rgb = c["navy"]

        # Thin divider under header
        div = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.08), Inches(12.13), Inches(0.02)
        )
        div.fill.solid()
        div.fill.fore_color.rgb = c["border"]
        div.line.fill.background()

        # Footer
        ft = slide.shapes.add_textbox(Inches(0.6), Inches(7.05), Inches(12.13), Inches(0.32))
        ftf = ft.text_frame
        fp = ftf.paragraphs[0]
        fp.text = f"{brand}  |  {company}  |  Confidential  |  Slide {slide_num}"
        fp.font.name = "Calibri"
        fp.font.size = Pt(10)
        fp.font.color.rgb = c["muted"]

    @staticmethod
    def _fit_font_size(items: list[str]) -> int:
        total_chars = sum(len(x) for x in items)
        if total_chars > 900 or len(items) > 7:
            return 12
        if total_chars > 550 or len(items) > 5:
            return 14
        return 16

    def _add_bullets(
        self, slide, left: float, top: float, width: float, height: float, items: list[str]
    ) -> None:
        from pptx.util import Inches, Pt

        c = self._colors()
        cleaned = [str(item).strip() for item in items if str(item).strip()][:8]
        font_pt = self._fit_font_size(cleaned)
        box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        tf = box.text_frame
        tf.word_wrap = True
        for idx, text in enumerate(cleaned):
            p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
            trimmed = text if len(text) <= 260 else f"{text[:257]}..."
            p.text = f"• {trimmed}"
            p.font.name = "Calibri"
            p.font.size = Pt(font_pt)
            p.font.color.rgb = c["slate"]
            p.space_after = Pt(8)

    async def execute_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        from pptx import Presentation
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches, Pt

        c = self._colors()
        brand = get_settings().app.brand_name

        match tool_name:
            case "create_presentation":
                pres_id = arguments.get("presentation_id") or f"pres_{uuid.uuid4().hex[:8]}"
                prs = Presentation()
                prs.slide_width = Inches(self.SLIDE_WIDTH_IN)
                prs.slide_height = Inches(self.SLIDE_HEIGHT_IN)
                blank = prs.slide_layouts[6]
                slide = prs.slides.add_slide(blank)

                # Dark navy hero background on Title Slide
                bg = slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE,
                    Inches(0),
                    Inches(0),
                    Inches(self.SLIDE_WIDTH_IN),
                    Inches(self.SLIDE_HEIGHT_IN),
                )
                bg.fill.solid()
                bg.fill.fore_color.rgb = c["navy"]
                bg.line.fill.background()

                accent = slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.4), Inches(0.14), Inches(4.5)
                )
                accent.fill.solid()
                accent.fill.fore_color.rgb = c["indigo"]
                accent.line.fill.background()

                tb = slide.shapes.add_textbox(Inches(1.2), Inches(1.5), Inches(11.2), Inches(3.2))
                tf = tb.text_frame
                tf.word_wrap = True
                p0 = tf.paragraphs[0]
                p0.text = brand.upper()
                p0.font.name = "Calibri"
                p0.font.size = Pt(14)
                p0.font.bold = True
                p0.font.color.rgb = c["emerald"]

                p1 = tf.add_paragraph()
                p1.text = arguments["title"]
                p1.font.name = "Calibri"
                p1.font.size = Pt(36)
                p1.font.bold = True
                p1.font.color.rgb = c["white"]
                p1.space_before = Pt(14)

                p2 = tf.add_paragraph()
                p2.text = arguments.get("subtitle", "Enterprise Proposal & Business Case")
                p2.font.name = "Calibri"
                p2.font.size = Pt(18)
                p2.font.color.rgb = c["border"]
                p2.space_before = Pt(12)

                prepared_by = arguments.get("prepared_by") or brand
                date_str = arguments.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
                meta_box = slide.shapes.add_textbox(
                    Inches(1.2), Inches(5.3), Inches(11.2), Inches(0.8)
                )
                mp = meta_box.text_frame.paragraphs[0]
                mp.text = f"Prepared by: {prepared_by}   |   Date: {date_str}   |   Confidential"
                mp.font.name = "Calibri"
                mp.font.size = Pt(13)
                mp.font.color.rgb = c["muted"]

                company = arguments.get("company") or "Client"
                self._active_decks[pres_id] = prs
                self._deck_metadata[pres_id] = {
                    "presentation_id": pres_id,
                    "title": arguments["title"],
                    "company": company,
                    "slide_count": 1,
                }
                return {"presentation_id": pres_id, "status": "created"}

            case "add_slide":
                pres_id = arguments["presentation_id"]
                prs = self._active_decks[pres_id]
                meta = self._deck_metadata[pres_id]
                slide_num = len(prs.slides) + 1
                slide = prs.slides.add_slide(prs.slide_layouts[6])
                self._add_chrome(slide, arguments["title"], slide_num, meta["company"], brand)

                layout = arguments.get("layout", "bullets")
                if layout == "two_column":
                    left_items = arguments.get("left_items", [])
                    right_items = arguments.get("right_items", [])
                    left_title = arguments.get("left_title", "Key Points")
                    right_title = arguments.get("right_title", "Details")

                    for idx, (lx, heading, items) in enumerate(
                        [(0.6, left_title, left_items), (6.8, right_title, right_items)]
                    ):
                        card = slide.shapes.add_shape(
                            MSO_SHAPE.ROUNDED_RECTANGLE,
                            Inches(lx),
                            Inches(1.35),
                            Inches(5.9),
                            Inches(5.4),
                        )
                        card.fill.solid()
                        card.fill.fore_color.rgb = c["surface"]
                        card.line.color.rgb = c["border"]

                        ht = slide.shapes.add_textbox(
                            Inches(lx + 0.2), Inches(1.5), Inches(5.5), Inches(0.45)
                        )
                        hp = ht.text_frame.paragraphs[0]
                        hp.text = heading
                        hp.font.name = "Calibri"
                        hp.font.size = Pt(16)
                        hp.font.bold = True
                        hp.font.color.rgb = c["indigo"]

                        self._add_bullets(slide, lx + 0.2, 2.05, 5.5, 4.5, items)
                elif layout == "architecture":
                    steps = arguments.get("content", [])[:4]
                    box_w = 2.65
                    gap = 0.45
                    start_x = 0.65
                    for i, step in enumerate(steps):
                        x = start_x + i * (box_w + gap)
                        box = slide.shapes.add_shape(
                            MSO_SHAPE.ROUNDED_RECTANGLE,
                            Inches(x),
                            Inches(2.2),
                            Inches(box_w),
                            Inches(3.2),
                        )
                        box.fill.solid()
                        box.fill.fore_color.rgb = c["surface"]
                        box.line.color.rgb = c["indigo"]

                        tb = slide.shapes.add_textbox(
                            Inches(x + 0.15), Inches(2.4), Inches(box_w - 0.3), Inches(2.8)
                        )
                        tf = tb.text_frame
                        tf.word_wrap = True
                        p = tf.paragraphs[0]
                        p.text = f"Step {i + 1}"
                        p.font.name = "Calibri"
                        p.font.size = Pt(12)
                        p.font.bold = True
                        p.font.color.rgb = c["indigo"]

                        p2 = tf.add_paragraph()
                        p2.text = str(step)[:180]
                        p2.font.name = "Calibri"
                        p2.font.size = Pt(14)
                        p2.font.color.rgb = c["navy"]
                        p2.space_before = Pt(10)

                        if i < len(steps) - 1:
                            arrow = slide.shapes.add_shape(
                                MSO_SHAPE.RIGHT_ARROW,
                                Inches(x + box_w + 0.08),
                                Inches(3.6),
                                Inches(0.28),
                                Inches(0.35),
                            )
                            arrow.fill.solid()
                            arrow.fill.fore_color.rgb = c["indigo"]
                            arrow.line.fill.background()
                else:
                    self._add_bullets(slide, 0.65, 1.35, 12.0, 5.4, arguments.get("content", []))

                meta["slide_count"] = len(prs.slides)
                return {"presentation_id": pres_id, "slide_index": len(prs.slides) - 1}

            case "add_table":
                pres_id = arguments["presentation_id"]
                prs = self._active_decks[pres_id]
                meta = self._deck_metadata[pres_id]
                slide_num = len(prs.slides) + 1
                slide = prs.slides.add_slide(prs.slide_layouts[6])
                self._add_chrome(slide, arguments["title"], slide_num, meta["company"], brand)

                headers: list[str] = arguments["headers"]
                rows: list[list[str]] = arguments["rows"]
                n_rows = len(rows) + 1
                n_cols = len(headers)
                table_shape = slide.shapes.add_table(
                    n_rows,
                    n_cols,
                    Inches(0.6),
                    Inches(1.4),
                    Inches(12.1),
                    Inches(min(5.2, 0.55 * n_rows + 0.4)),
                )
                table = table_shape.table

                for col_idx, header_text in enumerate(headers):
                    cell = table.cell(0, col_idx)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = c["indigo"]
                    p = cell.text_frame.paragraphs[0]
                    p.text = str(header_text)
                    p.font.name = "Calibri"
                    p.font.size = Pt(12)
                    p.font.bold = True
                    p.font.color.rgb = c["white"]

                for r_idx, row_vals in enumerate(rows, start=1):
                    is_total = r_idx == len(rows) and str(row_vals[0]).lower().startswith("total")
                    for c_idx, val in enumerate(row_vals):
                        cell = table.cell(r_idx, c_idx)
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = (
                            c["surface"] if (r_idx % 2 == 1 or is_total) else c["white"]
                        )
                        p = cell.text_frame.paragraphs[0]
                        p.text = str(val)
                        p.font.name = "Calibri"
                        p.font.size = Pt(12)
                        p.font.bold = is_total
                        p.font.color.rgb = c["navy"]

                if arguments.get("footnote"):
                    fn = slide.shapes.add_textbox(
                        Inches(0.6), Inches(6.55), Inches(12.1), Inches(0.4)
                    )
                    fp = fn.text_frame.paragraphs[0]
                    fp.text = str(arguments["footnote"])[:220]
                    fp.font.name = "Calibri"
                    fp.font.size = Pt(11)
                    fp.font.color.rgb = c["muted"]

                meta["slide_count"] = len(prs.slides)
                return {"presentation_id": pres_id, "slide_index": len(prs.slides) - 1}

            case "add_chart":
                pres_id = arguments["presentation_id"]
                prs = self._active_decks[pres_id]
                meta = self._deck_metadata[pres_id]
                slide_num = len(prs.slides) + 1
                slide = prs.slides.add_slide(prs.slide_layouts[6])
                self._add_chrome(slide, arguments["title"], slide_num, meta["company"], brand)

                # KPI cards along top if provided
                kpis: list[dict[str, str]] = arguments.get("kpis", [])[:4]
                if kpis:
                    card_w = 2.85
                    gap = 0.24
                    for idx, kpi in enumerate(kpis):
                        x = 0.6 + idx * (card_w + gap)
                        card = slide.shapes.add_shape(
                            MSO_SHAPE.ROUNDED_RECTANGLE,
                            Inches(x),
                            Inches(1.3),
                            Inches(card_w),
                            Inches(1.2),
                        )
                        card.fill.solid()
                        card.fill.fore_color.rgb = c["surface"]
                        card.line.color.rgb = c["border"]

                        tb = slide.shapes.add_textbox(
                            Inches(x + 0.15), Inches(1.4), Inches(card_w - 0.3), Inches(1.0)
                        )
                        tf = tb.text_frame
                        p0 = tf.paragraphs[0]
                        p0.text = kpi.get("label", "")
                        p0.font.name = "Calibri"
                        p0.font.size = Pt(11)
                        p0.font.color.rgb = c["muted"]
                        p1 = tf.add_paragraph()
                        p1.text = kpi.get("value", "")
                        p1.font.name = "Calibri"
                        p1.font.size = Pt(20)
                        p1.font.bold = True
                        p1.font.color.rgb = c["indigo"]
                        p1.space_before = Pt(4)

                chart_data = CategoryChartData()
                chart_data.categories = arguments["categories"]
                for s in arguments["series"]:
                    chart_data.add_series(s["name"], s["values"])

                chart_top = 2.7 if kpis else 1.45
                chart_h = 4.15 if kpis else 5.35
                slide.shapes.add_chart(
                    XL_CHART_TYPE.COLUMN_CLUSTERED,
                    Inches(0.6),
                    Inches(chart_top),
                    Inches(12.1),
                    Inches(chart_h),
                    chart_data,
                )

                meta["slide_count"] = len(prs.slides)
                return {"presentation_id": pres_id, "slide_index": len(prs.slides) - 1}

            case "add_notes":
                pres_id = arguments["presentation_id"]
                prs = self._active_decks[pres_id]
                idx = int(arguments["slide_index"])
                if 0 <= idx < len(prs.slides):
                    notes_slide = prs.slides[idx].notes_slide
                    notes_slide.notes_text_frame.text = str(arguments["notes"])
                return {"presentation_id": pres_id, "status": "notes_added"}

            case "add_title":
                pres_id = arguments["presentation_id"]
                prs = self._active_decks[pres_id]
                if prs.slides and prs.slides[0].shapes.title:
                    prs.slides[0].shapes.title.text = arguments["title"]
                return {"presentation_id": pres_id, "status": "title_updated"}

            case "add_content":
                return await self.execute_tool(
                    "add_slide",
                    {
                        "presentation_id": arguments["presentation_id"],
                        "title": arguments.get("title", "Details"),
                        "content": arguments["content"],
                    },
                )

            case "add_image":
                pres_id = arguments["presentation_id"]
                prs = self._active_decks[pres_id]
                slide_idx = int(arguments.get("slide_index", len(prs.slides) - 1))
                img_path = Path(arguments["image_path"])
                if img_path.is_file() and 0 <= slide_idx < len(prs.slides):
                    prs.slides[slide_idx].shapes.add_picture(
                        str(img_path), Inches(0.8), Inches(1.5), width=Inches(5.0)
                    )
                return {"presentation_id": pres_id, "status": "image_added"}

            case "export_pptx":
                pres_id = arguments["presentation_id"]
                prs = self._active_decks[pres_id]
                filename = arguments.get("filename") or f"{pres_id}.pptx"
                out_path = self._output_dir / filename
                out_path.parent.mkdir(parents=True, exist_ok=True)
                prs.save(str(out_path))
                size = out_path.stat().st_size
                return {
                    "presentation_id": pres_id,
                    "status": "exported",
                    "file_path": str(out_path),
                    "file_size_bytes": size,
                    "slide_count": len(prs.slides),
                }

            case _:
                raise ValueError(f"Unsupported presentation tool operation: {tool_name}")
