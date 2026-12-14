"""Recette du rapport source et de ses données embarquées. Aucun client BI requis."""
import base64
import csv
from collections import Counter
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
import zlib

from bi_project import POWER, ROOT, build


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def decompress(table):
    lines = table["partitions"][0]["source"]["expression"]
    chunks = re.findall(r'Binary.FromText\("([^"]+)"', "\n".join(lines))
    payload = b"".join(base64.b64decode(c, validate=True) for c in chunks)
    values = json.loads(zlib.decompress(payload, -15).decode("utf-8"))
    labels = [column["name"] for column in table["columns"]][:len(values[0])]
    return [dict(zip(labels, row, strict=True)) for row in values]


def web_totals(rows):
    if not rows:
        return (None,) * 6
    gross = sum(r["amount_pence"] for r in rows if r["kind"] == "sale")
    credits = sum(r["amount_pence"] for r in rows if r["kind"] == "credit")
    orders = sum(r["kind"] == "sale" for r in rows)
    return (gross / 100, credits / 100, (gross - credits) / 100, orders,
            gross / (100 * orders) if orders else None, credits / gross if gross else None)


def retail_totals(rows, sectors, months):
    data = {(r["sector"], r["month"][:7]): r["index10"] for r in rows}
    keys = [(s, m) for s in sectors for m in months if (s, m) in data]
    if len({s for s, _ in keys}) != 1:
        return None, None, None
    average = sum(data[k] for k in keys) / (10 * len(keys))
    previous = [(s, str(int(m[:4]) - 1) + m[4:]) for s, m in keys]
    if any(k not in data for k in previous):
        return average, None, None
    base = sum(data[k] for k in previous) / (10 * len(keys))
    return average, base, (average - base) / base if base else None


