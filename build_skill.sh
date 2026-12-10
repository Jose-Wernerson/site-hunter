#!/usr/bin/env bash
# Builds dist/site-hunter.zip: the Agent Skill (SKILL.md + CLI + vendored scanner)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT="$ROOT/dist/site-hunter"
rm -rf "$ROOT/dist" && mkdir -p "$OUT"
cp -r "$ROOT/skill/." "$OUT/"
cp -r "$ROOT/scanner" "$ROOT/lead_discovery" "$OUT/scripts/"
cp "$ROOT/LICENSE" "$OUT/"
find "$OUT" -name '__pycache__' -prune -exec rm -rf {} +
(cd "$ROOT/dist" && zip -qr site-hunter.zip site-hunter)
echo "Built $ROOT/dist/site-hunter.zip"
