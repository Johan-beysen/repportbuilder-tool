#!/usr/bin/env python3
"""
Maakt een nieuw, op zichzelf staand rapport aan.

  python3 scripts/new_report.py 2026-KlantNaam --klant "Klant NV" --type "Pentestrapport — Webapplicatie"
"""
import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAANDEN = ("Januari Februari Maart April Mei Juni Juli Augustus September Oktober November December").split()
PAGINAS = ["index.qmd", "executive-summary.md", "scope.md", "bevindingen-overzicht.qmd",
           "bevindingen-per-severity.qmd", "tasks.qmd", "endpoint-matrix.qmd",
           "owasp-coverage.qmd", "tasks-feedback.qmd"]
FILTER = "filters:\n  - ../../../../filters/finding-meta.lua\n"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("naam", help="mapnaam, bv. 2026-KlantNaam")
    p.add_argument("--klant", default="KLANT_NAAM", help="naam op het voorblad")
    p.add_argument("--type", default="Pentestrapport — Webapplicatie")
    p.add_argument("--uitvoerder", default="WeIT")
    a = p.parse_args()

    if not a.naam or not all(c.isascii() and (c.isalnum() or c in "._-") for c in a.naam) or a.naam[0] in "._-":
        sys.exit("FOUT: gebruik in de mapnaam enkel letters, cijfers, - en _")
    doel = ROOT / "docs" / "reports" / a.naam
    if doel.exists():
        sys.exit(f"FOUT: {doel} bestaat al")

    templates = ROOT / "docs" / "templates"
    for map_ in ("findings", "uitgevoerde-exploits", "assets/screenshots", "endpoints", "tasks"):
        (doel / map_).mkdir(parents=True)
    for pagina in PAGINAS:
        shutil.copyfile(templates / pagina, doel / pagina)
    for map_ in ("findings", "uitgevoerde-exploits"):
        (doel / map_ / "_metadata.yml").write_text(FILTER, encoding="utf-8")

    vandaag = date.today()
    waarden = {"KLANT_NAAM": a.klant, "RAPPORT_TYPE": a.type, "UITVOERDER": a.uitvoerder,
               "MAAND JAAR": f"{MAANDEN[vandaag.month - 1]} {vandaag.year}"}
    config = (templates / "engagement.yml").read_text(encoding="utf-8")
    for sleutel, waarde in waarden.items():
        config = config.replace(f'"{sleutel}"', json.dumps(waarde, ensure_ascii=False))
    (doel / "engagement.yml").write_text(config, encoding="utf-8")

    print(f"Aangemaakt: docs/reports/{a.naam}\n"
          f"Voorblad aanpassen: docs/reports/{a.naam}/engagement.yml\n"
          f"Bekijken: bash scripts/preview.sh {a.naam}")


if __name__ == "__main__":
    main()
