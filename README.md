# WeIT Security Report Builder

Quarto-gebaseerde rapporttool voor WeIT-securityonderzoeken. Findings schrijf je als losse Markdown-bestanden met YAML frontmatter; `prerender.py` genereert automatisch OWASP-tabellen, severity-overzichten en executive summary. De export-pipeline bundelt alles in één zelfstandig HTML- of PDF-bestand.

De tool heeft ook een **Task & Endpoint tracking laag**: endpoints en testtaken bijhouden als losse `.md`-bestanden, met automatische endpoint-matrix, OWASP coverage-tabel en een afgeschermde feedback export voor klantreviews.

---

## Stack

| Component | Rol |
|-----------|-----|
| **Quarto** | Markdown → HTML site (renderengine) |
| **prerender.py** | Genereert alle `_generated/` bestanden vóór de Quarto-build |
| **merge_pages_quarto.py** | Voegt alle HTML-pagina's samen in één navigeerbaar bestand (SPA of PDF-lay-out) |
| **monolith** | Bakt alle CSS/JS/afbeeldingen inline in de samengevoegde HTML |
| **WeasyPrint** | Converteert de samengevoegde HTML naar PDF |
| **Docker** | Bevat alle tools; geen lokale installaties nodig |
| **Lua filter** (`filters/finding-meta.lua`) | Voegt automatisch een styled header in op finding- en exploit-detailpagina's |

---

## Vereisten

