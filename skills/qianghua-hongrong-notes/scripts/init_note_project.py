#!/usr/bin/env python3
# Copyright (c) 2026 Ziran Feng / yydhYYDH. All rights reserved.
"""Initialize a Hong Rong / Weilie course-note workspace from a transcript file."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile


SKILL_DIR = Path(__file__).resolve().parents[1]
TEMPLATE = SKILL_DIR / "assets" / "course-note-template.md"
WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def safe_slug(text: str) -> str:
    text = text.strip().replace("——", "-").replace("—", "-")
    text = re.sub(r"[\\/:*?\"<>|]+", "-", text)
    text = re.sub(r"\s+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text[:80] or "course-note"


def extract_docx_text(path: Path) -> str:
    with ZipFile(path) as zf:
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    paragraphs: list[str] = []
    for para in root.findall(".//w:body//w:p", WORD_NS):
        parts = [node.text or "" for node in para.findall(".//w:t", WORD_NS)]
        line = "".join(parts).strip()
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs) + "\n"


def read_source_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return extract_docx_text(path)
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8")
    raise SystemExit(f"Unsupported source type: {suffix}. Use .docx, .txt, or .md.")


def fill_template(template: str, source: Path, title: str) -> str:
    replacements = {
        "{{TITLE}}": title,
        "{{SUBTITLE}}": "待整理：课程主线、副标题或本节课关键词",
        "{{SOURCE_NAME}}": source.stem,
        "{{SOURCE_PATH}}": str(source.resolve()),
        "{{MARKET_SOURCES}}": "待补充",
    }
    for key, value in replacements.items():
        template = template.replace(key, value)
    return template


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", help="Path to .docx, .txt, or .md transcript")
    parser.add_argument("--out-root", default="outputs", help="Output root directory")
    parser.add_argument("--slug", help="Output directory slug")
    parser.add_argument("--title", help="Draft title")
    args = parser.parse_args()

    source = Path(args.source).expanduser()
    if not source.exists():
        raise SystemExit(f"Source file not found: {source}")

    title = args.title or f"{source.stem} 课程笔记"
    slug = args.slug or safe_slug(source.stem)
    out_dir = Path(args.out_root).expanduser() / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    transcript = read_source_text(source)
    transcript_path = out_dir / "transcript_raw.txt"
    transcript_path.write_text(transcript, encoding="utf-8")

    draft_path = out_dir / f"{safe_slug(title)}.md"
    if TEMPLATE.exists():
        draft = fill_template(TEMPLATE.read_text(encoding="utf-8"), source, title)
        draft_path.write_text(draft, encoding="utf-8")
    else:
        draft_path.write_text(f"# {title}\n\n", encoding="utf-8")

    source_copy = out_dir / source.name
    if source.resolve() != source_copy.resolve():
        try:
            shutil.copy2(source, source_copy)
        except OSError:
            pass

    print(f"output_dir={out_dir.resolve()}")
    print(f"transcript={transcript_path.resolve()}")
    print(f"draft={draft_path.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
