from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from .fonts import resolve_replacement_font

try:
    import pymupdf
except ImportError:  # pragma: no cover - fallback for older installs
    import fitz as pymupdf


@dataclass(frozen=True)
class InferredStyle:
    source_fontsize: float | None
    source_fontname: str | None = None
    source_color: tuple[float, float, float] | None = None
    replacement_fontname: str | None = None
    replacement_fontfile: str | None = None


@dataclass(frozen=True)
class ReplacementDetail:
    page_number: int
    source_rect: tuple[float, float, float, float]
    removed_fontname: str | None
    removed_fontsize: float | None
    removed_color: tuple[float, float, float] | None
    replacement_fontname: str
    replacement_fontfile: str | None
    replacement_fontsize: float
    replacement_color: tuple[float, float, float]


@dataclass(frozen=True)
class ReplacementReport:
    pages_touched: int
    total_replacements: int
    details: list[ReplacementDetail]


def color_int_to_rgb(color_value: int | None) -> tuple[float, float, float] | None:
    if not isinstance(color_value, int):
        return None
    red = (color_value >> 16) & 0xFF
    green = (color_value >> 8) & 0xFF
    blue = color_value & 0xFF
    return (red / 255.0, green / 255.0, blue / 255.0)


def infer_text_style(page: "pymupdf.Page", rect: "pymupdf.Rect", search_text: str) -> InferredStyle:
    """
    Try to infer the font size and font source by inspecting page text spans.
    """
    target = search_text.strip().casefold()
    text_dict = page.get_text("dict")
    candidates: list[tuple[float, float, str | None, tuple[float, float, float] | None]] = []

    for block in text_dict.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            line_spans = line.get("spans", [])
            line_text = "".join(span.get("text", "") for span in line_spans).strip()
            if not line_text:
                continue

            line_bbox = pymupdf.Rect(line["bbox"])
            if not line_bbox.intersects(rect):
                continue

            cmp_line = line_text.casefold()
            if target in cmp_line or cmp_line in target or target == cmp_line:
                for span in line_spans:
                    span_text = span.get("text", "").strip()
                    if not span_text:
                        continue
                    span_bbox = pymupdf.Rect(span["bbox"])
                    if not span_bbox.intersects(rect):
                        continue
                    size = span.get("size")
                    if isinstance(size, (int, float)):
                        area_overlap = rect.intersect(span_bbox).get_area()
                        candidates.append(
                            (
                                float(size),
                                area_overlap,
                                span.get("font"),
                                color_int_to_rgb(span.get("color")),
                            )
                        )

    if not candidates:
        return InferredStyle(source_fontsize=None)

    candidates.sort(key=lambda item: item[1], reverse=True)
    fontsize, _overlap, span_font, span_color = candidates[0]
    fontname, fontfile = resolve_replacement_font(span_font)
    return InferredStyle(
        source_fontsize=fontsize,
        source_fontname=span_font,
        source_color=span_color,
        replacement_fontname=fontname,
        replacement_fontfile=fontfile,
    )


def find_matches(page: "pymupdf.Page", search_text: str) -> list["pymupdf.Rect"]:
    """Return rectangles reported by PyMuPDF for the search text."""
    return page.search_for(search_text, flags=pymupdf.TEXT_DEHYPHENATE)


def build_insert_rect(
    page: "pymupdf.Page",
    rect: "pymupdf.Rect",
    padding: float,
    justification: str,
) -> "pymupdf.Rect":
    page_rect = page.rect
    top = min(max(rect.y0 + padding, page_rect.y0), page_rect.y1)
    bottom = max(min(page_rect.y1 - padding, page_rect.y1), page_rect.y0)

    if justification == "right":
        left = min(max(page_rect.x0 + padding, page_rect.x0), page_rect.x1)
        right = max(min(rect.x1 - padding, page_rect.x1), page_rect.x0)
    else:
        left = min(max(rect.x0 + padding, page_rect.x0), page_rect.x1)
        right = max(min(page_rect.x1 - padding, page_rect.x1), page_rect.x0)

    if right < left:
        left, right = right, left
    if bottom < top:
        top, bottom = bottom, top

    return pymupdf.Rect(left, top, right, bottom)


def alignment_for_justification(justification: str) -> int:
    return 2 if justification == "right" else 0


def replace_text_in_pdf(
    input_pdf: Path,
    output_pdf: Path,
    search_text: str,
    replace_text: str,
    fallback_fontname: str = "helv",
    forced_fontsize: float | None = None,
    padding: float = 0.0,
    justification: str = "left",
) -> ReplacementReport:
    doc = pymupdf.open(input_pdf)
    total_replacements = 0
    pages_touched = 0
    details: list[ReplacementDetail] = []

    try:
        for page in doc:
            matches = find_matches(page, search_text)
            if not matches:
                continue

            pages_touched += 1
            replacements: list[
                tuple[
                    pymupdf.Rect,
                    str | None,
                    float | None,
                    tuple[float, float, float] | None,
                    float,
                    str,
                    str | None,
                    tuple[float, float, float],
                ]
            ] = []

            for rect in matches:
                inferred_style = infer_text_style(page, rect, search_text)
                fontsize = forced_fontsize or inferred_style.source_fontsize or 11.0
                fontname = inferred_style.replacement_fontname or fallback_fontname
                replacement_color = inferred_style.source_color or (0.0, 0.0, 0.0)
                replacements.append(
                    (
                        rect,
                        inferred_style.source_fontname,
                        inferred_style.source_fontsize,
                        inferred_style.source_color,
                        fontsize,
                        fontname,
                        inferred_style.replacement_fontfile,
                        replacement_color,
                    )
                )

                # Redaction removes the old text when applied.
                page.add_redact_annot(rect, fill=False)

            page.apply_redactions()

            for (
                rect,
                removed_fontname,
                removed_fontsize,
                removed_color,
                fontsize,
                fontname,
                fontfile,
                replacement_color,
            ) in replacements:
                insert_rect = build_insert_rect(page, rect, padding, justification)
                align = alignment_for_justification(justification)

                rc = page.insert_textbox(
                    insert_rect,
                    replace_text,
                    fontfile=fontfile,
                    fontname=fontname,
                    fontsize=fontsize,
                    align=align,
                    render_mode=0,
                    color=replacement_color,
                )

                if rc < 0:
                    print(
                        f"Warning: replacement did not fit on page {page.number + 1} "
                        f"inside expanded rectangle {tuple(insert_rect)} at font size {fontsize:.2f}",
                        file=sys.stderr,
                    )

                details.append(
                    ReplacementDetail(
                        page_number=page.number + 1,
                        source_rect=(rect.x0, rect.y0, rect.x1, rect.y1),
                        removed_fontname=removed_fontname,
                        removed_fontsize=removed_fontsize,
                        removed_color=removed_color,
                        replacement_fontname=fontname,
                        replacement_fontfile=fontfile,
                        replacement_fontsize=fontsize,
                        replacement_color=replacement_color,
                    )
                )
                total_replacements += 1

        doc.save(output_pdf, garbage=4, deflate=True)
        return ReplacementReport(
            pages_touched=pages_touched,
            total_replacements=total_replacements,
            details=details,
        )
    finally:
        doc.close()
