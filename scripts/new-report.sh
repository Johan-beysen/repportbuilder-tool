#!/usr/bin/env bash
# Nieuw rapport:   bash scripts/new-report.sh 2026-KlantNaam --klant "Klant NV"
set -euo pipefail
exec python3 "$(dirname "$0")/new_report.py" "$@"
