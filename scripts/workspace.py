#!/usr/bin/env python3
"""
Bouwt een geïsoleerde werkmap voor precies één rapport.

De werkmap bevat enkel dat rapport plus de gedeelde huisstijl. Andere rapporten
worden er nooit naartoe gekopieerd en kunnen dus ook niet in een export, zijbalk
of zoekindex terechtkomen.

  python3 scripts/workspace.py <rapport> <werkmap> [--watch]
"""
import argparse
import re
import shutil
import sys
import time
from pathlib import Path

import yaml

import prerender
from prerender import RapportFout

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "docs" / "reports"
GEDEELD = ["docs/assets", "docs/snippets", "filters"]
NAAM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

VASTE_PAGINAS = [
    ("index", "Overzicht"), ("scope", "Scope"), ("kmo-portefeuille", "KMO Portefeuille"),
    ("bevindingen-overzicht", "OWASP Top 10"), ("bevindingen-per-severity", "Severity levels"),
    ("implementatieplan", "Implementatieplan"), ("tasks", "Tasks"),
    ("endpoint-matrix", "Endpoint Matrix"), ("owasp-coverage", "OWASP Coverage"),
]
# Deze pagina's zijn leeg zolang er geen tasks of endpoints zijn
VEREIST = {"tasks": "tasks", "endpoint-matrix": "endpoints", "owasp-coverage": "tasks"}
# executive-summary zit al in index; tasks-feedback bevat interne notities
NOOIT_ALS_PAGINA = {"executive-summary", "tasks-feedback"}


def rapport_map(naam: str) -> Path:
    if not NAAM_RE.fullmatch(naam):
        raise RapportFout(f"Ongeldige rapportnaam '{naam}': gebruik letters, cijfers, - en _")
    pad = REPORTS / naam
    if not pad.is_dir():
        beschikbaar = ", ".join(sorted(p.name for p in REPORTS.iterdir() if p.is_dir()))
        raise RapportFout(f"Rapport '{naam}' bestaat niet. Beschikbaar: {beschikbaar}")
    return pad


def _sync(bron: Path, doel: Path, overslaan=lambda rel: False) -> bool:
    """Maak doel gelijk aan bron; kopieert enkel wat gewijzigd is."""
    gewijzigd, aanwezig = False, set()
    for f in bron.rglob("*"):
        rel = f.relative_to(bron)
        if not f.is_file() or overslaan(rel):
            continue
        if not f.resolve().is_relative_to(bron.resolve()):
            raise RapportFout(f"{rel} is een link naar buiten het rapport; kopieer het bestand zelf")
        aanwezig.add(rel)
        d = doel / rel
        if d.exists() and d.stat().st_mtime_ns == f.stat().st_mtime_ns and d.stat().st_size == f.stat().st_size:
            continue
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, d)
        gewijzigd = True
    for d in list(doel.rglob("*")) if doel.exists() else []:
        rel = d.relative_to(doel)
        if d.is_file() and rel not in aanwezig and rel.parts[0] != "_generated" and d.suffix != ".html":
            d.unlink()
            gewijzigd = True
    return gewijzigd


def controleer_migratie(bron: Path):
    oud = [f.name for f in bron.rglob("*.*md") if "_generated" not in f.parts and re.search(
        r'class="titelblad"|owasp\.org/Top10/A\d\d_2025|A0(?:2:2025 — Crypt|3:2025 — Inj|5:2025 — Sec)',
        f.read_text(encoding="utf-8-sig"))]
    if oud:
        raise RapportFout(
            f"{bron.name} gebruikt nog het oude voorblad of de foute OWASP-nummering ({len(oud)} bestanden).\n"
            f"Zet het eerst om:  python3 scripts/migreer_rapport.py {bron.name}")


