#!/usr/bin/env bash
# Export naar één HTML-bestand:   bash scripts/export-html.sh 2026-KlantNaam [--feedback]
set -euo pipefail
source "$(dirname "$0")/_docker.sh"
soort=html; rapport=""
for a in "$@"; do
  if [[ "$a" == "--feedback" ]]; then soort=feedback; else rapport="$a"; fi
done
in_container python3 scripts/export.py "$soort" "${rapport:?Gebruik: export-html.sh <rapport> [--feedback]}"
