#!/usr/bin/env python3
"""
Pre-render script voor Quarto pentest rapporten.
Schrijft gegenereerde blokken naar docs/reports/<naam>/_generated/
zodat index.qmd ze kan includen via {{< include >}}.

Wordt automatisch uitgevoerd door Quarto vóór het renderen:
  project:
    pre-render: python3 scripts/prerender.py

Flags:
  --feedback   Genereert ook task_board_feedback.md (met internal_notes
               en contenteditable feedback divs).
"""

import re
import sys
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
     "Access control enforces policy such that users cannot act outside of their intended "
     "permissions. Failures typically lead to unauthorized information disclosure, modification, "
     "or destruction of all data or performing a business function outside the user's limits."),
    ("A02", "Cryptographic Failures",
     "Failures related to cryptography (or lack thereof) which often lead to exposure of "
     "sensitive data. This includes data in transit and at rest — weak algorithms, missing "
     "encryption, improper key management, and insecure protocols."),
    ("A03", "Injection",
     "Injection flaws, such as SQL, NoSQL, OS, and LDAP injection, occur when untrusted data "
     "is sent to an interpreter as part of a command or query. An attacker's hostile data can "
     "trick the interpreter into executing unintended commands or accessing data without "
     "proper authorization."),
    ("A04", "Insecure Design",
     "Insecure design is a broad category representing different weaknesses expressed as "
     "'missing or ineffective control design.' It focuses on risks related to design and "
     "architectural flaws, calling for more use of threat modeling, secure design patterns, "
     "and reference architectures."),
    ("A05", "Security Misconfiguration",
     "Security misconfiguration is the most commonly seen issue. This is commonly a result of "
     "insecure default configurations, incomplete or ad hoc configurations, open cloud storage, "
     "misconfigured HTTP headers, and verbose error messages containing sensitive information."),
    ("A06", "Vulnerable and Outdated Components",
     "Components such as libraries, frameworks, and other software modules run with the same "
     "privileges as the application. If a vulnerable component is exploited, such an attack "
     "can facilitate serious data loss or server takeover."),
    ("A07", "Identification and Authentication Failures",
     "Application functions related to authentication and session management are often "
     "implemented incorrectly, allowing attackers to compromise passwords, keys, or session "
     "tokens, or to exploit other implementation flaws to assume other users' identities "
     "temporarily or permanently."),
    ("A08", "Software and Data Integrity Failures",
     "Software and data integrity failures relate to code and infrastructure that does not "
     "protect against integrity violations. This includes insecure deserialization, use of "
     "plugins, libraries, or modules from untrusted sources, and CI/CD pipeline integrity issues."),
    ("A09", "Security Logging and Monitoring Failures",
     "Insufficient logging and monitoring, coupled with missing or ineffective integration "
     "with incident response, allows attackers to further attack systems, maintain persistence, "
     "pivot to more systems, and tamper, extract, or destroy data."),
    ("A10", "Server-Side Request Forgery (SSRF)",
     "SSRF flaws occur whenever a web application is fetching a remote resource without "
     "validating the user-supplied URL. It allows an attacker to coerce the application to "
     "send a crafted request to an unexpected destination, even when protected by a firewall, "
     "VPN, or another type of network ACL."),
]

OWASP_API_CATEGORIES = [
    ("API1", "Broken Object Level Authorization",
     "APIs tend to expose endpoints that handle object identifiers, creating a wide attack "
     "surface of Object Level Access Control issues. Object level authorization checks should "
     "be considered in every function that accesses a data source using an ID from the user."),
    ("API2", "Broken Authentication",
     "Authentication mechanisms are often implemented incorrectly, allowing attackers to "
     "compromise authentication tokens or to exploit implementation flaws to assume other "
     "user's identities temporarily or permanently."),
    ("API3", "Broken Object Property Level Authorization",
     "This category combines API3:2019 Excessive Data Exposure and API6:2019 Mass Assignment, "
     "focusing on the root cause: the lack of or improper authorization validation at the "
     "object property level."),
    ("API4", "Unrestricted Resource Consumption",
     "Satisfying API requests requires resources such as network bandwidth, CPU, memory, and "
     "storage. Successful attacks can lead to Denial of Service or an increase of operational costs."),
    ("API5", "Broken Function Level Authorization",
     "Complex access control policies with different hierarchies, groups, and roles, and an "
     "unclear separation between administrative and regular functions, tend to lead to "
     "authorization flaws."),
    ("API6", "Unrestricted Access to Sensitive Business Flows",
     "APIs vulnerable to this risk expose a business flow without compensating for how the "
     "functionality could harm the business if used excessively in an automated manner."),
    ("API7", "Server Side Request Forgery",
     "SSRF flaws can occur when an API is fetching a remote resource without validating the "
     "user-supplied URI, enabling an attacker to coerce the application to send crafted "
     "requests to unexpected destinations."),
    ("API8", "Security Misconfiguration",
     "APIs and the systems supporting them typically contain complex configurations. Software "
     "and DevOps engineers can miss these configurations, or don't follow security best "
     "practices, opening the door for different types of attacks."),
    ("API9", "Improper Inventory Management",
     "APIs tend to expose more endpoints than traditional web applications, making proper and "
     "updated documentation highly important. A proper inventory of hosts and deployed API "
     "versions is important to mitigate deprecated API versions and exposed debug endpoints."),
    ("API10", "Unsafe Consumption of External APIs",
     "Developers tend to trust data received from third-party APIs more than user input, and "
     "so tend to adopt weaker security standards. Attackers go after integrated third-party "
     "services instead of trying to compromise the target API directly."),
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

def parse_finding(filepath: Path):
    text = filepath.read_text(encoding="utf-8-sig")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)", text, re.DOTALL)
    if match:
        try:
            meta = yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError:
            meta = {}
        body = match.group(2).strip()
    else:
        meta = {}
        body = text.strip()
    meta.setdefault("title", filepath.stem)
    meta.setdefault("severity", "info")
    meta.setdefault("owasp", "")
    meta.setdefault("component", "—")
    meta["_slug"] = filepath.stem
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
        return yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}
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
        try:
            return yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError:
            return {}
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

