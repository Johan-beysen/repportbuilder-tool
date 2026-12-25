#!/usr/bin/env python3
"""
Genereert de automatische blokken (_generated/*.md) van één rapport.

Wordt opgeroepen door workspace.py op een geïsoleerde kopie van het rapport,
nooit op de bronmap zelf. Foute invoer (kapotte YAML, onbekende severity of
OWASP-code) stopt de build: een bevinding mag nooit stil verkeerd terechtkomen.
"""

import re
from html import escape
from pathlib import Path

import markdown as md_lib
import yaml

# ---------------------------------------------------------------------------
# Findings constants
# ---------------------------------------------------------------------------

SEVERITY_ORDER = ["critical", "high", "medium", "low", "info"]
SEVERITY_RANK  = {s: i for i, s in enumerate(SEVERITY_ORDER)}

OWASP_WEB_CATEGORIES = [
    ("A01", "Broken Access Control",
     "Toegangscontrole zorgt ervoor dat gebruikers niet buiten hun rechten kunnen handelen. "
     "Faalt die controle, dan kunnen gegevens onbevoegd ingezien, gewijzigd of verwijderd worden. "
     "Sinds de editie 2025 valt ook Server-Side Request Forgery (SSRF) hieronder."),
    ("A02", "Security Misconfiguration",
     "Systemen, applicaties of clouddiensten die onveilig zijn ingesteld: standaardinstellingen, "
     "overbodige functies, ontbrekende security headers of foutmeldingen die te veel prijsgeven."),
    ("A03", "Software Supply Chain Failures",
     "Zwakke plekken in de keten waarmee software gebouwd, verspreid en bijgewerkt wordt, zoals "
     "kwetsbare, verouderde of gemanipuleerde bibliotheken en andere componenten van derden."),
    ("A04", "Cryptographic Failures",
     "Ontbrekende, zwakke of verkeerd toegepaste versleuteling, waardoor gevoelige gegevens tijdens "
     "transport of opslag kunnen uitlekken. Ook slecht sleutelbeheer hoort hierbij."),
    ("A05", "Injection",
     "Onbetrouwbare invoer wordt als commando, query of script uitgevoerd. Voorbeelden zijn SQL-, "
     "NoSQL- en OS-command-injectie en cross-site scripting (XSS)."),
    ("A06", "Insecure Design",
     "Fouten in het ontwerp zelf: beveiligingsmaatregelen die ontbreken of niet volstaan. Zulke "
     "fouten los je niet op met een betere implementatie alleen."),
    ("A07", "Authentication Failures",
     "Zwakke plekken in het aanmelden of in het sessiebeheer, waardoor een aanvaller zich als een "
     "andere gebruiker kan voordoen."),
    ("A08", "Software or Data Integrity Failures",
     "Code of gegevens worden vertrouwd zonder dat hun integriteit gecontroleerd is, bijvoorbeeld "
     "bij onveilige deserialisatie of updates zonder handtekening."),
    ("A09", "Security Logging and Alerting Failures",
     "Onvoldoende logging, opvolging en alarmering, waardoor aanvallen niet of te laat worden "
     "opgemerkt en er niet tijdig gereageerd wordt."),
    ("A10", "Mishandling of Exceptional Conditions",
     "Fouten en uitzonderlijke situaties worden niet correct afgehandeld. Dat kan leiden tot "
     "onvoorspelbaar gedrag, datalekken of controles die bij een fout toch toegang geven."),
]

