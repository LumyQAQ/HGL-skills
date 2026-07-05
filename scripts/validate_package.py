#!/usr/bin/env python3
# Copyright (c) 2026 Ziran Feng / yydhYYDH. All rights reserved.
"""Validate the HGL skills package before publishing or installing."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FRONTMATTER_RE = re.compile(r"^---\n(?P<body>.*?)\n---\n", re.DOTALL)
REQUIRED_COPYRIGHT = "Copyright (c) 2026 Ziran Feng / yydhYYDH"


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def parse_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    if not match:
        fail(f"{path.relative_to(ROOT)} missing YAML frontmatter")
    data: dict[str, str] = {}
    for raw_line in match.group("body").splitlines():
        if not raw_line.strip() or raw_line.startswith(" "):
            continue
        if ":" not in raw_line:
            continue
        key, value = raw_line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def validate_manifest() -> list[str]:
    manifest_path = ROOT / "manifest.json"
    if not manifest_path.exists():
        fail("manifest.json missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    skills = manifest.get("skills")
    if not isinstance(skills, list) or not skills:
        fail("manifest.json must list skills")
    if manifest.get("copyright") != f"{REQUIRED_COPYRIGHT}. All rights reserved.":
        fail("manifest.json copyright notice is missing or unexpected")
    if manifest.get("license") != "HGL-Skills-Custom":
        fail("manifest.json license must be HGL-Skills-Custom")
    return [str(skill) for skill in skills]


def validate_skill(skill_name: str) -> None:
    skill_dir = ROOT / "skills" / skill_name
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        fail(f"skills/{skill_name}/SKILL.md missing")

    meta = parse_frontmatter(skill_md)
    if meta.get("name") != skill_name:
        fail(f"{skill_md.relative_to(ROOT)} name does not match directory")
    description = meta.get("description", "")
    if not description.startswith("Use when"):
        fail(f"{skill_md.relative_to(ROOT)} description must start with 'Use when'")

    text = skill_md.read_text(encoding="utf-8")
    if REQUIRED_COPYRIGHT not in text:
        fail(f"{skill_md.relative_to(ROOT)} missing copyright section")


def validate_no_junk() -> None:
    junk_names = {".DS_Store"}
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if any(part == "__pycache__" for part in path.parts):
            fail(f"junk cache found: {rel}")
        if path.name in junk_names or path.suffix == ".pyc":
            fail(f"junk file found: {rel}")


def validate_json_files() -> None:
    for path in ROOT.rglob("*.json"):
        json.loads(path.read_text(encoding="utf-8"))


def validate_install_script() -> None:
    subprocess.run(["bash", "-n", str(ROOT / "install.sh")], check=True)


def main() -> int:
    validate_no_junk()
    skills = validate_manifest()
    for skill in skills:
        validate_skill(skill)
    validate_json_files()
    validate_install_script()
    print(f"OK: validated {len(skills)} skills")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
