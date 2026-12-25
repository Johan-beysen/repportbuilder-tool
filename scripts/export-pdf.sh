#!/usr/bin/env bash
# Export naar PDF:   bash scripts/export-pdf.sh 2026-KlantNaam
set -euo pipefail
source "$(dirname "$0")/_docker.sh"
in_container python3 scripts/export.py pdf "${1:?Gebruik: export-pdf.sh <rapport>}"