OWASP_API_CATEGORIES = [
    ("API1", "Broken Object Level Authorization",
     "De API controleert niet of de gebruiker recht heeft op het opgevraagde object. Door een ID "
     "aan te passen kan een aanvaller gegevens van anderen bereiken."),
    ("API2", "Broken Authentication",
     "Fouten in de authenticatie, waardoor een aanvaller tokens kan misbruiken of zich als een "
     "andere gebruiker kan voordoen."),
    ("API3", "Broken Object Property Level Authorization",
     "De toegang tot afzonderlijke velden van een object wordt niet goed gecontroleerd. Daardoor "
     "worden te veel gegevens getoond of kunnen beschermde velden aangepast worden."),
    ("API4", "Unrestricted Resource Consumption",
     "Er zijn geen limieten op het gebruik van bandbreedte, rekenkracht, geheugen of betalende "
     "diensten, met uitval of hoge kosten als mogelijk gevolg."),
    ("API5", "Broken Function Level Authorization",
     "Gewone gebruikers kunnen functies oproepen die voor beheerders of andere rollen bedoeld zijn."),
    ("API6", "Unrestricted Access to Sensitive Business Flows",
     "Een gevoelig bedrijfsproces, zoals bestellen of reserveren, kan geautomatiseerd en op grote "
     "schaal misbruikt worden."),
    ("API7", "Server Side Request Forgery",
     "De API haalt een externe bron op zonder de opgegeven URL te controleren. Een aanvaller kan de "
     "server zo verzoeken laten sturen naar interne of andere onbedoelde systemen."),
    ("API8", "Security Misconfiguration",
     "De API of de onderliggende systemen zijn onveilig ingesteld, bijvoorbeeld door "
     "standaardinstellingen, te ruime CORS-regels of ontbrekende updates."),
    ("API9", "Improper Inventory Management",
     "Er is geen volledig zicht op API-versies en endpoints, waardoor oude versies of "
     "debug-endpoints ongemerkt bereikbaar blijven."),
    ("API10", "Unsafe Consumption of APIs",
     "Gegevens van externe API's worden te snel vertrouwd. Een aanvaller kan de toepassing dan via "
     "een gekoppelde dienst aanvallen."),
]

TABLE_REGISTRY = {
    "API": (OWASP_API_CATEGORIES, "OWASP API Security Top 10 (2023)", "2023"),
    "WEB": (OWASP_WEB_CATEGORIES, "OWASP Web Application Top 10 (2025)", "2025"),
}

# ---------------------------------------------------------------------------
# Task & Endpoint constants
# ---------------------------------------------------------------------------

STATUS_ORDER   = ["in-progress", "feedback-needed", "todo", "done", "skipped"]
STATUS_RANK    = {s: i for i, s in enumerate(STATUS_ORDER)}
PRIORITY_ORDER = ["critical", "high", "medium", "low"]
PRIORITY_RANK  = {p: i for i, p in enumerate(PRIORITY_ORDER)}

DEFAULT_TASK_TYPES = [
    "xss", "sqli", "bac", "idor", "csrf", "method-enforcement",
    "auth-bypass", "ssrf", "info-disclosure", "tls-config",
    "header-check", "business-logic",
]

_OWASP_CAT_NAMES = {c[0]: c[1] for c in OWASP_WEB_CATEGORIES + OWASP_API_CATEGORIES}
_OWASP_CANONICAL_ORDER = [c[0] for c in OWASP_WEB_CATEGORIES + OWASP_API_CATEGORIES]

# ---------------------------------------------------------------------------
# Findings — parsing
# ---------------------------------------------------------------------------

class RapportFout(Exception):
    """Fout in de rapportbron die de gebruiker zelf moet rechtzetten."""


def _lees_yaml(tekst: str, bron: Path) -> dict:
    try:
        data = yaml.safe_load(tekst) or {}
    except yaml.YAMLError as fout:
        raise RapportFout(f"{bron.name}: ongeldige YAML\n{fout}") from fout
    if not isinstance(data, dict):
        raise RapportFout(f"{bron.name}: YAML moet uit 'veld: waarde' bestaan")
    return data


def controleer_finding(meta: dict, bron: Path):
    sev = str(meta["severity"]).strip().lower()
    if sev not in SEVERITY_ORDER:
        raise RapportFout(
            f"{bron.name}: onbekende severity '{sev}' (kies uit {', '.join(SEVERITY_ORDER)})")
    meta["severity"] = sev
    codes = meta["owasp"] if isinstance(meta["owasp"], list) else str(meta["owasp"]).split(",")
    for code in codes:
        cat = _normalize_owasp(code)
        if cat and cat not in _OWASP_CAT_NAMES:
            raise RapportFout(f"{bron.name}: onbekende OWASP-code '{code}'")


