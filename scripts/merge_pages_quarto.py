#!/usr/bin/env python3
"""
Voegt de pagina's van één rapport samen tot één HTML-document (door export.py).

  html — navigeerbaar bestand met zijbalk, één pagina zichtbaar tegelijk
  pdf  — alle pagina's onder elkaar, zonder navigatie, met pdf.css
"""
import re
from html import escape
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

# Force all sidebar sections expanded in the merged SPA
SIDEBAR_EXPAND_CSS = """<style>
  #quarto-sidebar ul.collapse { display: block !important; }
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
    if (!href || /^(mailto:|data:|javascript:)/.test(href)) return;
    if (href.charAt(0) === '#'){
      // Anker op een andere (verborgen) pagina: toon eerst die pagina
      var doel = href.length > 1 && document.getElementById(decodeURIComponent(href.slice(1)));
      var sectie = doel && doel.closest('.spa-section');
      if (sectie && sectie.style.display === 'none'){
        e.preventDefault();
        e.stopPropagation();
        showPage(sectie.dataset.pageId);
        doel.scrollIntoView();
      }
      return;
    }
    var isExternal = /^https?:\/\//.test(href) &&
                     !/^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?\//.test(href);
    if (isExternal) return;
    // Interne links blijven altijd binnen dit bestand, ook als de pagina niet bestaat
    showPage(href);
    e.preventDefault();
    e.stopPropagation();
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
    if title and 'class="voorblad"' not in content:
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


def collect_pages(site_dir, pagina_ids):
    """Pagina's in de volgorde die workspace.py bepaald heeft."""
    pages = []
    for pagina_id in pagina_ids:
        pad = site_dir / f"{pagina_id}.html"
        if not pad.exists():
            raise FileNotFoundError(f"Quarto heeft {pagina_id}.html niet gemaakt")
        pages.append((pagina_id, pad, f"/{pagina_id}.html"))
    return pages


def set_title(html, titel):
    return re.sub(r"<title>.*?</title>", lambda _: f"<title>{escape(titel)}</title>",
                  html, count=1, flags=re.DOTALL)


def anker(pagina_id):
    return "pagina-" + re.sub(r"[^A-Za-z0-9_-]+", "-", pagina_id)


def _current_sub(page_id):
    """Return 'uitgevoerde-exploits', 'findings', or None."""
    for sub in SECTION_LABELS:
        if f'/{sub}/' in page_id:
            return sub
    return None


def build_html_mode(pages, base_html):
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
    result = result.replace("</head>", SIDEBAR_EXPAND_CSS + "\n</head>", 1)
    return result.replace("</body>", toc_store + "\n" + SPA_JS + "\n</body>", 1)


def build_pdf_mode(pages, base_html, voettekst):
    sections = []
    seen_subs = set()
    ankers = {site_url: anker(pagina_id) for pagina_id, _, site_url in pages}

    def intern(match):
        """Links tussen pagina's worden sprongen binnen de PDF."""
        url = match.group(1)
        if not url.startswith("/"):
            return match.group(0)
        doel = ankers.get(url.split("#")[0])
        return f'href="#{doel}"' if doel else ""

    for pagina_id, html_path, site_url in pages:
        raw = html_path.read_text(encoding="utf-8")
        content = fix_relative_urls(extract_main(raw), site_url)
        content = inject_title_heading(content, extract_page_title(raw), level=2)
        content = re.sub(r'href="([^"]*)"', intern, content)

        sub = _current_sub(pagina_id)
        divider = ""
        if sub and sub not in seen_subs:
            seen_subs.add(sub)
            divider = f'<h1 class="section-divider">{SECTION_LABELS[sub]}</h1>\n'
        sections.append(f'<section class="pdf-section" id="{anker(pagina_id)}">\n'
                        + divider + content + "\n</section>")

    # Alleen de inhoud: zijbalk en navigatie horen niet in een PDF
    kop = re.search(r"<head>.*?</head>", base_html, re.DOTALL).group(0)
    kop = re.sub(r"<script\b.*?</script>", "", kop, flags=re.DOTALL)
    kop = fix_relative_urls(kop, pages[0][2])
    voet = voettekst.replace("\\", "").replace('"', "'").replace("<", "").replace("\n", " ")
    kop = kop.replace("</head>", '<link rel="stylesheet" href="/docs/assets/css/pdf.css">\n'
                      f'<style>@page {{ @bottom-left {{ content: "{voet}"; }} }}\n'
                      '@page voorblad { @bottom-left { content: none; } }</style>\n</head>')
    return ('<!DOCTYPE html>\n<html lang="nl">' + kop
            + '<body><main class="content" id="quarto-document-content">\n'
            + "\n".join(sections) + "\n</main></body></html>")


def merge(site_dir, pagina_ids, titel, pdf=False, voettekst=""):
    pages = collect_pages(Path(site_dir), pagina_ids)
    base = set_title(pages[0][1].read_text(encoding="utf-8"), titel)
    return build_pdf_mode(pages, base, voettekst) if pdf else build_html_mode(pages, base)