class RecettePowerBI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pbip = load(POWER / "Meridien.pbip")
        cls.report = POWER / pbip["artifacts"][0]["report"]["path"]
        model = cls.report / load(cls.report / "definition.pbir")["datasetReference"]["byPath"]["path"]
        cls.model = load(model / "model.bim")["model"]
        cls.tables = {t["name"]: t for t in cls.model["tables"]}
        cls.web = decompress(cls.tables["Web"])
        cls.retail = decompress(cls.tables["Retail"])

    def test_import_sans_chemin_externe(self):
        for name, table in self.tables.items():
            source = table["partitions"][0]
            self.assertEqual(source["mode"], "import")
            self.assertEqual(source["source"]["type"], "m")
            self.assertNotRegex("\n".join(source["source"]["expression"]), r"File\.Contents|Web\.Contents|[A-Za-z]:\\")
            with (ROOT / "data" / f"{name.lower()}.csv").open(encoding="utf-8-sig", newline="") as fp:
                raw = list(csv.DictReader(fp))
            rows = [{key: str(v) for key, v in row.items()} for row in decompress(table)]
            self.assertEqual(rows, raw)

    def test_web_toutes_les_pieces(self):
        self.assertEqual(len(self.web), 22830)
        self.assertEqual(len({r["doc_id"] for r in self.web}), len(self.web))
        self.assertEqual(Counter(r["kind"] for r in self.web), {"sale": 19140, "credit": 3690})
        self.assertEqual(len({r["country"] for r in self.web}), 38)
        self.assertEqual(web_totals(self.web),
                         (10016829.80, 691687.82, 9325141.98, 19140, 1001682980 / 1914000, 69168782 / 1001682980))

    def test_web_absence_et_avoirs_seuls(self):
        self.assertEqual(web_totals([]), (None,) * 6)
        single_credit = [r for r in self.web if r["doc_id"] == 1334]
        self.assertEqual(web_totals(single_credit), (0, 227.44, -227.44, 0, None, None))
        single_sale = [r for r in self.web if r["doc_id"] == 1]
        self.assertEqual(web_totals(single_sale), (358.25, 0, 358.25, 1, 358.25, 0))

    def test_perimetres_observes_dans_desktop(self):
        # Témoins de la vue de requête DAX. Le panier est lu à 10 décimales, le ratio à 12.
        for month, country, expected in [
            ("2010-12", None, (823746.14, 74789.12, 748957.02, 1559, 528.3811032713, 0.090791466410)),
            ("2011-11", "France", (31758.71, 1061.2, 30697.51, 64, 496.2298437500, 0.033414455436)),
        ]:
            with self.subTest(month=month, country=country):
                docs = [r for r in self.web if r["day"].startswith(month)
                        and (country is None or r["country"] == country)]
                data = web_totals(docs)
                self.assertEqual(data[:4], expected[:4])
                self.assertEqual(round(data[4], 10), expected[4])
                self.assertEqual(round(data[5], 12), expected[5])

    def test_indice_branche_unique_sur_douze_mois(self):
        self.assertEqual(len(self.retail), 420)
        self.assertEqual(len({(r["month"], r["sector"]) for r in self.retail}), len(self.retail))
        self.assertEqual(set(Counter(r["sector"] for r in self.retail).values()), {60})
        months = [f"2025-{m:02}" for m in range(1, 13)]
        current, previous, variation = retail_totals(self.retail, ["Vêtements et chaussures"], months)
        self.assertEqual((current, previous), (12166 / 120, 12287 / 120))
        self.assertAlmostEqual(variation, 12166 / 12287 - 1)
        self.assertEqual(retail_totals(self.retail, ["Total du détail", "Non-alimentaire"], months),
                         (None, None, None))

    def test_mois_disjoints_et_comparatif_incomplet(self):
        sectors, months = ["Vêtements et chaussures"], ["2025-01", "2025-11"]
        now, prev, delta = retail_totals(self.retail, sectors, months)
        self.assertEqual((now, prev), (106.1, 106.85))
        self.assertAlmostEqual(delta, 106.1 / 106.85 - 1)
        hole = [r for r in self.retail if r["month"] != "2024-11-01"]
        self.assertEqual(retail_totals(hole, sectors, months), (106.1, None, None))
        self.assertEqual(retail_totals(self.retail, sectors, ["2021-01", "2025-11"]), (93.75, None, None))

    def test_mapping_des_neuf_mesures(self):
        self.assertEqual(self.model["relationships"], [])
        self.assertEqual(set(self.tables), {"Web", "Retail"})
        self.assertEqual([m["name"] for m in self.tables["Web"]["measures"]],
                         ["Brut ventes GBP", "Avoirs GBP", "Net GBP", "Commandes",
                          "Panier moyen brut GBP", "Taux d’avoirs"])
        self.assertEqual([m["name"] for m in self.tables["Retail"]["measures"]],
                         ["Indice moyen", "Indice période N-1", "Variation relative N-1"])
        for table in self.tables.values():
            cols = {c["name"] for c in table["columns"]}
            names = {m["name"] for m in table["measures"]}
            for measure in table["measures"]:
                refs = set(re.findall(r"\[([^\]]+)\]", measure["expression"]))
                self.assertTrue(refs)
                self.assertLessEqual(refs, cols | names)

    def test_pages_visuels_et_tris(self):
        base = self.report / "definition" / "pages"
        pages = load(base / "pages.json")
        self.assertEqual(pages["activePageName"], pages["pageOrder"][0])
        self.assertEqual(len(pages["pageOrder"]), 2)
        for pid in pages["pageOrder"]:
            folder = base / pid
            page = load(folder / "page.json")
            self.assertEqual(page["name"], pid)
            visuals = list(folder.glob("visuals/*/visual.json"))
            self.assertGreaterEqual(len(visuals), 10)
            measures = set()
            boxes = []
            for path in visuals:
                visual = load(path)
                self.assertEqual(path.parent.name, visual["name"])
                pos = visual["position"]
                x, y = pos["x"], pos["y"]
                end_x, end_y = x + pos["width"], y + pos["height"]
                self.assertTrue(0 <= x < end_x <= page["width"])
                self.assertTrue(0 <= y < end_y <= page["height"])
                for x1, y1, x2, y2 in boxes:
                    self.assertTrue(x >= x2 or end_x <= x1 or y >= y2 or end_y <= y1)
                boxes.append((x, y, end_x, end_y))
                query = visual["visual"].get("query", {})
                projected = []
                for role in query.get("queryState", {}).values():
                    for proj in role["projections"]:
                        projected.append(proj["field"])
                        kind, definition = next(iter(proj["field"].items()))
                        entity = definition["Expression"]["SourceRef"]["Entity"]
                        names = {x["name"] for x in self.tables[entity][kind.lower() + "s"]}
                        self.assertIn(definition["Property"], names)
                        self.assertEqual(entity, "Web" if pid == pages["pageOrder"][0] else "Retail")
                        if kind == "Measure":
                            measures.add(definition["Property"])
                for order in query.get("sortDefinition", {}).get("sort", []):
                    self.assertIn(order["field"], projected)

            self.assertEqual(len(measures), 6 if pid == pages["pageOrder"][0] else 3)

    def test_regeneration(self):
        with TemporaryDirectory() as tmp:
            copy = Path(tmp)
            build(path=copy)
            for path in copy.rglob("*"):
                if path.is_file():
                    relative = path.relative_to(copy)
                    self.assertEqual(load(path), load(POWER / relative), str(relative))


if __name__ == "__main__":
    unittest.main()
