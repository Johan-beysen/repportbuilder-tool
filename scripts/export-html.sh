#!/usr/bin/env bash
# Export een rapport als standalone HTML via monolith.
# Alle pagina's worden samengevoegd in één navigeerbaar bestand.
#
# Gebruik (vanuit Docker-container of lokale omgeving met quarto + monolith):
#   bash scripts/export-html.sh
#   bash scripts/export-html.sh 2026-KlantNaam
#   bash scripts/export-html.sh 2026-KlantNaam --feedback
#
# Vanuit Windows:
#   docker compose run --rm report bash scripts/export-html.sh 2026-KlantNaam
#   docker compose run --rm report bash scripts/export-html.sh 2026-KlantNaam --feedback
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT=18765
OUTPUT_DIR="$ROOT/export"
TIMESTAMP=$(date +%Y%m%d-%H%M%S)

# Parse arguments — report name and optional --feedback flag
REPORT=""
FEEDBACK=false
for arg in "$@"; do
    case "$arg" in
        --feedback) FEEDBACK=true ;;
        *)          [[ -z "$REPORT" ]] && REPORT="$arg" ;;
    esac
done
REPORT="${REPORT:-YYYY-Voorbeeld}"

if [[ "$FEEDBACK" == "true" ]]; then
    OUTPUT_FILE="$OUTPUT_DIR/${REPORT}-feedback-${TIMESTAMP}.html"
else
    OUTPUT_FILE="$OUTPUT_DIR/${REPORT}-${TIMESTAMP}.html"
fi

if ! command -v monolith &>/dev/null; then
    echo "FOUT: monolith niet gevonden." >&2
    echo "      In Docker is dit al beschikbaar. Op de host: https://github.com/Y2Z/monolith/releases" >&2
    exit 1
fi

mkdir -p "$OUTPUT_DIR"

if [[ "$FEEDBACK" == "true" ]]; then
    echo "[1/4] Pre-render rapporten (feedback mode)..."
    python3 "$ROOT/scripts/prerender.py" --feedback
else
    echo "[1/4] Pre-render rapporten..."
    python3 "$ROOT/scripts/prerender.py"
fi

echo "[2/4] Quarto build..."
quarto render "$ROOT" --quiet

# Start tijdelijke HTTP server
python3 -m http.server "$PORT" --directory "$ROOT/_site" --bind 127.0.0.1 &
SERVER_PID=$!

if [[ "$FEEDBACK" == "true" ]]; then
    FEEDBACK_HTML="$ROOT/_site/docs/reports/$REPORT/tasks-feedback.html"
    trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT

    for i in $(seq 1 20); do
        curl -s "http://127.0.0.1:$PORT/" >/dev/null 2>&1 && break
        sleep 0.3
    done

    if [[ ! -f "$FEEDBACK_HTML" ]]; then
        echo "FOUT: $FEEDBACK_HTML niet gevonden." >&2
        echo "      Zorg dat tasks-feedback.qmd aanwezig is in het rapport." >&2
        exit 1
    fi

    echo "[3/4] Feedback pagina klaarzetten..."
    echo "[4/4] Assets inbakken met monolith..."
    URL="http://127.0.0.1:${PORT}/docs/reports/${REPORT}/tasks-feedback.html"
    echo "  $URL -> $OUTPUT_FILE"
    monolith "$URL" --no-audio --no-video --quiet -o "$OUTPUT_FILE"
else
    MERGED_HTML="$ROOT/_site/docs/reports/$REPORT/merged.html"
    trap 'kill "$SERVER_PID" 2>/dev/null || true; rm -f "$MERGED_HTML"' EXIT

    echo "[3/4] Pagina's samenvoegen..."
    python3 "$ROOT/scripts/merge_pages_quarto.py" "$ROOT/_site" "$REPORT" "$MERGED_HTML"

    for i in $(seq 1 20); do
        curl -s "http://127.0.0.1:$PORT/" >/dev/null 2>&1 && break
        sleep 0.3
    done

    echo "[4/4] Assets inbakken met monolith..."
    URL="http://127.0.0.1:${PORT}/docs/reports/${REPORT}/merged.html"
    echo "  $URL -> $OUTPUT_FILE"
    monolith "$URL" --no-audio --no-video --quiet -o "$OUTPUT_FILE"
fi

echo ""
echo "Klaar: $OUTPUT_FILE"
