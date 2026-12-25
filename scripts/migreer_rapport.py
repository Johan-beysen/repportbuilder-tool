#!/usr/bin/env python3
"""
Zet een ouder rapport om naar het huidige formaat:

  - OWASP-codes: stonden als 2025 gelabeld maar volgden de lijst van 2021
  - OWASP-links: wezen naar pagina's die niet bestaan
  - voorblad: gegevens verhuizen van index.qmd naar engagement.yml

  python3 scripts/migreer_rapport.py <rapport>

Een kopie van het rapport wordt eerst in _backup/ gezet.
"""
import json
import re
import shutil
import sys
from datetime import datetime
from html import unescape

from prerender import OWASP_WEB_CATEGORIES, RapportFout
from workspace import ROOT, controleer_migratie, rapport_map

# 2021 → 2025 (A10 SSRF is opgegaan in A01)
NIEUW = {"A01": "A01", "A02": "A04", "A03": "A05", "A04": "A06", "A05": "A02",
         "A06": "A03", "A07": "A07", "A08": "A08", "A09": "A09", "A10": "A01"}
NAMEN = {code: naam for code, naam, _ in OWASP_WEB_CATEGORIES}


def migreer(naam: str):
    bron = rapport_map(naam)
    try:
        controleer_migratie(bron)
    except RapportFout:
        pass
    else:
        raise RapportFout(f"{naam} is al omgezet")

    kopie = ROOT / "_backup" / f"{naam}-{datetime.now():%Y%m%d-%H%M%S}"
    shutil.copytree(bron, kopie)
    print(f"Kopie: _backup/{kopie.name}")

    def referentie(m):
        code = NIEUW[m.group(1)]
        slug = NAMEN[code].replace(" ", "_")
        return f"OWASP {code}:2025 — {NAMEN[code]}: https://owasp.org/Top10/2025/{code}_2025-{slug}/"

    aantal = 0
    for map_ in ("findings", "tasks", "uitgevoerde-exploits"):
        for f in sorted((bron / map_).glob("*.md")):
            oud = f.read_text(encoding="utf-8-sig")
            nieuw = re.sub(r"(?m)^(owasp:\s*[\"']?)(A\d\d)(:20\d\d)?",
                           lambda m: f"{m.group(1)}{NIEUW[m.group(2)]}:2025", oud, count=1)
            nieuw = re.sub(r"OWASP (A\d\d):2025 — [^\n]*?: https://owasp\.org/Top10/A\d\d_2025-\S+", referentie, nieuw)
            if nieuw != oud:
                f.write_text(nieuw, encoding="utf-8")
                aantal += 1
    print(f"OWASP aangepast in {aantal} bestanden")

    index = bron / "index.qmd"
    tekst = index.read_text(encoding="utf-8-sig") if index.exists() else ""
    blok = re.search(r"```\{=html\}\s*<div class=\"titelblad\">.*?```\n?", tekst, re.S)
    if blok:
        def veld(patroon):
            m = re.search(patroon, blok.group(0), re.S)
            return unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""

        def meta(label):
            return veld(rf'meta-label">{label}</span>\s*<span class="meta-value">(.*?)</span>')

        rapport = {"klant": veld(r'titelblad-klant">(.*?)</div>'), "type": veld(r'titelblad-type">(.*?)</div>'),
                   "datum": meta("Datum"), "uitvoerder": meta("Uitgevoerd door"), "versie": meta("Versie")}
        yml = "rapport:\n" + "".join(f"  {k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in rapport.items())
        config = bron / "engagement.yml"
        bestaand = config.read_text(encoding="utf-8-sig") if config.exists() else ""
        if not re.search(r"(?m)^rapport:", bestaand):
            config.write_text(yml + ("\n" + bestaand if bestaand else ""), encoding="utf-8")
        index.write_text(tekst.replace(blok.group(0), "{{< include _generated/titelblad.md >}}\n"), encoding="utf-8")
        print("Voorblad verhuisd naar engagement.yml")
    controleer_migratie(bron)
    print("Klaar")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    try:
        migreer(sys.argv[1])
    except RapportFout as fout:
        sys.exit(f"FOUT: {fout}")
