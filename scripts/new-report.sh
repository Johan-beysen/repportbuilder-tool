#!/usr/bin/env bash
# Scaffold a new engagement report from templates
set -euo pipefail

ENGAGEMENT="${1:?Usage: new-report.sh <engagement-name>  e.g. 2026-KlantNaam}"
REPORTS_DIR="$(dirname "$0")/../docs/reports"
TEMPLATES_DIR="$(dirname "$0")/../docs/templates"
TARGET="$REPORTS_DIR/$ENGAGEMENT"
FILTERS_DEPTH="../../../../"

if [[ -d "$TARGET" ]]; then
  echo "Error: $TARGET already exists." >&2
  exit 1
fi

# Directories
mkdir -p "$TARGET/findings" "$TARGET/uitgevoerde-exploits" "$TARGET/assets/screenshots"
mkdir -p "$TARGET/endpoints" "$TARGET/tasks"
touch "$TARGET/endpoints/.gitkeep" "$TARGET/tasks/.gitkeep"

# Report pages
cp "$TEMPLATES_DIR/pentest-report.md"           "$TARGET/index.qmd"
cp "$TEMPLATES_DIR/executive-summary.md"        "$TARGET/executive-summary.md"
cp "$TEMPLATES_DIR/bevindingen-overzicht.qmd"   "$TARGET/bevindingen-overzicht.qmd"
cp "$TEMPLATES_DIR/bevindingen-per-severity.qmd" "$TARGET/bevindingen-per-severity.qmd"
cp "$TEMPLATES_DIR/tasks.qmd"                   "$TARGET/tasks.qmd"
cp "$TEMPLATES_DIR/endpoint-matrix.qmd"         "$TARGET/endpoint-matrix.qmd"
cp "$TEMPLATES_DIR/owasp-coverage.qmd"          "$TARGET/owasp-coverage.qmd"
cp "$TEMPLATES_DIR/tasks-feedback.qmd"          "$TARGET/tasks-feedback.qmd"

# Engagement config
cp "$TEMPLATES_DIR/engagement.yml"              "$TARGET/engagement.yml"

# Lua filter metadata for finding/exploit detail pages
cat > "$TARGET/findings/_metadata.yml" <<EOF
filters:
  - ${FILTERS_DEPTH}filters/finding-meta.lua
EOF

cat > "$TARGET/uitgevoerde-exploits/_metadata.yml" <<EOF
filters:
  - ${FILTERS_DEPTH}filters/finding-meta.lua
EOF

# Scope page
cat > "$TARGET/scope.md" <<EOF
# Scope — $ENGAGEMENT

{{< include ../../snippets/boilerplate/scope-disclaimer.md >}}

## In Scope

| Target | Type | Omgeving |
|--------|------|----------|
| | | |

## Testperiode

| | |
|---|---|
| Start | YYYY-MM-DD |
| Einde | YYYY-MM-DD |
| Tester | WeIT |
EOF

echo ""
echo "Aangemaakt: $TARGET"
echo ""
echo "Voeg het volgende toe aan _quarto.yml onder website.sidebar.contents:"
echo ""
cat <<NAVEOF
      - section: "$ENGAGEMENT"
        contents:
          - text: "Overzicht"
            href: docs/reports/$ENGAGEMENT/index.qmd
          - text: "OWASP Top 10"
            href: docs/reports/$ENGAGEMENT/bevindingen-overzicht.qmd
          - text: "Severity levels"
            href: docs/reports/$ENGAGEMENT/bevindingen-per-severity.qmd
          - text: "Tasks"
            href: docs/reports/$ENGAGEMENT/tasks.qmd
          - text: "Endpoint Matrix"
            href: docs/reports/$ENGAGEMENT/endpoint-matrix.qmd
          - text: "OWASP Coverage"
            href: docs/reports/$ENGAGEMENT/owasp-coverage.qmd
          - section: "Bevindingen"
            contents:
              - section: "Critical"
                contents: []
              - section: "High"
                contents: []
              - section: "Medium"
                contents: []
              - section: "Low"
                contents: []
              - section: "Info"
                contents: []
          - section: "Annex"
            contents:
              - section: "Uitgevoerde Exploits"
                contents: []
NAVEOF
