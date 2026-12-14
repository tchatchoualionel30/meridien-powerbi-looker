"""Méridien — vérifier ou reproduire les indices mensuels OFS, Suisse, 2021–2025."""

import argparse
import csv
from decimal import Decimal
import hashlib
from io import StringIO
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "data/retail.csv"
API = (
    "https://www.pxweb-admin-a.bfs.admin.ch/api/v1/fr/"
    "px-x-0603020000_101/px-x-0603020000_101.px"
)
SECTORS = {
    "47": "Total du détail",
    "uBekl": "Vêtements et chaussures",
    "Non_Food": "Non-alimentaire",
    "475": "Équipement du foyer",
    "476": "Culture et loisirs",
    "477": "Autres magasins spécialisés",
    "474": "Informatique et télécoms",
}
MONTHS = tuple(f"{y}M{m:02}" for y in range(2021, 2026) for m in range(1, 13))
FILTERS = {
    "Bereinigung": ["brut"],
    "Indizes / Veränderungen": ["ind"],
    "Nominal / Real": ["n"],
    "Branche / Warengruppe": list(SECTORS),
    "Monat": list(MONTHS),
}
CSV_HASH = "b2c43984743f75c8ce4b3eb4e2fe21375a09a71d25b429a79e7951ec185180cc"


def query():
    return {
        "query": [
            {"code": k, "selection": {"filter": "item", "values": v}}
            for k, v in FILTERS.items()
        ],
        "response": {"format": "json"},
    }


def download():
    payload = json.dumps(query(), ensure_ascii=False).encode("utf-8")
    request = Request(API, data=payload, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=60) as response:
        if not response.geturl().startswith("https://"):
            raise ValueError("Redirection hors HTTPS refusée.")
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Réponse OFS inattendue.")
    return raw


def decode(dataset):
    columns = dataset["columns"]
    if [c["code"] for c in columns[:-1]] != list(FILTERS) or columns[-1]["type"] != "c":
        raise ValueError("Dimensions PX-Web inattendues.")
    cells = {}
    for entry in dataset["data"]:
        adjust, indicator, price, sector, month = entry["key"]
        if (adjust, indicator, price) != ("brut", "ind", "n"):
            raise ValueError("Seuls les indices nominaux bruts sont attendus.")
        if sector not in SECTORS or month not in MONTHS or (month, sector) in cells:
            raise ValueError("Clé OFS inconnue ou dupliquée.")
        value, = entry["values"]
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9])?", value):
            raise ValueError(f"Indice absent ou précision inattendue pour {month} / {sector}.")
        amount = int(Decimal(value) * 10)
        if amount <= 0:
            raise ValueError("L’indice doit être strictement positif.")
        cells[month, sector] = amount
    if len(cells) != len(MONTHS) * len(SECTORS):
        raise ValueError("Couverture mensuelle incomplète.")
    # La moyenne 2021 vaut 100, à l'arrondi au dixième près.
    for sector in SECTORS:
        if abs(sum(cells[m, sector] for m in MONTHS[:12]) - 12_000) > 6:
            raise ValueError(f"Base annuelle 2021 incohérente pour {sector}.")
    return cells


def render(cells):
    out = StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(("month", "sector", "index10"))
    for month in MONTHS:
        for code, label in SECTORS.items():
            writer.writerow((month.replace("M", "-") + "-01", label, cells[month, code]))
    return out.getvalue().encode("utf-8")


def verify(data):
    digest = hashlib.sha256(data).hexdigest()
    if digest != CSV_HASH:
        raise ValueError(f"Écart avec l’extrait publié, possible révision OFS. SHA-256 {digest}")
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--download", action="store_true", help="Interroger le tableau public PX-Web")
    source.add_argument("--snapshot", type=Path, help="Relire une réponse JSON PX-Web brute")
    parser.add_argument("--save-json", type=Path, help="Archiver la réponse reçue avec --download")
    parser.add_argument("--output", type=Path, help="Écrire une copie CSV vérifiée")
    args = parser.parse_args()
    if args.save_json and not args.download:
        parser.error("--save-json nécessite --download")
    if args.download or args.snapshot:
        raw = download() if args.download else args.snapshot.read_bytes()
        if args.save_json:
            with args.save_json.open("xb") as file:
                file.write(raw)
        print("SHA-256 de la réponse JSON", hashlib.sha256(raw).hexdigest())
        data = render(decode(json.loads(raw)))
    else:
        data = REFERENCE.read_bytes().replace(b"\r\n", b"\n")
    print("420 indices vérifiés, SHA-256 du CSV", verify(data))
    if args.output:
        with args.output.open("xb") as file:
            file.write(data)
    elif data != REFERENCE.read_bytes().replace(b"\r\n", b"\n"):
        raise ValueError("Le CSV du dépôt diffère de la version vérifiée.")


if __name__ == "__main__":
    main()
