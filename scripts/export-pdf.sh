#!/usr/bin/env bash
# Export een rapport als PDF via WeasyPrint.
# Alle pagina's worden samengevoegd en omgezet naar één PDF.
#
# Gebruik (vanuit Docker-container of lokale omgeving met quarto + weasyprint):
#   bash scripts/export-pdf.sh
#   bash scripts/export-pdf.sh 2026-KlantNaam
#
# Vanuit Windows:
#   docker compose run --rm report bash scripts/export-pdf.sh 2026-KlantNaam
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPORT="${1:-YYYY-Voorbeeld}"
PORT=18765
OUTPUT_DIR="$ROOT/export"
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
OUTPUT_FILE="$OUTPUT_DIR/${REPORT}-${TIMESTAMP}.pdf"

mkdir -p "$OUTPUT_DIR"

echo "[1/4] Pre-render rapporten..."
python3 "$ROOT/scripts/prerender.py"

echo "[2/4] Quarto build..."
quarto render "$ROOT" --quiet

echo "[3/4] Pagina's samenvoegen..."
MERGED_HTML="$ROOT/_site/docs/reports/$REPORT/merged.html"
python3 "$ROOT/scripts/merge_pages_quarto.py" "$ROOT/_site" "$REPORT" "$MERGED_HTML" --pdf

echo "[4/4] PDF genereren via WeasyPrint..."
python3 -m http.server "$PORT" --directory "$ROOT/_site" --bind 127.0.0.1 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true; rm -f "$MERGED_HTML"' EXIT

for i in $(seq 1 20); do
    curl -s "http://127.0.0.1:$PORT/" >/dev/null 2>&1 && break
    sleep 0.3
done

URL="http://127.0.0.1:${PORT}/docs/reports/${REPORT}/merged.html"
echo "  $URL -> $OUTPUT_FILE"
python3 -c "from weasyprint import HTML; HTML(url='$URL').write_pdf('$OUTPUT_FILE')"

echo ""
echo "Klaar: $OUTPUT_FILE"
