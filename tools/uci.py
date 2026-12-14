"""Reproduire l'agrégat UCI Online Retail avec la bibliothèque standard.

Source : Daqing Chen, UCI Machine Learning Repository, 2015,
https://doi.org/10.24432/C5BW33, CC BY 4.0. Méthode dans docs/web.md.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path
from statistics import mean
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "data/web.csv"
URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
ARCHIVE_HASH = "f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b"
BOOK_HASH = "43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d"
CSV_HASH = "9a37c59a0b18cd3e10c11f31496d557c54aa00c2a24b2d2bd8063e8844abeb6a"
FIRST, LAST = date(2010, 12, 1), date(2011, 11, 30)
EPOCH = date(1899, 12, 30)
HEADERS = ("day", "country", "doc_id", "kind", "amount_pence", "units", "lines")
SELECTED = {
    "A": "InvoiceNo",
    "D": "Quantity",
    "E": "InvoiceDate",
    "F": "UnitPrice",
    "H": "Country",
}
XML = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
SALE = re.compile(r"[0-9]{6}")
CREDIT = re.compile(r"C[0-9]{6}")


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def workbook_rows(payload):
    """Lire le classeur UCI épinglé, en ignorant les identifiants client et les produits."""
    if sha(payload) != ARCHIVE_HASH:
        raise ValueError(
            "Empreinte de l'archive UCI différente de la version de référence"
        )
    with ZipFile(io.BytesIO(payload)) as archive:
        xlsx = archive.read("Online Retail.xlsx")
    if sha(xlsx) != BOOK_HASH:
        raise ValueError("Empreinte du classeur inattendue")
    with ZipFile(io.BytesIO(xlsx)) as book:
        dictionary = ET.fromstring(book.read("xl/sharedStrings.xml"))
        labels = ["".join(node.itertext()) for node in dictionary]
        with book.open("xl/worksheets/sheet1.xml") as source:
            for _, row in ET.iterparse(source, events=("end",)):
                if row.tag != XML + "row":
                    continue
                fields = {}
                for cell in row:
                    col = cell.get("r")[0]
                    if col not in SELECTED:
                        continue
                    value = cell.findtext(XML + "v")
                    if value is None:
                        raise ValueError(f"Champ requis vide en {cell.get('r')}")
                    fields[col] = labels[int(value)] if cell.get("t") == "s" else value
                if row.get("r") == "1":
                    if fields != SELECTED:
                        raise ValueError("Structure du classeur inattendue")
                else:
                    if fields.keys() != SELECTED.keys():
                        raise ValueError(
                            f"Ligne incomplète à la position {row.get('r')}"
                        )
                    # Le XLSX conserve des approximations binaires (ex. 2.5499999999999998).
                    # Reprendre la représentation courte du nombre avant tout calcul monétaire.
                    day = EPOCH + timedelta(days=int(Decimal(fields["E"])))
                    price = Decimal(str(float(fields["F"])))
                    yield fields["A"], int(fields["D"]), day, price, fields["H"]
                row.clear()


def pence(price, quantity):
    return int(
        (price * abs(quantity) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    )


def aggregate(rows):
    stats = Counter()
    groups = defaultdict(Counter)
    seen = defaultdict(set)
    for invoice, qty, day, price, country in rows:
        stats["brutes"] += 1
        if not FIRST <= day <= LAST:
            stats["hors_periode"] += 1
            continue
        if not price.is_finite() or price <= 0:
            stats["prix_non_positif"] += 1
            continue
        if SALE.fullmatch(invoice) and qty > 0:
            kind = "sale"
        elif CREDIT.fullmatch(invoice) and qty < 0:
            kind = "credit"
        else:
            stats["autre_type_ou_signe"] += 1
            continue
        if not country:
            raise ValueError("Libellé de pays absent")
        amount = pence(price, qty)
        stats["retenues"] += 1
        stats["arrondies_a_zero"] += int(amount == 0)
        seen[invoice].add((day, country))
        # Une facture sur deux pays ou jours serait ventilée par jour et pays.
        values = groups[(day, country, invoice, kind)]
        values["amount_pence"] += amount
        values["units"] += abs(qty)
        values["lines"] += 1
    stats["pieces_ventilees"] = sum(len(pairs) > 1 for pairs in seen.values())
    result = []
    for index, ((day, country, _, kind), values) in enumerate(
        sorted(groups.items()), 1
    ):
        result.append(
            {
                "day": day.isoformat(),
                "country": country,
                "doc_id": index,
                "kind": kind,
                **values,
            }
        )
    return result, stats


def serialize(rows):
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=HEADERS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode("utf-8")


def baskets(rows):
    """Panier brut de vente et trois moyennes non pondérées, en pence rationnels."""
    result = {}
    for label, group_key in [
        ("ventes", lambda r: None),
        ("mois", lambda r: r["day"][:7]),
        ("pays", lambda r: r["country"]),
        ("mois_pays", lambda r: (r["day"][:7], r["country"])),
    ]:
        groups = defaultdict(list)
        for row in rows:
            if row["kind"] == "sale":
                groups[group_key(row)].append(int(row["amount_pence"]))
        if groups:
            result[label] = (
                len(groups),
                mean(Fraction(sum(v), len(v)) for v in groups.values()),
            )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--archive", type=Path, help="Archive ZIP officielle conservée localement"
    )
    source.add_argument(
        "--download", action="store_true", help="Lire le ZIP officiel UCI en mémoire"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=TARGET,
        help="Chemin de la copie CSV à produire ou vérifier",
    )
    args = parser.parse_args()
    if args.download:
        with urlopen(URL, timeout=120) as response:
            payload = response.read()
    else:
        payload = args.archive.read_bytes()
    result, stats = aggregate(workbook_rows(payload))
    data = serialize(result)
    if stats["brutes"] != 541909 or sha(data) != CSV_HASH:
        raise ValueError("La reproduction ne correspond pas au millésime documenté")
    if args.output.exists():
        if args.output.read_bytes().replace(b"\r\n", b"\n") != data:
            raise ValueError(
                "Le fichier existant diffère. Indiquer un autre chemin avec --output."
            )
        print("Copie existante vérifiée")
    else:
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_bytes(data)
        print("Copie créée")
    print("SHA-256", sha(data))
    print("Contrôles", dict(stats))
    for kind in ("sale", "credit"):
        items = [r for r in result if r["kind"] == kind]
        print(
            kind, len(items), "pièces,", sum(x["amount_pence"] for x in items), "pence"
        )
    for name, (n, value) in baskets(result).items():
        print(f"{name} ({n} groupes) · {float(value / 100):.6f} GBP")


if __name__ == "__main__":
    main()