def parse_finding(filepath: Path):
    text = filepath.read_text(encoding="utf-8-sig")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)", text, re.DOTALL)
    if match:
        meta = _lees_yaml(match.group(1), filepath)
        body = match.group(2).strip()
    else:
        raise RapportFout(f"{filepath.name}: YAML-blok bovenaan ontbreekt (tussen --- en ---)")
    meta.setdefault("title", filepath.stem)
    meta.setdefault("severity", "info")
    meta.setdefault("owasp", "")
    meta.setdefault("component", "—")
    meta["_slug"] = filepath.stem
    controleer_finding(meta, filepath)
    return meta, body


def sev_rank(meta):
    return SEVERITY_RANK.get(str(meta.get("severity", "info")).lower(), 99)


def sev_badge(severity):
    s = str(severity).lower()
    return f'<span class="sev-{s}">{s.upper()}</span>'


# ---------------------------------------------------------------------------
# Task & Endpoint — config + parsing
# ---------------------------------------------------------------------------

def load_engagement_config(report_dir: Path) -> dict:
    cfg = report_dir / "engagement.yml"
    if cfg.exists():
        return _lees_yaml(cfg.read_text(encoding="utf-8-sig"), cfg)
    return {}


def get_task_types(config: dict) -> list:
    types = config.get("task_types", DEFAULT_TASK_TYPES)
    if not isinstance(types, list):
        return DEFAULT_TASK_TYPES
    return [str(t).lower() for t in types if t]


def _parse_frontmatter(filepath: Path) -> dict:
    text = filepath.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.DOTALL)
    if match:
        return _lees_yaml(match.group(1), filepath)
    return {}


def parse_endpoint(filepath: Path) -> dict:
    stem = filepath.stem
    id_match = re.match(r"^(ENDP-\d+)", stem, re.IGNORECASE)
    meta = _parse_frontmatter(filepath)
    meta.setdefault("title", stem)
    meta.setdefault("url", "")
    meta.setdefault("methods", [])
    meta.setdefault("auth_required", False)
    meta.setdefault("tech_stack", "")
    meta.setdefault("notes", "")
    meta["_id"]   = id_match.group(1).upper() if id_match else stem.upper()
    meta["_slug"] = stem
    return meta


def parse_task(filepath: Path) -> dict:
    stem = filepath.stem
    id_match = re.match(r"^(TASK-\d+)", stem, re.IGNORECASE)
    meta = _parse_frontmatter(filepath)
    meta.setdefault("title", stem)
    meta.setdefault("type", "")
    meta.setdefault("endpoints", [])
    meta.setdefault("owasp", "")
    meta.setdefault("priority", "low")
    meta.setdefault("status", "todo")
    meta.setdefault("caido_collection", "")
    meta.setdefault("notes", "")
    meta.setdefault("internal_notes", "")
    meta.setdefault("findings", [])
    meta["_id"] = id_match.group(1).upper() if id_match else stem.upper()
    # Normalise list fields
    if not isinstance(meta["endpoints"], list):
        meta["endpoints"] = [meta["endpoints"]] if meta["endpoints"] else []
    if not isinstance(meta["findings"], list):
        meta["findings"] = [meta["findings"]] if meta["findings"] else []
    return meta


# ---------------------------------------------------------------------------
# Badge helpers
# ---------------------------------------------------------------------------

def status_badge(status: str) -> str:
    s = str(status).lower()
    label = s.replace("-", "‑")  # non-breaking hyphen keeps badge on one line
    return f'<span class="task-status-badge status-{s}">{label.upper()}</span>'


def priority_badge(priority: str) -> str:
    p = str(priority).lower()
    return f'<span class="task-priority-badge priority-{p}">{p.upper()}</span>'


def type_badge(type_str: str) -> str:
    t = str(type_str).lower() if type_str else ""
    if not t:
        return ""
    return f'<span class="task-type-badge">{t}</span>'


# ---------------------------------------------------------------------------
# Findings — generators
# ---------------------------------------------------------------------------