def build(naam: str, werkmap: Path, feedback: bool = False, zoeken: bool = False) -> dict:
    """Vul de werkmap en geef {titel, paginas, voettekst} terug."""
    bron = rapport_map(naam)
    controleer_migratie(bron)
    rel = f"docs/reports/{naam}"
    doel = werkmap / rel

    for map_ in GEDEELD:
        _sync(ROOT / map_, werkmap / map_)
    bron_gewijzigd = _sync(bron, doel, lambda r: r.parts[0] in ("_generated", ".claude")
                           or (r.stem == "tasks-feedback" and not feedback))
    data = prerender.process_report(doel, feedback_mode=feedback)
    rapport = data["config"].get("rapport") or {}
    klant = str(rapport.get("klant") or naam)

    def bestand(stam):
        return next((f"{rel}/{stam}{ext}" for ext in (".qmd", ".md") if (doel / f"{stam}{ext}").exists()), None)

    if not bestand("index"):
        raise RapportFout(f"{naam}: index.qmd ontbreekt")

    paginas, zijbalk = [], []
    bekend = {stam for stam, _ in VASTE_PAGINAS}
    for stam, tekst in VASTE_PAGINAS:
        pad = bestand(stam)
        if pad and (stam not in VEREIST or data[VEREIST[stam]]):
            paginas.append(pad)
            zijbalk.append({"text": tekst, "href": pad})
    for f in sorted([*doel.glob("*.qmd"), *doel.glob("*.md")]):
        if f.stem not in bekend | NOOIT_ALS_PAGINA:
            paginas.append(f"{rel}/{f.name}")
            zijbalk.append(f"{rel}/{f.name}")

    exploits = [f"{rel}/uitgevoerde-exploits/{f.name}"
                for f in sorted((doel / "uitgevoerde-exploits").glob("*.md"))]
    groepen = []
    for sev in prerender.SEVERITY_ORDER:
        hrefs = [f"{rel}/findings/{m['_slug']}.md" for m in data["findings"] if m["severity"] == sev]
        if hrefs:
            groepen.append({"section": sev.capitalize(), "contents": hrefs})
            paginas += hrefs
    if groepen:
        zijbalk.append({"section": "Bevindingen", "contents": groepen})
    if exploits:
        paginas += exploits
        zijbalk.append({"section": "Uitgevoerde Exploits", "contents": exploits})

    render = ["index.qmd", *paginas]
    if feedback:
        if not bestand("tasks-feedback"):
            raise RapportFout(f"{naam}: tasks-feedback.qmd ontbreekt")
        render.append(bestand("tasks-feedback"))

    config = yaml.safe_load((ROOT / "quarto-base.yml").read_text(encoding="utf-8"))
    config["project"]["render"] = render
    config["website"]["title"] = klant
    config["website"]["sidebar"] = {"style": "docked", "search": zoeken, "contents": zijbalk}
    prerender._schrijf(werkmap / "_quarto.yml", yaml.safe_dump(config, allow_unicode=True, sort_keys=False))
    prerender._schrijf(werkmap / "index.qmd",
                       f'---\ntitle: "Rapport"\n---\n\n```{{=html}}\n'
                       f'<meta http-equiv="refresh" content="0; url={rel}/index.html">\n```\n')

    soort = str(rapport.get("type") or "Pentestrapport")
    return {"titel": f"{soort} – {klant}", "voettekst": f"WeIT · {klant} · vertrouwelijk",
            "paginas": [str(Path(p).with_suffix("")) for p in paginas],
            "gewijzigd": bron_gewijzigd, "rapport": rapport}


def watch(naam: str, werkmap: Path):
    laatste_fout = None
    while True:
        time.sleep(1)
        try:
            if build(naam, werkmap, zoeken=True)["gewijzigd"]:
                # Quarto volgt includes niet altijd: raak de overzichtspagina's aan
                for f in (werkmap / "docs/reports" / naam).glob("*.qmd"):
                    shutil.copystat(REPORTS / naam / f.name, f)
                    f.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
                    shutil.copystat(REPORTS / naam / f.name, f)
            laatste_fout = None
        except (RapportFout, OSError) as fout:
            if str(fout) != laatste_fout:
                print(f"\nFOUT in het rapport: {fout}\n", file=sys.stderr, flush=True)
                laatste_fout = str(fout)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("rapport")
    p.add_argument("werkmap", type=Path)
    p.add_argument("--watch", action="store_true", help="blijf wijzigingen doorvoeren (preview)")
    a = p.parse_args()
    if a.watch:
        watch(a.rapport, a.werkmap)
    build(a.rapport, a.werkmap, zoeken=True)


if __name__ == "__main__":
    try:
        main()
    except RapportFout as fout:
        sys.exit(f"FOUT: {fout}")
