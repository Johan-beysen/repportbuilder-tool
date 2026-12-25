# WeIT Security Report Builder

Quarto-gebaseerde rapporttool voor WeIT-securityonderzoeken. Findings, endpoints en tasks schrijf je als losse Markdown-bestanden; tabellen, overzichten, navigatie en voorblad worden automatisch gemaakt. Het resultaat is één zelfstandig HTML- of PDF-bestand.

## Snel starten

Enige vereiste: Docker (en Python 3 voor `new-report.sh`).

```bash
docker compose build                                        # eenmalig, en na een update
bash scripts/new-report.sh 2026-KlantNaam --klant "Klant NV" --type "Pentestrapport — Webapplicatie"
bash scripts/preview.sh 2026-KlantNaam                      # http://localhost:8000, live reload
bash scripts/export-pdf.sh 2026-KlantNaam
bash scripts/export-html.sh 2026-KlantNaam
bash scripts/export-html.sh 2026-KlantNaam --feedback       # intern, met internal_notes
```

Exports komen in `export/`. Windows: `scripts\new-report.ps1` en `scripts\export-html.ps1`.

## Isolatie tussen rapporten

Elke preview en export draait in een tijdelijke werkmap met **alleen dat ene rapport** en de gedeelde huisstijl (`scripts/workspace.py`). Andere rapporten worden er nooit naartoe gekopieerd.

- De zijbalk wordt per rapport opgebouwd; je hoeft geen `_quarto.yml` meer aan te passen.
- Een include of symlink naar een ander rapport laat de export stoppen.
- De export controleert zelf nog eens op verwijzingen naar andere rapporten.
- `tasks-feedback` en `internal_notes` zitten niet in de klantversie.
- De preview is enkel vanaf je eigen toestel bereikbaar.
- Klantrapporten, `export/` en `_backup/` staan in `.gitignore`; de pre-commit hook weigert ze ook. **Ze zitten dus niet in git: maak er zelf een versleutelde back-up van.**

## Voorblad

Het WeIT-voorblad (zelfde als cyberveiligheidsplan en offertes) wordt gevuld vanuit `engagement.yml`:

```yaml
rapport:
  klant: "Klant NV"
  type: "Pentestrapport — Webapplicatie"
  datum: "Januari 2027"
  uitvoerder: "WeIT"
  versie: "1.0"
  referentie: "PT-2027-001"   # optioneel
```

## Ouder rapport omzetten

Rapporten van vóór eind december 2026 gebruikten OWASP-codes van 2021 met het label 2025. De export weigert ze tot je ze omzet; er wordt eerst een kopie in `_backup/` gezet:

```bash
python3 scripts/migreer_rapport.py 2026-KlantNaam           # vereist PyYAML en Markdown, of draai het via:
docker compose run --rm report python3 scripts/migreer_rapport.py 2026-KlantNaam
```

## Structuur

```
quarto-base.yml            Gedeelde Quarto-instellingen (nooit klantgegevens)
docs/assets/               Huisstijl: weit.css (scherm), pdf.css (PDF), lettertypes, logo
docs/templates/            Startbestanden voor een nieuw rapport
docs/snippets/             Herbruikbare tekstblokken
docs/reports/<rapport>/    Eén map per rapport
filters/finding-meta.lua   Kop boven elke finding
scripts/
  workspace.py             Geïsoleerde werkmap + navigatie
  prerender.py             Tabellen, overzichten en voorblad
  export.py                HTML-, PDF- en feedback-export
  merge_pages_quarto.py    Pagina's samenvoegen
  new_report.py            Nieuw rapport
  migreer_rapport.py       Oud rapport omzetten
  generate_sbom.py         SBOM
```

Per rapport: `engagement.yml`, `index.qmd`, `executive-summary.md`, `scope.md`, `findings/`, `endpoints/`, `tasks/`, `uitgevoerde-exploits/`, `assets/screenshots/`. Extra `.md`- of `.qmd`-pagina's in de rapportmap komen vanzelf mee. Lege tasks- en endpointpagina's worden weggelaten.

---

## Endpoints registreren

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

## Tasks bijhouden

Maak één `.md`-bestand per taak in `tasks/`. Het prefix van de bestandsnaam is het ID.

**Bestandsnaam:** `TASK-001-xss-login-api.md`

```markdown
---
title: "XSS testing op login endpoint"
type: xss
endpoints:
  - ENDP-001
owasp: A05:2025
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

## Engagement types configureren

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

## Findings schrijven

Maak één `.md`-bestand per finding in `findings/`:

```markdown
---
title: "Reflected XSS op zoekpagina"
severity: high          # critical | high | medium | low | info
owasp: A05:2025         # of API1, API2, … voor API-rapporten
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

Een onbekende severity, onbekende OWASP-code of kapotte YAML stopt de export met een duidelijke melding.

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
| `weit-confidentiality` | Vertrouwelijkheidsclausule |
| `weit-scope-disclaimer` | Scope-afbakening disclaimer |
| `weit-methodology-owasp` | OWASP Testing Guide methodologie-alinea |
| `weit-finding-headers` | Kant-en-klare finding: ontbrekende security headers |
| `weit-remediation-patch` | Standaard patch management remediatie |
| `weit-critical/high/medium/low/info` | Severity badge divs voor inline gebruik |

---

## Snippets

Herbruikbare tekstblokken invoegen via Quarto include:

```markdown
{{< include ../../snippets/boilerplate/confidentiality.md >}}
```

Relatief pad vanuit `docs/reports/<naam>/` → `../../snippets/...`

---

## Versies en SBOM

Quarto en monolith staan gepind in de `Dockerfile`, Python-pakketten in `requirements.lock`. Python-pakketten bijwerken:

```bash
docker run --rm -v "$PWD":/w python:3.12-slim sh -c "pip install -q -r /w/requirements.txt && pip freeze" > requirements.lock
docker compose build
```

`sbom.cdx.json` (CycloneDX) wordt door de pre-commit hook bijgewerkt en in CI gecontroleerd. Na een nieuwe clone eenmalig: `git config core.hooksPath .githooks`.