def generate_owasp_table(findings, table_type="API"):
    categories, table_heading, year = TABLE_REGISTRY.get(
        table_type.upper(), TABLE_REGISTRY["API"]
    )
    by_cat = {}
    for meta, body in findings:
        owasp_raw = meta.get("owasp", "")
        if isinstance(owasp_raw, list):
            owasp_raw = owasp_raw[0] if owasp_raw else ""
        owasp_raw = str(owasp_raw).split(",")[0]
        cat = re.sub(r":.*$", "", owasp_raw.upper().strip())
        if cat:
            by_cat.setdefault(cat, []).append((meta, body))

    rows = []
    for cat_id, cat_name, cat_desc in categories:
        cat_findings = sorted(by_cat.get(cat_id, []), key=lambda x: sev_rank(x[0]))
        if cat_findings:
            lines = []
            for m, _ in cat_findings:
                title = m.get("title", "—")
                slug  = m.get("_slug", "")
                link  = f'<a href="findings/{slug}.html">{title}</a>' if slug else title
                lines.append(
                    f'      <div class="finding-line">'
                    f'{sev_badge(m.get("severity", "info"))} {link}'
                    f'</div>'
                )
            cell_content = "\n".join(lines)
        else:
            cell_content = "      Geen bevindingen"

        rows.append(
            f"    <tr>\n"
            f"      <td><details><summary><strong>{cat_id}:{year}</strong> — "
            f"{cat_name}</summary>{cat_desc}</details></td>\n"
            f'      <td class="finding-cell">\n{cell_content}\n      </td>\n'
            f"    </tr>"
        )

    return (
        '<table class="owasp-findings-table">\n'
        "  <thead>\n    <tr>\n"
        f"      <th>{table_heading}</th>\n"
        "      <th>Bevindingen</th>\n"
        "    </tr>\n  </thead>\n  <tbody>\n"
        + "\n".join(rows)
        + "\n  </tbody>\n</table>"
    )


def generate_risk_table(findings):
    counts = {sev: 0 for sev in SEVERITY_ORDER}
    for meta, _ in findings:
        sev = str(meta.get("severity", "info")).lower()
        if sev in counts:
            counts[sev] += 1
    rows = "".join(
        f"<tr><td>{sev_badge(sev)}</td><td>{counts[sev]}</td></tr>\n"
        for sev in SEVERITY_ORDER
    )
    return (
        '<table class="risk-overview-table">\n'
        "<thead><tr><th>Severity</th><th>Aantal</th></tr></thead>\n"
        f"<tbody>\n{rows}</tbody>\n</table>"
    )


def generate_findings_by_severity(findings):
    """Compact grouped list per severity — used by bevindingen-per-severity.qmd."""
    by_sev = {sev: [] for sev in SEVERITY_ORDER}
    for meta, body in findings:
        sev = str(meta.get("severity", "info")).lower()
        if sev in by_sev:
            by_sev[sev].append((meta, body))

    parts = []
    for sev in SEVERITY_ORDER:
        items = by_sev[sev]
        parts.append(f'<div class="findings-section-header sev-{sev}">{sev.upper()}</div>')
        if not items:
            parts.append('<p class="no-findings">Geen bevindingen in deze categorie.</p>')
        else:
            lines = []
            for m, _ in items:
                title = m.get("title", "—")
                slug  = m.get("_slug", "")
                link  = f'<a href="findings/{slug}.html">{title}</a>' if slug else title
                lines.append(
                    f'  <div class="finding-line">'
                    f'{sev_badge(m.get("severity", "info"))} {link}'
                    f'</div>'
                )
            parts.append('<div class="finding-cell sev-group">\n' + "\n".join(lines) + "\n</div>")
        parts.append("")
    return "\n".join(parts).rstrip()


def generate_overview(findings):
    """Full finding cards with markdown body — available for extra overview pages."""
    sorted_findings = sorted(findings, key=lambda x: sev_rank(x[0]))
    cards = []
    for meta, body in sorted_findings:
        sev       = str(meta.get("severity", "info")).lower()
        title     = meta.get("title", "—")
        component = meta.get("component", "—")
        owasp     = meta.get("owasp", "—")
        body_html = md_lib.markdown(
            body,
            extensions=["tables", "fenced_code", "attr_list", "admonition"],
        )
        cards.append(
            f'<div class="finding-card">\n'
            f'<div class="finding-card-header">\n{sev_badge(sev)} &mdash; {title}\n</div>\n'
            f'<table class="finding-card-meta">\n'
            f"<tr><td>Severity</td><td>{sev_badge(sev)}</td></tr>\n"
            f"<tr><td>Component</td><td>{component}</td></tr>\n"
            f"<tr><td>OWASP</td><td>{owasp}</td></tr>\n"
            f"</table>\n"
            f'<div class="finding-card-body">\n{body_html}\n</div>\n'
            f"</div>"
        )
    return "\n\n".join(cards)


