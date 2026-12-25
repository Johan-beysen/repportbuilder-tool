// Custom JS — OWASP findings table auto-coloring + future features

document.addEventListener("DOMContentLoaded", function () {
  sortFindingCells();
  colorOwaspFindingCells();
  colorFindingsSummary();
});

const SEVERITY_RANK = { critical: 0, high: 1, medium: 2, low: 3, info: 4 };

/**
 * Sorts findings within each .finding-cell by severity (critical first).
 * Findings are separated by <br> tags. Lines without a sev-* badge sort last.
 */
function sortFindingCells() {
  document.querySelectorAll(".finding-cell").forEach(function (cell) {
    const lines = cell.querySelectorAll(".finding-line");

    if (lines.length >= 2) {
      // Modern format: sort .finding-line divs
      const sorted = Array.from(lines).sort(function (a, b) {
        return severityRankOf(a.innerHTML) - severityRankOf(b.innerHTML);
      });
      sorted.forEach(function (el) { cell.appendChild(el); });
    } else {
      // Legacy <br> format
      const fragments = cell.innerHTML
        .split(/<br\s*\/?>/i)
        .map(function (f) { return f.trim(); })
        .filter(function (f) { return f !== ""; });

      if (fragments.length < 2) return;

      fragments.sort(function (a, b) {
        return severityRankOf(a) - severityRankOf(b);
      });

      cell.innerHTML = fragments.join("<br>");
    }
  });
}

function severityRankOf(html) {
  for (const sev of Object.keys(SEVERITY_RANK)) {
    if (html.toLowerCase().includes('class="sev-' + sev + '"')) {
      return SEVERITY_RANK[sev];
    }
  }
  return 99; // no badge → last
}

const EMPTY_TEXTS = [
  "geen bevindingen",
  "er werden geen problemen vastgesteld binnen deze categorie."
];

/**
 * Scans all .finding-cell elements and applies a severity class based on content.
 *
 * Rules (highest severity in cell wins):
 *   - Text is "Geen bevindingen" (case-insensitive) → finding-none  (green)
 *   - Contains <span class="sev-critical">            → finding-critical
 *   - Contains <span class="sev-high">                → finding-high
 *   - Contains <span class="sev-medium">              → finding-medium
 *   - Contains <span class="sev-low">                 → finding-low
 *   - Contains <span class="sev-info">                → finding-info
 *   - Any other non-empty text                        → finding-present (amber)
 */
function colorOwaspFindingCells() {
  document.querySelectorAll(".finding-cell").forEach(function (cell) {
    cell.classList.remove("finding-none", "finding-present");

    const text = cell.textContent.trim().toLowerCase();
    const isEmpty = EMPTY_TEXTS.includes(text) || text === "";

    cell.classList.add(isEmpty ? "finding-none" : "finding-present");
  });
}

/**
 * Findings summary table: marks .fsev-content cells as empty when they contain
 * the default placeholder text, otherwise applies severity coloring via
 * the shared .finding-cell logic.
 */
function colorFindingsSummary() {
  document.querySelectorAll(".fsev-content").forEach(function (cell) {
    const text = cell.textContent.trim().toLowerCase();
    if (EMPTY_TEXTS.includes(text) || text === "") {
      cell.classList.add("fsev-empty");
      cell.classList.remove("finding-cell");
    } else {
      cell.classList.remove("fsev-empty");
      cell.classList.add("finding-cell");
    }
  });
  // Re-run OWASP coloring so newly added .finding-cell elements get colored
  colorOwaspFindingCells();
}
