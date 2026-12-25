#!/usr/bin/env bash
# Live preview van één rapport:   bash scripts/preview.sh 2026-KlantNaam
set -euo pipefail
source "$(dirname "$0")/_docker.sh"
export REPORT="${1:-YYYY-Voorbeeld}"
exec docker compose up --force-recreate