# ---------------------------------------------------------------------------
# Task & Endpoint — generators
# ---------------------------------------------------------------------------

def _normalize_owasp(raw: str) -> str:
    return re.sub(r":.*$", "", str(raw).strip()).upper()


def _build_task_card(task: dict, findings_by_slug: dict,
                     include_internal_notes: bool, include_feedback: bool) -> str:
    task_id  = task["_id"]
    title    = task.get("title", "—")
    t_type   = str(task.get("type", "")).lower()
    priority = str(task.get("priority", "low")).lower()
    status   = str(task.get("status", "todo")).lower()
    owasp    = task.get("owasp", "")
    caido    = task.get("caido_collection", "")
    notes    = str(task.get("notes", "") or "").strip()
    internal = str(task.get("internal_notes", "") or "").strip()
    linked   = task.get("findings", []) or []
    endpoints = task.get("endpoints", []) or []

    # Endpoint refs
    endp_html = " ".join(
        f'<span class="task-endp-ref">{str(e).upper()}</span>'
        for e in endpoints
    ) if endpoints else ""

    # Linked findings
    findings_html = ""
    if linked:
        items = []
        for slug in linked:
            slug = str(slug)
            if slug in findings_by_slug:
                fm = findings_by_slug[slug]
                items.append(
                    f'<a href="findings/{slug}.html">'
                    f'{sev_badge(fm.get("severity", "info"))} '
                    f'{fm.get("title", slug)}</a>'
                )
            else:
                items.append(f'<span class="task-endp-ref">{slug}</span>')
        findings_html = (
            '<div class="task-card-findings">'
            '<span class="task-meta-label">Findings:</span> '
            + " ".join(items)
            + "</div>"
        )

    # Meta row
    meta_parts = []
    if endp_html:
        meta_parts.append(f'<span class="task-meta-label">Endpoints:</span> {endp_html}')
    if owasp:
        meta_parts.append(f'<span class="task-meta-label">OWASP:</span> {owasp}')
    if caido:
        meta_parts.append(
            f'<span class="task-meta-label">Caido:</span> <code>{caido}</code>'
        )
    meta_html = (
        '<div class="task-card-meta">' + " &nbsp;|&nbsp; ".join(meta_parts) + "</div>"
    ) if meta_parts else ""

    notes_html    = f'<div class="task-notes">{notes}</div>' if notes else ""
    internal_html = ""
    if include_internal_notes and internal:
        internal_html = (
            '<div class="internal-notes-block">'
            '<span class="internal-notes-label">&#128274; Interne nota</span>'
            f'<div class="internal-notes-content">{internal}</div>'
            "</div>"
        )

    feedback_html = ""
    if include_feedback:
        feedback_html = (
            '<div class="feedback-textarea" contenteditable="true" '
            'data-placeholder="Feedback voor de klant..."></div>'
        )

    header = (
        f'<strong class="task-id">{task_id}</strong> '
        f'{type_badge(t_type)} '
        f'{priority_badge(priority)} '
        f'{status_badge(status)} '
        f'<span class="task-title">{title}</span>'
    )

    return (
        f'<div class="task-card" id="task-{task_id}">'
        f'<div class="task-card-header">{header}</div>'
        f"{meta_html}"
        f"{notes_html}"
        f"{findings_html}"
        f"{internal_html}"
        f"{feedback_html}"
        "</div>"
    )