| Tool | Installatie |
|------|-------------|
| Docker Desktop | [docker.com/get-started](https://www.docker.com/get-started/) |

> Geen lokale Python, Quarto of monolith nodig — alles zit in de container.

---

## Snel starten

```bash
docker compose build
docker compose up
```

Open `http://localhost:8000` in je browser. Live reload is actief.

Bij een update van de Dockerfile (bijv. nieuwe Quarto- of monolith-versie):

```bash
docker compose build
```

---

## Projectstructuur

```
RepportbuilderTool/
├── _quarto.yml                    # Quarto-siteconfiguratie + sidebar-navigatie
├── Dockerfile                     # Python 3.12 + Quarto + monolith + WeasyPrint
├── docker-compose.yml             # Bind-mount + port 8000
├── requirements.txt               # Python-deps: pyyaml, markdown, weasyprint, pygments
├── index.qmd                      # Root-index (startpagina van de preview)
│
├── docs/
│   ├── assets/
│   │   ├── css/
│   │   │   └── weit.css           # WeIT-branding, alle component-stijlen
│   │   ├── js/
│   │   │   └── custom.js          # Sorting + kleurcodering in OWASP-tabellen
│   │   └── images/
│   │       ├── weit-logo.png      # WeIT-logo / favicon
│   │       └── weit-banner.png    # WeIT-banner voor titelblad en startpagina
│   │
│   ├── templates/                 # Startbestanden voor nieuwe rapporten
│   │   ├── pentest-report.md      # Cover + exec summary (→ wordt index.qmd)
│   │   ├── executive-summary.md   # Samenvatting + <!-- RISK_OVERVIEW --> placeholder
│   │   ├── bevindingen-overzicht.qmd
│   │   ├── bevindingen-per-severity.qmd
│   │   ├── tasks.qmd              # Task board
│   │   ├── endpoint-matrix.qmd    # Endpoint × task type matrix
│   │   ├── owasp-coverage.qmd     # OWASP coverage tabel
│   │   ├── tasks-feedback.qmd     # Feedback export (nooit in normale export)
│   │   ├── engagement.yml         # Task types configuratie
│   │   └── finding.md             # Leeg finding-bestand
│   │
│   ├── snippets/                  # Herbruikbare tekstblokken
│   │   ├── boilerplate/
│   │   │   ├── confidentiality.md
│   │   │   ├── scope-disclaimer.md
│   │   │   └── weit-kmo-portefeuille.md
│   │   ├── methodology/
│   │   │   └── owasp-top10.md
│   │   ├── findings/
│   │   │   └── missing-security-headers.md
│   │   └── remediation/
│   │       └── patch-management.md
│   │
│   └── reports/
│       ├── 2026-KlantNaam/           # Volledig uitgewerkt voorbeeldrapport (30 findings)
│       ├── 2026-Johan-Annonimized-repport/   # Geanonimiseerde versie (demo in sidebar)
│       └── YYYY-Voorbeeld/        # Minimaal sjabloon
│
├── filters/
│   └── finding-meta.lua           # Lua-filter: styled header op finding-detailpagina's
│
├── scripts/
│   ├── start.sh                   # Docker CMD: prerender + quarto preview
│   ├── new-report.sh              # Nieuw engagement scaffolden (Bash)
│   ├── new-report.ps1             # Nieuw engagement scaffolden (Windows)
│   ├── export-html.sh             # Export → standalone HTML, optioneel --feedback (Bash)
│   ├── export-html.ps1            # Export → standalone HTML, optioneel -Feedback (Windows)
│   ├── export-pdf.sh              # Export → PDF (Bash/Docker)
│   ├── prerender.py               # Pre-render hook (genereert _generated/ bestanden)
│   └── merge_pages_quarto.py      # Samenvoeger: multi-pagina HTML → 1 bestand
│
└── export/                        # Gegenereerde standalone HTML/PDF exports
```

**Structuur per engagement** (`docs/reports/2026-KlantNaam/`):

```
index.qmd                      # Cover + executive summary
executive-summary.md           # Vrije tekst + <!-- RISK_OVERVIEW --> placeholder
scope.md
bevindingen-overzicht.qmd      # OWASP Top 10 tabel
bevindingen-per-severity.qmd   # Findings per severity
tasks.qmd                      # Task board (werktijdens het pentest)
endpoint-matrix.qmd            # Endpoint × task type coverage
owasp-coverage.qmd             # OWASP categorieën × tasks × findings
tasks-feedback.qmd             # Feedback export (uitgesloten van normale export)
engagement.yml                 # Task types voor dit engagement
findings/
  _metadata.yml                # Activeert finding-meta.lua filter
  ReflectedXSS.md
  ...
uitgevoerde-exploits/
  _metadata.yml
  ...
endpoints/
  ENDP-001-login-api.md
  ...
tasks/
  TASK-001-xss-login.md
  ...
assets/screenshots/
_generated/                    # Auto-gegenereerd door prerender.py
```

> Klantmappen (`docs/reports/YYYY-*/`) staan in `.gitignore` — bewaar rapporten op beveiligde opslag.

---

## Workflow

### 1. Nieuw engagement aanmaken

**Bash (in Docker of macOS/Linux):**
```bash
docker compose exec report bash scripts/new-report.sh 2026-KlantNaam
```

**Windows:**
```powershell
.\scripts\new-report.ps1 -Engagement 2026-KlantNaam
```

Het script maakt de volledige mapstructuur aan en print de YAML-blok die je toevoegt aan `_quarto.yml` onder `website.sidebar.contents`.

---

### 2. Endpoints registreren

Maak één `.md`-bestand per endpoint in `endpoints/`. De bestandsnaam begint met het ID — dat ID is ook de naam van de Caido replay collection.

**Bestandsnaam:** `ENDP-001-login-api.md`

```markdown
---
title: "Login API"
url: /api/v1/auth/login
methods: [POST, OPTIONS]
auth_required: false
tech_stack: ""
notes: ""
---
```

VS Code snippet: `weit-endpoint`

| Veld | Verplicht | Toelichting |
|------|-----------|-------------|
| `title` | ja | Leesbare naam |
| `url` | ja | Pad of volledig URL |
| `methods` | nee | Lijst van HTTP-methodes |
| `auth_required` | nee | `true` of `false` |
| `tech_stack` | nee | Bijv. `Laravel`, `Spring Boot` |
| `notes` | nee | Vrije notitie, zichtbaar in rapport |

---

### 3. Tasks bijhouden

Maak één `.md`-bestand per taak in `tasks/`. Het prefix van de bestandsnaam is het ID.

**Bestandsnaam:** `TASK-001-xss-login-api.md`

```markdown
---
title: "XSS testing op login endpoint"
type: xss
endpoints:
  - ENDP-001
owasp: A03:2025
priority: high
status: in-progress
caido_collection: TASK-001
notes: |
  Alle inputvelden getest op reflected en stored XSS.
  Username-parameter bleek vatbaar.
internal_notes: |
  Hint van collega: encoding bypass — ook checken op registratie flow.
findings:
  - ReflectedXSSAuth
  - StoredXSS
---
```

> `internal_notes` is **nooit** zichtbaar in de publieke HTML/PDF export. Enkel in de feedback export.

VS Code snippet: `weit-task`

**YAML-velden:**

| Veld | Verplicht | Waarden |
|------|-----------|---------|
| `title` | ja | Leesbare titel |
| `type` | ja | zie `engagement.yml` |
| `endpoints` | nee | lijst van `ENDP-` IDs |
| `owasp` | nee | `A01:2025`…`A10:2025` of `API1`…`API10` |
| `priority` | nee | `critical` `high` `medium` `low` |
| `status` | ja | `todo` `in-progress` `feedback-needed` `done` `skipped` |
| `caido_collection` | nee | naam van de Caido replay collection |
| `notes` | nee | zichtbaar in rapport én feedback |
| `internal_notes` | nee | **alleen** in feedback export |
| `findings` | nee | lijst van finding-slugs (bestandsnaam zonder `.md`) |

**Status-flow:** `todo` → `in-progress` → `feedback-needed` → `done`

---

### 4. Engagement types configureren

`engagement.yml` in de root van het rapport bepaalt de task types voor de endpoint-matrix en badge-validatie:

```yaml
task_types:
  - xss
  - sqli
  - bac
  - idor
  - csrf
  - method-enforcement
  - auth-bypass
  - ssrf
  - info-disclosure
  - tls-config
  - header-check
  - business-logic
  # Engagement-specifiek:
  # - jwt-attack
  # - graphql-introspection
```

Als `engagement.yml` niet bestaat valt `prerender.py` terug op de standaardlijst. Onbekende types in tasks worden getoond as-is.

---

### 5. Findings schrijven

Maak één `.md`-bestand per finding in `findings/`:

```markdown
---
title: "Reflected XSS op zoekpagina"
severity: high          # critical | high | medium | low | info
owasp: A03:2025         # of API1, API2, … voor API-rapporten
component: "/search?q="
---

### Vaststellingen

Wat is er gevonden, hoe reproduceerbaar.

### Impact

Wat kan een aanvaller bereiken.

### Aanbevelingen

- Aanbeveling 1

### Referenties

- OWASP link
```

De Lua-filter voegt automatisch een styled header in met severity-badge, OWASP-categorie en component.

VS Code snippet: `weit-new-finding`

---

### 6. Lokaal bekijken

```bash
docker compose up
```

Open `http://localhost:8000`. Wijzigingen zijn meteen zichtbaar via live reload.

Bij het opstarten (via `scripts/start.sh`):
1. `prerender.py` genereert alle `_generated/` bestanden
2. Quarto start in preview-modus op poort 8000

---

### 7. Exporteren als standalone HTML

**Windows:**
```powershell
.\scripts\export-html.ps1 -Report 2026-KlantNaam
```

**Bash:**
```bash
bash scripts/export-html.sh 2026-KlantNaam
```

Resultaat: `export/2026-KlantNaam-<timestamp>.html` — één zelfstandig bestand met alle assets inline.

---

### 8. Feedback export

De feedback export is een apart zelfstandig HTML-bestand met het task board, inclusief `internal_notes` en invulbare feedback-velden. Bedoeld voor interne review of overdracht naar een collega — **nooit** voor de klant.

**Windows:**
```powershell
.\scripts\export-html.ps1 -Report 2026-KlantNaam -Feedback
```

**Bash:**
```bash
bash scripts/export-html.sh 2026-KlantNaam --feedback
```

Resultaat: `export/2026-KlantNaam-feedback-<timestamp>.html`

De ontvanger opent het bestand in de browser, vult de feedback-velden in (contenteditable) en klikt **💾 Sla feedback op** om een snapshot te downloaden met alle ingevulde content.

> `tasks-feedback.html` is hard uitgesloten van de normale rapportmerge via `EXCLUDE_FROM_MERGE` in `merge_pages_quarto.py`. `internal_notes` kan nooit per ongeluk in een publiek rapport terechtkomen.

---

### 9. Exporteren als PDF

```bash
bash scripts/export-pdf.sh 2026-KlantNaam
```

Resultaat: `export/2026-KlantNaam-<timestamp>.pdf`

---

## Export-pipeline in detail

**Normale export** (4 stappen):

```
[1/4] prerender.py
      Leest findings/*.md, endpoints/*.md, tasks/*.md
      Genereert _generated/ bestanden (zie tabel hieronder)

[2/4] quarto render
      Bouwt de volledige site naar _site/

[3/4] merge_pages_quarto.py
      Voegt alle rapport-pagina's samen (tasks-feedback.html uitgesloten)
      HTML-modus:  SPA met JavaScript-navigatie, sidebar intact
      PDF-modus:   Alle secties gestapeld, navigatie verborgen
      Schrijft naar _site/docs/reports/<rapport>/merged.html

[4/4] monolith (HTML) of WeasyPrint (PDF)
      Start tijdelijk HTTP-server op poort 18765
      Bakt alle CSS/JS/afbeeldingen inline
      Schrijft naar export/<rapport>-<timestamp>.html/.pdf
```

**Feedback export** (stap 3 anders):

```
[1/4] prerender.py --feedback
      Genereert ook task_board_feedback.md (met internal_notes)

[2/4] quarto render

[3/4] — merge overgeslagen —

[4/4] monolith op tasks-feedback.html
      Schrijft naar export/<rapport>-feedback-<timestamp>.html
```

---

## Gegenereerde bestanden (`_generated/`)

`prerender.py` schrijft voor elk rapport naar `_generated/`:

| Bestand | Inhoud | Gebruikt door |
|---------|--------|---------------|
| `executive_summary.md` | `executive-summary.md` met risico-tabel op `<!-- RISK_OVERVIEW -->` | `index.qmd` |
| `findings_table_web.md` | OWASP Web Top 10 (2025) tabel met findings gelinkt | `bevindingen-overzicht.qmd` |
| `findings_table_api.md` | OWASP API Top 10 (2023) tabel | (voor API-rapporten) |
| `findings_by_severity.md` | Compacte lijst per severity | `bevindingen-per-severity.qmd` |
| `findings_overview.md` | Volledige finding-kaarten met markdown body | (beschikbaar voor extra pagina's) |
| `task_board.md` | Tasks gegroepeerd op status, gesorteerd op priority | `tasks.qmd` |
| `endpoint_matrix.md` | Matrix endpoint × task type met status-badges en gaps | `endpoint-matrix.qmd` |
| `owasp_task_matrix.md` | OWASP categorieën met gekoppelde tasks en findings | `owasp-coverage.qmd` |
| `task_board_feedback.md` | Task board + internal_notes + contenteditable feedback divs | `tasks-feedback.qmd` (enkel `--feedback`) |

> `_generated/` staat in `.gitignore` — bestanden worden bij elke build opnieuw aangemaakt.

---

## `_quarto.yml` aanpassen voor een nieuw rapport

Na `new-report.sh` / `new-report.ps1` print het script de volledige YAML die je plakt in `_quarto.yml`:

```yaml
      - section: "2026-KlantNaam"
        contents:
          - text: "Overzicht"
            href: docs/reports/2026-KlantNaam/index.qmd
          - text: "OWASP Top 10"
            href: docs/reports/2026-KlantNaam/bevindingen-overzicht.qmd
          - text: "Severity levels"
            href: docs/reports/2026-KlantNaam/bevindingen-per-severity.qmd
          - text: "Tasks"
            href: docs/reports/2026-KlantNaam/tasks.qmd
          - text: "Endpoint Matrix"
            href: docs/reports/2026-KlantNaam/endpoint-matrix.qmd
          - text: "OWASP Coverage"
            href: docs/reports/2026-KlantNaam/owasp-coverage.qmd
          - section: "Bevindingen"
            contents:
              - section: "Critical"
                contents: []
              - section: "High"
                contents:
                  - docs/reports/2026-KlantNaam/findings/NaamVanFinding.md
              ...
          - section: "Annex"
            contents:
              - section: "Uitgevoerde Exploits"
                contents: []
```

Findings voeg je toe onder de juiste severity-sectie. `tasks-feedback.qmd` staat bewust niet in de nav — Quarto rendert het wel, maar het verschijnt niet in de sidebar.

---

## Exploit-rapporten

Exploit-rapporten in `uitgevoerde-exploits/` gebruiken dezelfde YAML frontmatter als findings, aangevuld met:

```markdown
---
title: "Voorraadmanipulatie via CSRF + XSS"
severity: high
target: "qa.app.voorbeeld.be"
duration: "< 2 seconden"
---
```

VS Code snippet: `weit-new-exploit`

---

## VS Code snippets (`.vscode/pentest.code-snippets`)

Alle snippets starten met `weit-`:

| Prefix | Inhoud |
|--------|--------|
| `weit-new-finding` | YAML frontmatter voor een nieuw finding-bestand |
| `weit-new-exploit` | Frontmatter + structuur voor een exploit-rapport |
| `weit-task` | YAML frontmatter voor een nieuw task-bestand |
| `weit-endpoint` | YAML frontmatter voor een nieuw endpoint-bestand |
| `weit-titelblad` | Cover page HTML-blok |
| `weit-confidentiality` | Vertrouwelijkheidsclausule |
| `weit-scope-disclaimer` | Scope-afbakening disclaimer |
| `weit-methodology-owasp` | OWASP Testing Guide methodologie-alinea |
| `weit-finding-headers` | Kant-en-klare finding: ontbrekende security headers |
| `weit-remediation-patch` | Standaard patch management remediatie |
| `weit-critical/high/medium/low/info` | Severity badge divs voor inline gebruik |

---

## Architectuur — hoe de tool werkt

```
docs/reports/NAAM/
  findings/*.md    ─┐
  endpoints/*.md   ─┤─► prerender.py ──► _generated/*.md
  tasks/*.md       ─┤   (YAML parse,
  engagement.yml   ─┘    table gen,
  executive-                risk inject)
  summary.md      ──►           │
                                ▼
                         quarto render
                         (.qmd/.md → HTML,
                          Lua filter,
                          weit.css)
                                │
                                ▼ _site/docs/reports/NAAM/*.html
                                │
                    ┌───────────┴────────────┐
                    │ normale export         │ feedback export
                    ▼                        ▼
             merge_pages_quarto.py    tasks-feedback.html
             (SPA of PDF layout,      (tasks-feedback.qmd
              tasks-feedback          uitgesloten)
              uitgesloten)
                    │                        │
                    ▼                        ▼
                 monolith               monolith
                    │                        │
                    ▼                        ▼
        export/NAAM-<ts>.html   export/NAAM-feedback-<ts>.html
```

---

## Snippets

Herbruikbare tekstblokken invoegen via Quarto include:

```markdown
{{< include ../../snippets/boilerplate/confidentiality.md >}}
```

Relatief pad vanuit `docs/reports/<naam>/` → `../../snippets/...`

---

## Zonder Docker

Lokaal draaien (vereist Python 3.10+, Quarto en monolith in PATH):

```bash
pip install -r requirements.txt
python3 scripts/prerender.py
quarto preview
```

Export:
```bash
bash scripts/export-html.sh 2026-KlantNaam
bash scripts/export-html.sh 2026-KlantNaam --feedback
.\scripts\export-html.ps1 -Report 2026-KlantNaam -Feedback
```

---

## Versies updaten

Versies zijn gepind in `Dockerfile` als ARG-variabelen:

```dockerfile
ARG QUARTO_VERSION=1.9.37
ARG MONOLITH_VERSION=2.10.1
```

Na aanpassing: `docker compose build`.