def process_report(report_dir: Path, feedback_mode: bool = False):
    findings_dir  = report_dir / "findings"
    endpoints_dir = report_dir / "endpoints"
    tasks_dir     = report_dir / "tasks"
    generated_dir = report_dir / "_generated"

    if not findings_dir.exists():
        return

    findings = []
    for fp in sorted(findings_dir.glob("*.md")):
        meta, body = parse_finding(fp)
        findings.append((meta, body))

    generated_dir.mkdir(exist_ok=True)

    def raw_html(content):
        return f"```{{=html}}\n{content}\n```\n"

    # Executive summary with risk table
    exec_path = report_dir / "executive-summary.md"
    if exec_path.exists():
        content  = exec_path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        risk_html = f"```{{=html}}\n{generate_risk_table(findings)}\n```\n"
        content  = content.replace("<!-- RISK_OVERVIEW -->", risk_html)
        (generated_dir / "executive_summary.md").write_text(content, encoding="utf-8")

    (generated_dir / "findings_table_web.md").write_text(
        raw_html(generate_owasp_table(findings, "WEB")), encoding="utf-8"
    )
    (generated_dir / "findings_table_api.md").write_text(
        raw_html(generate_owasp_table(findings, "API")), encoding="utf-8"
    )
    (generated_dir / "findings_by_severity.md").write_text(
        raw_html(generate_findings_by_severity(findings)), encoding="utf-8"
    )
    (generated_dir / "findings_overview.md").write_text(
        raw_html(generate_overview(findings)), encoding="utf-8"
    )

    print(f"[prerender] {report_dir.name}: {len(findings)} findings → {generated_dir}")

    # Task & endpoint generation (only when those dirs exist)
    has_endpoints = endpoints_dir.exists()
    has_tasks     = tasks_dir.exists()
    if not (has_endpoints or has_tasks):
        return

    config     = load_engagement_config(report_dir)
    task_types = get_task_types(config)

    endpoints = []
    if has_endpoints:
        for fp in sorted(endpoints_dir.glob("*.md")):
            endpoints.append(parse_endpoint(fp))

    tasks = []
    if has_tasks:
        for fp in sorted(tasks_dir.glob("*.md")):
            tasks.append(parse_task(fp))

    if not (endpoints or tasks):
        return

    findings_by_slug = {meta["_slug"]: meta for meta, _ in findings}

    (generated_dir / "task_board.md").write_text(
        raw_html(generate_task_board(tasks, findings_by_slug)), encoding="utf-8"
    )
    (generated_dir / "endpoint_matrix.md").write_text(
        raw_html(generate_endpoint_matrix(endpoints, tasks, task_types)), encoding="utf-8"
    )
    (generated_dir / "owasp_task_matrix.md").write_text(
        raw_html(generate_owasp_task_matrix(tasks, findings)), encoding="utf-8"
    )

    if feedback_mode:
        (generated_dir / "task_board_feedback.md").write_text(
            raw_html(generate_task_board_feedback(tasks, findings_by_slug)), encoding="utf-8"
        )
        print(f"[prerender] {report_dir.name}: feedback board gegenereerd")

    print(f"[prerender] {report_dir.name}: {len(endpoints)} endpoints, {len(tasks)} tasks")


def main():
    feedback_mode = "--feedback" in sys.argv
    project_root  = Path(__file__).parent.parent
    reports_dir   = project_root / "docs" / "reports"
    if not reports_dir.exists():
        print("[prerender] docs/reports/ niet gevonden.")
        return
    for report_dir in sorted(reports_dir.iterdir()):
        if report_dir.is_dir() and not report_dir.name.startswith("."):
            process_report(report_dir, feedback_mode=feedback_mode)


if __name__ == "__main__":
    main()