_FEEDBACK_JS = """
<button class="feedback-save-btn" onclick="downloadFeedback()">&#128190; Sla feedback op</button>
<script>
(function(){
  function downloadFeedback(){
    var clone = document.documentElement.cloneNode(true);
    var html = '<!DOCTYPE html>\\n' + clone.outerHTML;
    var blob = new Blob([html], {type: 'text/html; charset=utf-8'});
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'feedback-ingevuld.html';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }
  window.downloadFeedback = downloadFeedback;
  document.querySelectorAll('.feedback-textarea[data-placeholder]').forEach(function(el){
    var ph = el.dataset.placeholder;
    if (!el.textContent.trim()) { el.textContent = ph; el.classList.add('feedback-placeholder'); }
    el.addEventListener('focus', function(){
      if (el.classList.contains('feedback-placeholder')){
        el.textContent = '';
        el.classList.remove('feedback-placeholder');
      }
    });
    el.addEventListener('blur', function(){
      if (!el.textContent.trim()){
        el.textContent = ph;
        el.classList.add('feedback-placeholder');
      }
    });
  });
})();
</script>"""


def _build_task_board(tasks: list, findings_by_slug: dict,
                      include_internal_notes: bool, include_feedback: bool) -> str:
    if not tasks:
        return "<p>Geen tasks beschikbaar.</p>"

    by_status: dict = {s: [] for s in STATUS_ORDER}
    for task in tasks:
        s = str(task.get("status", "todo")).lower()
        bucket = s if s in by_status else "todo"
        by_status[bucket].append(task)

    top_html = ""
    if include_feedback:
        top_html = (
            '<div class="feedback-global">'
            "<h3>Globale feedback</h3>"
            '<div class="feedback-textarea feedback-global-textarea" contenteditable="true" '
            'data-placeholder="Algemene opmerkingen, vragen, aandachtspunten..."></div>'
            "</div>"
        )

    groups = []
    for status in STATUS_ORDER:
        items = sorted(
            by_status.get(status, []),
            key=lambda t: PRIORITY_RANK.get(str(t.get("priority", "low")).lower(), 99),
        )
        if not items:
            continue
        label = status.upper().replace("-", " ")
        css_mod = status.replace("-", "_")
        cards = "".join(
            _build_task_card(t, findings_by_slug, include_internal_notes, include_feedback)
            for t in items
        )
        groups.append(
            f'<div class="task-status-group">'
            f'<div class="task-status-group-header task-status-header-{css_mod}">{label}</div>'
            f"{cards}"
            "</div>"
        )

    footer = _FEEDBACK_JS if include_feedback else ""
    return f'<div class="task-board">{top_html}{"".join(groups)}</div>{footer}'


def generate_task_board(tasks: list, findings_by_slug: dict) -> str:
    return _build_task_board(tasks, findings_by_slug,
                             include_internal_notes=False, include_feedback=False)


def generate_task_board_feedback(tasks: list, findings_by_slug: dict) -> str:
    return _build_task_board(tasks, findings_by_slug,
                             include_internal_notes=True, include_feedback=True)


def generate_endpoint_matrix(endpoints: list, tasks: list, task_types_ordered: list) -> str:
    if not endpoints:
        return "<p>Geen endpoints beschikbaar.</p>"

    # Determine which task types actually appear in tasks, ordered by engagement config
    used_type_set = {str(t.get("type", "")).lower() for t in tasks if t.get("type")}
    used_types = [t for t in task_types_ordered if t in used_type_set]
    # Append any unknown types not in the ordered list
    for t in sorted(used_type_set - set(task_types_ordered)):
        used_types.append(t)

    if not used_types:
        # No tasks yet — show endpoints only
        rows = "".join(
            f'<tr><td class="matrix-endp-label">'
            f'<strong>{e["_id"]}</strong><br>'
            f'<span class="endp-title">{e.get("title", "")}</span><br>'
            f'<code class="endp-url">{e.get("url", "")}</code>'
            f"</td><td><em>Geen tasks</em></td></tr>"
            for e in endpoints
        )
        return (
            '<table class="endpoint-matrix-table">'
            "<thead><tr><th>Endpoint</th><th>Tasks</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>"
        )

    # Build coverage: {endp_id: {type: [task, ...]}}
    coverage: dict = {e["_id"]: {t: [] for t in used_types} for e in endpoints}
    for task in tasks:
        t_type = str(task.get("type", "")).lower()
        if t_type not in used_types:
            continue
        for raw_endp in (task.get("endpoints") or []):
            eid = str(raw_endp).upper()
            if eid in coverage and t_type in coverage[eid]:
                coverage[eid][t_type].append(task)

    # Table header
    type_headers = "".join(
        f'<th class="matrix-type-header">{t}</th>' for t in used_types
    )

    # Table rows
    rows = []
    for endp in endpoints:
        eid = endp["_id"]
        cells = []
        for t in used_types:
            matched = coverage.get(eid, {}).get(t, [])
            if matched:
                badges = "".join(
                    f'<a href="#task-{task["_id"]}">{status_badge(task.get("status", "todo"))}</a>'
                    for task in matched
                )
                cells.append(f'<td class="matrix-cell">{badges}</td>')
            else:
                cells.append('<td class="matrix-cell matrix-cell-empty"></td>')
        label = (
            f'<strong>{eid}</strong><br>'
            f'<span class="endp-title">{endp.get("title", "")}</span><br>'
            f'<code class="endp-url">{endp.get("url", "")}</code>'
        )
        rows.append(
            f'<tr><td class="matrix-endp-label">{label}</td>{"".join(cells)}</tr>'
        )

    # Gaps section — endpoint × type combos with no task
    gaps = []
    for endp in endpoints:
        eid = endp["_id"]
        for t in used_types:
            if not coverage.get(eid, {}).get(t):
                gaps.append(
                    f'<li><strong>{eid}</strong> — {endp.get("title", eid)} '
                    f'&times; {type_badge(t)}: geen task</li>'
                )

    gaps_html = ""
    if gaps:
        gaps_html = (
            '<div class="matrix-gaps">'
            "<h3>Niet geplande combinaties</h3>"
            f'<ul>{"".join(gaps)}</ul>'
            "</div>"
        )

    return (
        '<table class="endpoint-matrix-table">'
        f"<thead><tr><th>Endpoint</th>{type_headers}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        f"</table>{gaps_html}"
    )


