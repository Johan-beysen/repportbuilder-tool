#!/usr/bin/env python3
"""
Merge alle Quarto book-pagina's van een rapport in één HTML-bestand.

Modi:
  html  (standaard) — SPA-navigatie, sidebar intact, één pagina zichtbaar tegelijk
  pdf               — Alle pagina's gestapeld, sidebar/nav verborgen, print-CSS

Gebruik:
  python merge_pages_quarto.py <site_dir> <report> <output_html>
  python merge_pages_quarto.py <site_dir> <report> <output_html> --pdf
"""
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

MAIN_RE = re.compile(
    r'<main\b[^>]*id="quarto-document-content"[^>]*>(.*?)</main>',
    re.DOTALL
)

TOC_NAV_RE = re.compile(
    r'<nav\b[^>]*\bid="TOC"[^>]*>.*?</nav>',
    re.DOTALL
)

# Strips the Quarto title-block-header (frontmatter title rendered outside body)
TITLE_BLOCK_RE = re.compile(
    r'<header\b[^>]*id="title-block-header"[^>]*>.*?</header>',
    re.DOTALL
)

# Extracts the page title from inside the title-block-header
H1_TITLE_RE = re.compile(
    r'<h1\b[^>]*class="[^"]*\btitle\b[^"]*"[^>]*>(.*?)</h1>',
    re.DOTALL
)

SECTION_LABELS = {
    "uitgevoerde-exploits": "Uitgevoerde Exploits",
    "findings":             "Bevindingen",
}

# Pages excluded from the normal report merge (e.g. feedback export — contains internal notes)
EXCLUDE_FROM_MERGE = {"tasks-feedback"}

PRINT_CSS = """<style>
  /* PDF-modus: verberg navigatie-elementen */
  #quarto-sidebar,
  #quarto-sidebar-glass,
  #quarto-margin-sidebar,
  #quarto-header,
  .quarto-secondary-nav,
  .quarto-title-breadcrumbs,
  nav.quarto-page-breadcrumbs,
  .page-navigation,
  .nav-page { display: none !important; }

  /* Hoofdinhoud op volledige breedte */
  #quarto-content { display: block !important; }
  main.content { margin-left: 0 !important; width: 100% !important; max-width: 100% !important; }

  /* Paginabreuk vóór elke sectie (behalve de eerste) */
  .pdf-section + .pdf-section { page-break-before: always; }

  /* Zorg dat finding-cards niet halverwege worden afgebroken */
  .finding-detail-header,
  .finding-card { page-break-inside: avoid; }
</style>"""

# Force all sidebar sections expanded in the merged SPA
SIDEBAR_EXPAND_CSS = """<style>
  .sidebar-item-section > .sidebar-children { display: block !important; }
  .sidebar-item-toggle { display: none !important; }
</style>"""

SPA_JS = r"""<script>
(function(){
  var pages = {};
  var tocs  = {};
  document.querySelectorAll('.spa-section[data-page-id]').forEach(function(el){
    pages[el.dataset.pageId] = el;
  });
  document.querySelectorAll('.spa-toc[data-page-id]').forEach(function(el){
    tocs[el.dataset.pageId] = el.innerHTML;
  });

  function normalize(href){
    href = href.replace(/^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?/, '');
    href = href.replace(/\.html$/, '');
    if (href.startsWith('/')) href = href.slice(1);
    return href;
  }

  function updateToc(key){
    var tocEl = document.querySelector('#quarto-margin-sidebar');
    if (tocEl) tocEl.innerHTML = tocs[key] || '';
  }

  function showPage(href){
    var key = normalize(href);
    var el = pages[key];
    if (!el) return false;
    Object.values(pages).forEach(function(p){ p.style.display = 'none'; });
    el.style.display = '';
    window.scrollTo(0, 0);
    document.querySelectorAll('.sidebar-link').forEach(function(a){
      a.classList.toggle('active', normalize(a.getAttribute('href') || '') === key);
    });
    updateToc(key);
    return true;
  }

  // Initialise TOC for the first (visible) page
  var firstKey = Object.keys(pages)[0];
  if (firstKey) updateToc(firstKey);

  document.addEventListener('click', function(e){
    var a = e.target.closest('a[href]');
    if (!a) return;
    var href = a.getAttribute('href');
    if (!href || /^(#|mailto:|data:|javascript:)/.test(href)) return;
    var isExternal = /^https?:\/\//.test(href) &&
                     !/^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?\//.test(href);
    if (isExternal) return;
    if (showPage(href)){
      e.preventDefault();
      e.stopPropagation();
    }
  }, true);
})();
</script>"""


def extract_main(html):
    m = MAIN_RE.search(html)
    return m.group(1).strip() if m else ""


def extract_toc(html):
    """Return the <nav id="TOC"> HTML from the page, or empty string."""
    m = TOC_NAV_RE.search(html)
    return m.group(0) if m else ""


def extract_page_title(html):
    """Return plain-text title from Quarto's title-block-header, or None."""
    m = H1_TITLE_RE.search(html)
    if m:
        return re.sub(r'<[^>]+>', '', m.group(1)).strip()
    return None


def inject_title_heading(content, title, level=2):
    """Strip the title-block-header and prepend title as h{level} body heading."""
    content = TITLE_BLOCK_RE.sub('', content)
    if title:
        content = f'<h{level} class="page-title">{title}</h{level}>\n' + content.lstrip()
    return content


