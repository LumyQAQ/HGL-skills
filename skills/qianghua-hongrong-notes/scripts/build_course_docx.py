#!/usr/bin/env python3
# Copyright (c) 2026 Ziran Feng / yydhYYDH. All rights reserved.
"""Build a simple DOCX course note from Markdown."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
except ModuleNotFoundError as exc:
    fallback_python = (
        Path.home()
        / ".cache"
        / "codex-runtimes"
        / "codex-primary-runtime"
        / "dependencies"
        / "python"
        / "bin"
        / "python3"
    )
    if exc.name == "docx" and fallback_python.exists() and Path(sys.executable).resolve() != fallback_python.resolve():
        os.execv(str(fallback_python), [str(fallback_python), __file__, *sys.argv[1:]])
    raise SystemExit("python-docx is required. Use the Codex bundled Python runtime or install python-docx.") from exc


CJK_FONT = "宋体"
LATIN_FONT = "Times New Roman"
INK = "111111"
MUTED = "666666"


def set_run_font(run, size: float | None = None, bold: bool | None = None, color: str | None = None) -> None:
    run.font.name = LATIN_FONT
    rpr = run._element.get_or_add_rPr()
    rpr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    rpr.rFonts.set(qn("w:ascii"), LATIN_FONT)
    rpr.rFonts.set(qn("w:hAnsi"), LATIN_FONT)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor.from_string(color)


def apply_font_to_style(style, size: float, bold: bool = False, color: str = INK) -> None:
    style.font.name = LATIN_FONT
    style._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    style._element.rPr.rFonts.set(qn("w:ascii"), LATIN_FONT)
    style._element.rPr.rFonts.set(qn("w:hAnsi"), LATIN_FONT)
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor.from_string(color)


def set_paragraph_format(paragraph, before: float = 0, after: float = 6, line: float = 1.25) -> None:
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(before)
    fmt.space_after = Pt(after)
    fmt.line_spacing = line


def setup_styles(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    normal = doc.styles["Normal"]
    apply_font_to_style(normal, 11)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for style_name, size, before, after in [
        ("Heading 1", 16, 18, 10),
        ("Heading 2", 13, 14, 7),
        ("Heading 3", 12, 10, 5),
    ]:
        style = doc.styles[style_name]
        apply_font_to_style(style, size, True)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.line_spacing = 1.25

    for style_name in ["List Bullet", "List Number"]:
        style = doc.styles[style_name]
        apply_font_to_style(style, 11)
        style.paragraph_format.left_indent = Inches(0.375)
        style.paragraph_format.first_line_indent = Inches(-0.188)
        style.paragraph_format.space_after = Pt(4)
        style.paragraph_format.line_spacing = 1.25


def add_text_with_markdown_bold(paragraph, text: str, default_bold: bool = False) -> None:
    pieces = re.split(r"(\*\*[^*]+\*\*)", text)
    for piece in pieces:
        if not piece:
            continue
        is_bold = piece.startswith("**") and piece.endswith("**")
        value = piece[2:-2] if is_bold else piece
        run = paragraph.add_run(value)
        set_run_font(run, bold=(default_bold or is_bold))


def add_paragraph(doc: Document, text: str, style: str | None = None) -> None:
    paragraph = doc.add_paragraph(style=style) if style else doc.add_paragraph()
    set_paragraph_format(paragraph, after=4 if style in {"List Bullet", "List Number"} else 6)

    for sep in ["：", ":"]:
        if sep in text and len(text.split(sep, 1)[0]) <= 18:
            label, rest = text.split(sep, 1)
            r1 = paragraph.add_run(label + sep)
            set_run_font(r1, bold=True)
            add_text_with_markdown_bold(paragraph, rest)
            return

    add_text_with_markdown_bold(paragraph, text)


def add_title(doc: Document, title: str, subtitle: str | None) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    set_paragraph_format(paragraph, before=0, after=3, line=1.15)
    run = paragraph.add_run(title)
    set_run_font(run, size=22, bold=True)

    if subtitle:
        paragraph = doc.add_paragraph()
        set_paragraph_format(paragraph, before=4, after=10, line=1.25)
        run = paragraph.add_run(subtitle)
        set_run_font(run, size=12, bold=True)


def add_footer(doc: Document, footer_text: str) -> None:
    footer = doc.sections[0].footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_format(paragraph, before=0, after=0, line=1.0)
    run = paragraph.add_run(footer_text)
    set_run_font(run, size=9, color=MUTED)


def split_title(lines: list[str], explicit_title: str | None, explicit_subtitle: str | None) -> tuple[str, str | None, int]:
    if explicit_title:
        return explicit_title, explicit_subtitle, 0
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("# "):
            title = stripped[2:].strip()
            subtitle = explicit_subtitle
            for next_line in lines[index + 1 :]:
                candidate = next_line.strip()
                if candidate and not candidate.startswith("#") and not candidate.startswith("- "):
                    subtitle = candidate
                    break
                if candidate.startswith("## "):
                    break
            return title, subtitle, index + 1
    return "课程笔记", explicit_subtitle, 0


def build(md_path: Path, output: Path, title: str | None, subtitle: str | None, footer: str) -> None:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    doc_title, doc_subtitle, skip_until = split_title(lines, title, subtitle)

    doc = Document()
    setup_styles(doc)
    add_footer(doc, footer)
    add_title(doc, doc_title, doc_subtitle)

    skipped_subtitle = False
    for i, raw in enumerate(lines):
        if i < skip_until:
            continue
        line = raw.strip()
        if not line:
            continue
        if doc_subtitle and not skipped_subtitle and line == doc_subtitle:
            skipped_subtitle = True
            continue
        if line.startswith("# "):
            doc.add_paragraph(line[2:].strip(), style="Heading 1")
        elif line.startswith("## "):
            doc.add_paragraph(line[3:].strip(), style="Heading 1")
        elif line.startswith("### "):
            doc.add_paragraph(line[4:].strip(), style="Heading 2")
        elif line.startswith("#### "):
            doc.add_paragraph(line[5:].strip(), style="Heading 3")
        elif line.startswith("- "):
            add_paragraph(doc, line[2:].strip(), style="List Bullet")
        elif re.match(r"^\d+[.、]\s+", line):
            add_paragraph(doc, re.sub(r"^\d+[.、]\s+", "", line), style="List Number")
        else:
            add_paragraph(doc, line)

    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)
    print(output.resolve())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("markdown", help="Input Markdown file")
    parser.add_argument("--output", help="Output DOCX path")
    parser.add_argument("--title", help="Override document title")
    parser.add_argument("--subtitle", help="Override document subtitle")
    parser.add_argument(
        "--footer",
        default="强化营/洪榕直播课程笔记 | 学习整理，不构成投资建议",
        help="Footer text",
    )
    args = parser.parse_args()

    md_path = Path(args.markdown).expanduser()
    if not md_path.exists():
        raise SystemExit(f"Markdown file not found: {md_path}")
    output = Path(args.output).expanduser() if args.output else md_path.with_suffix(".docx")
    build(md_path, output, args.title, args.subtitle, args.footer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