def generate_owasp_task_matrix(tasks: list, findings: list) -> str:
    # Collect all OWASP categories from tasks and findings
    task_cats    = {_normalize_owasp(t.get("owasp", "")) for t in tasks if t.get("owasp")}
    finding_cats = {_normalize_owasp(m.get("owasp", "")) for m, _ in findings if m.get("owasp")}
    combined     = (task_cats | finding_cats) - {""}

    if not combined:
        return "<p>Geen OWASP-categorieën gevonden in tasks of findings.</p>"

    # Order: canonical first, then any extras alphabetically
    ordered = [c for c in _OWASP_CANONICAL_ORDER if c in combined]
    ordered += sorted(combined - set(_OWASP_CANONICAL_ORDER))

    # Lookups
    tasks_by_cat: dict = {}
    for task in tasks:
        cat = _normalize_owasp(task.get("owasp", ""))
        if cat:
            tasks_by_cat.setdefault(cat, []).append(task)

    findings_by_cat: dict = {}
    for meta, _ in findings:
        cat = _normalize_owasp(meta.get("owasp", ""))
        if cat:
            findings_by_cat.setdefault(cat, []).append(meta)

    rows = []
    for cat in ordered:
        cat_name = _OWASP_CAT_NAMES.get(cat, cat)

        t_items = tasks_by_cat.get(cat, [])
        t_html  = " ".join(
            f'<a href="#task-{t["_id"]}">'
            f'<strong>{t["_id"]}</strong> {status_badge(t.get("status", "todo"))}'
            f"</a>"
            for t in t_items
        ) if t_items else '<span class="no-data">—</span>'

        f_items = findings_by_cat.get(cat, [])
        f_html  = " ".join(
            f'<a href="findings/{m["_slug"]}.html">'
            f'{sev_badge(m.get("severity", "info"))} {m.get("title", m["_slug"])}'
            f"</a>"
            for m in f_items
        ) if f_items else '<span class="no-data">—</span>'

        rows.append(
            "<tr>"
            f"<td><strong>{cat}</strong><br>"
            f'<span class="owasp-cat-name">{cat_name}</span></td>'
            f'<td class="owasp-tasks-cell">{t_html}</td>'
            f'<td class="owasp-findings-cell">{f_html}</td>'
            "</tr>"
        )

    return (
        '<table class="owasp-task-matrix-table">'
        "<thead><tr>"
        "<th>OWASP Categorie</th><th>Tasks</th><th>Findings</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
    )


# ---------------------------------------------------------------------------
# Orchestratie
# ---------------------------------------------------------------------------