def fix_relative_urls(html, base_url):
    def resolve(url):
        if not url or url.startswith(("#", "data:", "http", "//", "/")):
            return url
        return urljoin(base_url, url)
    html = re.sub(r'href="([^"]*)"', lambda m: f'href="{resolve(m.group(1))}"', html)
    html = re.sub(r'src="([^"]*)"',  lambda m: f'src="{resolve(m.group(1))}"',  html)
    return html


def collect_pages(site_dir, report):
    report_dir = site_dir / "docs" / "reports" / report
    if not report_dir.exists():
        print(f"Fout: {report_dir} bestaat niet", file=sys.stderr)
        sys.exit(1)

    pages = []

    # Main index page first
    main_path = report_dir / "index.html"
    pages.append((f"docs/reports/{report}/index", main_path,
                   f"/docs/reports/{report}/index.html"))

    # Other root-level pages (sorted alphabetically, excluding index.html and excluded pages)
    for f in sorted(report_dir.glob("*.html")):
        if f.stem == "index":
            continue
        if f.stem in EXCLUDE_FROM_MERGE:
            continue
        rel = f"docs/reports/{report}/{f.stem}"
        pages.append((rel, f, f"/{rel}.html"))

    # Subfolder pages
    for sub in ("uitgevoerde-exploits", "findings"):
        sub_dir = report_dir / sub
        if sub_dir.exists():
            for f in sorted(sub_dir.glob("*.html")):
                rel = f"docs/reports/{report}/{sub}/{f.stem}"
                pages.append((rel, f, f"/{rel}.html"))

    return pages, main_path


def _current_sub(page_id):
    """Return 'uitgevoerde-exploits', 'findings', or None."""
    for sub in SECTION_LABELS:
        if f'/{sub}/' in page_id:
            return sub
    return None


def make_sidebar_filter_css(report):
    """Hide sidebar sections that belong to other reports (uses CSS :has())."""
    return (
        "<style>\n"
        "  #quarto-sidebar li.sidebar-item-section"
        f":has(a.sidebar-link[href*=\"/docs/reports/\"]:not([href*=\"/{report}/\"])) "
        "{ display: none !important; }\n"
        "</style>"
    )


def build_html_mode(pages, base_html, report=""):
    sections = []
    toc_divs = []
    seen_subs = set()

    for i, (page_id, html_path, site_url) in enumerate(pages):
        raw = html_path.read_text(encoding="utf-8")
        title   = extract_page_title(raw)
        content = extract_main(raw)
        toc     = extract_toc(raw)
        content = fix_relative_urls(content, site_url)
        content = inject_title_heading(content, title, level=2)

        # Inject a section-divider heading at the start of each sub-section
        sub = _current_sub(page_id)
        divider = ""
        if sub and sub not in seen_subs:
            seen_subs.add(sub)
            divider = f'<h1 class="section-divider">{SECTION_LABELS[sub]}</h1>\n'

        hidden = ' style="display:none"' if i > 0 else ""
        sections.append(
            f'<section class="spa-section" data-page-id="{page_id}"{hidden}>\n'
            + divider + content + "\n</section>"
        )
        toc_divs.append(
            f'<div class="spa-toc" data-page-id="{page_id}" style="display:none">{toc}</div>'
        )

    spa_content = "\n".join(sections)
    toc_store = (
        '<div id="spa-toc-store" style="display:none">\n'
        + "\n".join(toc_divs)
        + "\n</div>"
    )

    result = MAIN_RE.sub(
        lambda _: f'<main class="content" id="quarto-document-content">\n{spa_content}\n</main>',
        base_html, count=1,
    )
    extra_css = SIDEBAR_EXPAND_CSS
    if report:
        extra_css += "\n" + make_sidebar_filter_css(report)
    result = result.replace("</head>", extra_css + "\n</head>", 1)
    return result.replace("</body>", toc_store + "\n" + SPA_JS + "\n</body>", 1)


def build_pdf_mode(pages, base_html):
    sections = []
    seen_subs = set()

    for page_id, html_path, site_url in pages:
        raw = html_path.read_text(encoding="utf-8")
        title   = extract_page_title(raw)
        content = extract_main(raw)
        content = fix_relative_urls(content, site_url)
        content = inject_title_heading(content, title, level=2)

        sub = _current_sub(page_id)
        divider = ""
        if sub and sub not in seen_subs:
            seen_subs.add(sub)
            divider = f'<h1 class="section-divider">{SECTION_LABELS[sub]}</h1>\n'

        sections.append(
            f'<section class="pdf-section">\n' + divider + content + "\n</section>"
        )

    all_content = "\n".join(sections)
    result = MAIN_RE.sub(
        lambda _: f'<main class="content" id="quarto-document-content">\n{all_content}\n</main>',
        base_html, count=1,
    )
    return result.replace("</head>", PRINT_CSS + "\n</head>", 1)


def main():
    if len(sys.argv) < 4:
        print(f"Gebruik: {sys.argv[0]} <site_dir> <report> <output_html> [--pdf]")
        sys.exit(1)

    site_dir    = Path(sys.argv[1])
    report      = sys.argv[2]
    output_path = Path(sys.argv[3])
    pdf_mode    = "--pdf" in sys.argv

    pages, main_path = collect_pages(site_dir, report)
    print(f"  {len(pages)} pagina's gevonden")

    base_html = main_path.read_text(encoding="utf-8")

    if pdf_mode:
        result = build_pdf_mode(pages, base_html)
    else:
        result = build_html_mode(pages, base_html, report)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(result, encoding="utf-8")
    print(f"  Geschreven naar: {output_path}")


if __name__ == "__main__":
    main()
