from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .replacer import replace_text_in_pdf


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Replace text in a non-scanned PDF using PyMuPDF."
    )
    parser.add_argument("input_pdf", help="Path to the input PDF")
    parser.add_argument("output_pdf", help="Path to the output PDF")
    parser.add_argument("search_text", help="Text to search for")
    parser.add_argument("replace_text", help="Replacement text")
    parser.add_argument(
        "--fontname",
        default="helv",
        help="Fallback font name for inserted text (default: helv)",
    )
    parser.add_argument(
        "--fontsize",
        type=float,
        default=None,
        help="Force a font size instead of trying to infer it",
    )
    parser.add_argument(
        "--padding",
        type=float,
        default=0.0,
        help="Inset applied to the replacement box (default: 0)",
    )
    parser.add_argument(
        "--justify",
        choices=("left", "right"),
        default="left",
        help="Anchor replacement text to the left or right side of the original match",
    )
    return parser


def format_color(color: tuple[float, float, float] | None) -> str:
    if color is None:
        return "unknown"
    red, green, blue = (round(channel * 255) for channel in color)
    return f"#{red:02X}{green:02X}{blue:02X}"


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    input_pdf = Path(args.input_pdf)
    output_pdf = Path(args.output_pdf)

    if not input_pdf.exists():
        print(f"Error: input file not found: {input_pdf}", file=sys.stderr)
        return 1

    if not input_pdf.is_file():
        print(f"Error: input path is not a file: {input_pdf}", file=sys.stderr)
        return 1

    if not args.search_text:
        print("Error: search_text must not be empty", file=sys.stderr)
        return 1

    try:
        report = replace_text_in_pdf(
            input_pdf=input_pdf,
            output_pdf=output_pdf,
            search_text=args.search_text,
            replace_text=args.replace_text,
            fallback_fontname=args.fontname,
            forced_fontsize=args.fontsize,
            padding=args.padding,
            justification=args.justify,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        "Done. "
        f"Pages touched: {report.pages_touched}; "
        f"replacements made: {report.total_replacements}"
    )
    for index, detail in enumerate(report.details, start=1):
        rect = ", ".join(f"{value:.2f}" for value in detail.source_rect)
        removed_font = detail.removed_fontname or "unknown"
        removed_size = (
            f"{detail.removed_fontsize:.2f}" if detail.removed_fontsize is not None else "unknown"
        )
        removed_color = format_color(detail.removed_color)
        replacement_font = detail.replacement_fontname
        if detail.replacement_fontfile:
            replacement_font = f"{replacement_font} ({detail.replacement_fontfile})"
        replacement_color = format_color(detail.replacement_color)
        print(
            f"[{index}] page={detail.page_number} "
            f"rect=({rect}) "
            f"removed_font={removed_font} "
            f"removed_size={removed_size} "
            f"removed_color={removed_color} "
            f"replacement_font={replacement_font} "
            f"replacement_size={detail.replacement_fontsize:.2f} "
            f"replacement_color={replacement_color}"
        )
    print(f"Saved: {output_pdf}")
    return 0
