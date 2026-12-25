#!/usr/bin/env bash
# Start de live preview in de container, geïsoleerd op het rapport in $REPORT.
set -euo pipefail
RAPPORT="${REPORT:-YYYY-Voorbeeld}"
WERKMAP="$(mktemp -d /tmp/weit-preview-XXXXXX)"
python3 scripts/workspace.py "$RAPPORT" "$WERKMAP"
python3 scripts/workspace.py "$RAPPORT" "$WERKMAP" --watch &
echo "Preview van $RAPPORT op http://localhost:8000"
cd "$WERKMAP"
exec quarto preview --host 0.0.0.0 --port 8000 --no-browser
