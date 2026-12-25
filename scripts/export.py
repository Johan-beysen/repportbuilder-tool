#!/usr/bin/env python3
"""
Exporteert één rapport vanuit een geïsoleerde werkmap.

  python3 scripts/export.py html|pdf|feedback <rapport>
"""
import argparse
import re
import subprocess
import sys
import tempfile
import threading
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from merge_pages_quarto import merge
from prerender import RapportFout
from workspace import ROOT, build

PLAATSHOUDERS = re.compile(r"KLANT_NAAM|RAPPORT_TYPE|MAAND JAAR|YYYY-MM-DD|IN TE VULLEN")


class StilleServer(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def controleer_isolatie(html: str, naam: str):
    vreemd = set(re.findall(r"docs/reports/([^/\"'\s<>&]+)/", html)) - {naam}
    if vreemd:
        raise RapportFout(f"Export gestopt: verwijzing naar ander rapport gevonden ({', '.join(sorted(vreemd))})")


def exporteer(naam: str, soort: str) -> Path:
    suffix = "-feedback" if soort == "feedback" else ""
    ext = "pdf" if soort == "pdf" else "html"
    uit = ROOT / "export" / f"{naam}{suffix}-{datetime.now():%Y%m%d-%H%M%S}.{ext}"
    uit.parent.mkdir(exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="weit-") as tmp:
        werkmap = Path(tmp)
        print(f"[1/3] Geïsoleerde werkmap voor {naam}...", flush=True)
        info = build(naam, werkmap, feedback=soort == "feedback")

        print("[2/3] Quarto build...", flush=True)
        r = subprocess.run(["quarto", "render", str(werkmap)], capture_output=True, text=True)
        if r.returncode:
            raise RapportFout(f"Quarto build mislukt:\n{(r.stdout + r.stderr)[-3000:]}")

        site = werkmap / "_site"
        map_ = site / "docs" / "reports" / naam
        if soort == "feedback":
            pagina = map_ / "tasks-feedback.html"
            html = pagina.read_text(encoding="utf-8")
        else:
            pagina = map_ / "merged.html"
            html = merge(site, info["paginas"], info["titel"], pdf=soort == "pdf", voettekst=info["voettekst"])
            pagina.write_text(html, encoding="utf-8")
        controleer_isolatie(html, naam)

        print(f"[3/3] {ext.upper()} maken...", flush=True)
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(StilleServer, directory=str(site)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/{pagina.relative_to(site)}"
        try:
            if soort == "pdf":
                from weasyprint import HTML
                HTML(url=url).write_pdf(uit)
            else:
                subprocess.run(["monolith", url, "--no-audio", "--no-video", "--quiet", "-o", str(uit)], check=True)
        finally:
            server.shutdown()

    open_velden = sorted(set(PLAATSHOUDERS.findall(html)))
    if open_velden:
        print(f"\nLET OP, nog in te vullen: {', '.join(open_velden)}")
    print(f"\nKlaar: export/{uit.name}")
    return uit


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("soort", choices=["html", "pdf", "feedback"])
    p.add_argument("rapport")
    a = p.parse_args()
    try:
        exporteer(a.rapport, a.soort)
    except RapportFout as fout:
        sys.exit(f"FOUT: {fout}")