VOORBLAD_VELDEN = [("datum", "Datum"), ("uitvoerder", "Uitgevoerd door"),
                   ("referentie", "Referentie"), ("versie", "Versie")]


def generate_voorblad(rapport: dict) -> str:
    """WeIT-voorblad, zelfde ontwerp als het cyberveiligheidsplan en de offertes."""
    meta = "".join(
        f'<div><div class="lbl">{label}</div><div class="val">{escape(str(rapport[veld]))}</div></div>'
        for veld, label in VOORBLAD_VELDEN if rapport.get(veld)
    )
    return f"""<style>#title-block-header {{ display: none; }}</style>
<section class="voorblad">
<div class="glow"></div>
<div class="kop">
<div class="brand">
<div class="logo">WeIT<span class="dot">.</span>be</div>
<div class="tag">// cybersecurity · infrastructuur · maatwerk · automatisering</div>
</div>
<div class="code"><span class="k">const</span> <span class="v">WeIT</span> = {{<br>&nbsp;&nbsp;<span class="p">focus</span>: <span class="s">"resultaat"</span>,<br>&nbsp;&nbsp;<span class="p">aanpak</span>: <span class="s">"pragmatisch"</span>,<br>&nbsp;&nbsp;<span class="p">transparantie</span>: <span class="b">true</span>}}</div>
</div>
<div class="onder">
<div class="kicker">{escape(str(rapport.get("type", "Pentestrapport")))}</div>
<div class="bar"></div>
<div class="client">{escape(str(rapport.get("klant", "")))}</div>
<div class="rule"></div>
<div class="meta">{meta}</div>
</div>
</section>"""


def _schrijf(pad: Path, inhoud: str):
    """Schrijf enkel bij een echte wijziging, zodat live reload niet blijft herladen."""
    if not pad.exists() or pad.read_text(encoding="utf-8") != inhoud:
        pad.write_text(inhoud, encoding="utf-8")


def _raw_html(inhoud: str) -> str:
    return f"```{{=html}}\n{inhoud}\n```\n"


def process_report(report_dir: Path, feedback_mode: bool = False) -> dict:
    """Genereer alle blokken en geef de ingelezen gegevens terug voor de navigatie."""
    generated = report_dir / "_generated"
    generated.mkdir(exist_ok=True)

    config    = load_engagement_config(report_dir)
    findings  = [parse_finding(f) for f in sorted((report_dir / "findings").glob("*.md"))]
    findings.sort(key=lambda f: sev_rank(f[0]))
    endpoints = [parse_endpoint(f) for f in sorted((report_dir / "endpoints").glob("*.md"))]
    tasks     = [parse_task(f) for f in sorted((report_dir / "tasks").glob("*.md"))]
    by_slug   = {meta["_slug"]: meta for meta, _ in findings}

    blokken = {
        "titelblad":            generate_voorblad(config.get("rapport") or {}),
        "findings_table_web":   generate_owasp_table(findings, "WEB"),
        "findings_table_api":   generate_owasp_table(findings, "API"),
        "findings_by_severity": generate_findings_by_severity(findings),
        "findings_overview":    generate_overview(findings),
        "task_board":           generate_task_board(tasks, by_slug),
        "endpoint_matrix":      generate_endpoint_matrix(endpoints, tasks, get_task_types(config)),
        "owasp_task_matrix":    generate_owasp_task_matrix(tasks, findings),
    }
    if feedback_mode:
        blokken["task_board_feedback"] = generate_task_board_feedback(tasks, by_slug)
    for naam, inhoud in blokken.items():
        _schrijf(generated / f"{naam}.md", _raw_html(inhoud))

    samenvatting = report_dir / "executive-summary.md"
    if samenvatting.exists():
        tekst = samenvatting.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        _schrijf(generated / "executive_summary.md",
                 tekst.replace("<!-- RISK_OVERVIEW -->", _raw_html(generate_risk_table(findings))))

    print(f"[prerender] {report_dir.name}: {len(findings)} findings, "
          f"{len(endpoints)} endpoints, {len(tasks)} tasks")
    return {"config": config, "findings": [m for m, _ in findings],
            "endpoints": endpoints, "tasks": tasks}
