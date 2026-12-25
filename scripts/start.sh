#!/usr/bin/env bash
set -e
echo "[startup] Pre-render rapporten..."
python3 scripts/prerender.py
echo "[startup] Quarto preview starten op http://localhost:8000"
exec quarto preview --host 0.0.0.0 --port 8000 --no-browser
