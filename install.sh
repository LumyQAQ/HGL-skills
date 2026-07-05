#!/usr/bin/env bash
set -euo pipefail

PACKAGE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${HOME}/.agents/skills"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      TARGET="${2:?Missing value for --target}"
      shift 2
      ;;
    -h|--help)
      echo "Usage: bash install.sh [--target ~/.agents/skills]"
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

mkdir -p "$TARGET"
timestamp="$(date +%Y%m%d-%H%M%S)"

for skill_dir in "$PACKAGE_DIR"/skills/*; do
  [[ -d "$skill_dir" ]] || continue
  skill_name="$(basename "$skill_dir")"
  dest="$TARGET/$skill_name"
  if [[ -e "$dest" ]]; then
    backup="$TARGET/${skill_name}.backup.${timestamp}"
    mv "$dest" "$backup"
    echo "backed up existing $skill_name -> $backup"
  fi
  cp -R "$skill_dir" "$dest"
  echo "installed $skill_name -> $dest"
done

echo "Done. Restart Codex or open a new thread so the skills are discovered."
