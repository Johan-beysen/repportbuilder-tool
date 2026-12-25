#!/usr/bin/env python3
"""
Schrijft sbom.cdx.json (CycloneDX 1.5) op basis van requirements.lock en Dockerfile.

Deterministisch: geen timestamp, serienummer afgeleid van de inhoud.
  python3 scripts/generate_sbom.py [--check]
"""
import json
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SBOM = ROOT / "sbom.cdx.json"


def component(soort, naam, versie, purl):
    return {"type": soort, "bom-ref": purl, "name": naam, "version": versie, "purl": purl}


def genereer() -> str:
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    beeld, tag = re.search(r"^FROM (\S+?):(\S+)", docker, re.M).groups()
    quarto = re.search(r"ARG QUARTO_VERSION=(\S+)", docker).group(1)
    monolith = re.search(r"ARG MONOLITH_VERSION=(\S+)", docker).group(1)
    onderdelen = [
        component("container", beeld, tag, f"pkg:docker/{beeld}@{tag}"),
        component("application", "quarto", quarto, f"pkg:github/quarto-dev/quarto-cli@v{quarto}"),
        component("application", "monolith", monolith, f"pkg:github/Y2Z/monolith@v{monolith}"),
    ]
    for regel in (ROOT / "requirements.lock").read_text(encoding="utf-8").splitlines():
        if "==" in regel and not regel.startswith("#"):
            naam, versie = regel.strip().split("==")
            norm = re.sub(r"[-_.]+", "-", naam).lower()
            onderdelen.append(component("library", naam, versie, f"pkg:pypi/{norm}@{versie}"))
    onderdelen.sort(key=lambda c: c["purl"])
    serie = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(onderdelen, sort_keys=True))
    return json.dumps({
        "bomFormat": "CycloneDX", "specVersion": "1.5", "serialNumber": f"urn:uuid:{serie}", "version": 1,
        "metadata": {"component": {"type": "application", "bom-ref": "repportbuilder-tool",
                                   "name": "repportbuilder-tool"}},
        "components": onderdelen,
    }, indent=2) + "\n"


if __name__ == "__main__":
    nieuw = genereer()
    if "--check" in sys.argv:
        if not SBOM.exists() or SBOM.read_text(encoding="utf-8") != nieuw:
            sys.exit("SBOM is niet actueel: python3 scripts/generate_sbom.py")
    else:
        SBOM.write_text(nieuw, encoding="utf-8")
