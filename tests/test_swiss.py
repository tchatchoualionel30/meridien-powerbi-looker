"""Contrôles OFS reproductibles localement, sans requête réseau."""
import csv
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location("meridien_swiss", ROOT / "tools/swiss.py")
swiss = module_from_spec(spec)
spec.loader.exec_module(swiss)


class SwissRetail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "data/retail.csv").read_bytes().replace(b"\r\n", b"\n")
        reader = csv.DictReader(StringIO(cls.raw.decode("utf-8")))
        cls.columns = reader.fieldnames
        cls.rows = list(reader)
        cls.values = {(r["month"], r["sector"]): int(r["index10"]) for r in cls.rows}

    def test_empreinte_et_couverture(self):
        self.assertEqual(self.columns, ["month", "sector", "index10"])
        self.assertEqual(len(self.rows), 420)
        self.assertEqual(len(self.values), 420)
        self.assertEqual(len(swiss.SECTORS), 7)
        expected = {(date(year, month, 1).isoformat(), sector)
                    for year in range(2021, 2026) for month in range(1, 13)
                    for sector in swiss.SECTORS.values()}
        self.assertEqual(set(self.values), expected)
        self.assertTrue(all(v > 0 for v in self.values.values()))
        self.assertEqual(swiss.verify(self.raw), swiss.CSV_HASH)
        with self.assertRaises(ValueError):
            swiss.verify(self.raw.replace(b",870\n", b",871\n", 1))

    def test_base_et_points_de_controle(self):
        for sector in swiss.SECTORS.values():
            total = sum(v for (m, s), v in self.values.items() if s == sector and m.startswith("2021"))
            self.assertLessEqual(abs(total - 12_000), 6)
        self.assertEqual(self.values["2021-01-01", "Total du détail"], 870)
        self.assertEqual(self.values["2021-02-01", "Vêtements et chaussures"], 224)
        self.assertEqual(self.values["2025-12-01", "Total du détail"], 1240)
        self.assertEqual(self.values["2024-12-01", "Vêtements et chaussures"], 1316)
        self.assertEqual(self.values["2025-12-01", "Vêtements et chaussures"], 1327)

    def test_parametres_ofs(self):
        q = swiss.query()
        self.assertEqual(q["response"]["format"], "json")
        self.assertTrue(all(f["selection"]["filter"] == "item" for f in q["query"]))
        dims = {f["code"]: f["selection"]["values"] for f in q["query"]}
        self.assertEqual(dims["Bereinigung"], ["brut"])
        self.assertEqual(dims["Indizes / Veränderungen"], ["ind"])
        self.assertEqual(dims["Nominal / Real"], ["n"])
        self.assertEqual(set(dims["Branche / Warengruppe"]),
                         {"47", "uBekl", "Non_Food", "474", "475", "476", "477"})
        self.assertEqual((dims["Monat"][0], dims["Monat"][-1]), ("2021M01", "2025M12"))

    def fixture(self):
        # Reconstruire la forme d’une réponse JSON en ordre inversé depuis le CSV livré.
        codes = {label: code for code, label in swiss.SECTORS.items()}
        return {
            "columns": [{"code": c} for c in swiss.FILTERS] + [{"type": "c"}],
            "data": [
                {"key": ["brut", "ind", "n", codes[s], m[:7].replace("-", "M")],
                 "values": [f"{v // 10}.{v % 10}"]}
                for (m, s), v in reversed(self.values.items())
            ],
        }

    def test_reconstitution_independante_du_tri(self):
        self.assertEqual(swiss.render(swiss.decode(self.fixture())), self.raw)

    def test_refus_cellules_inexploitables_ou_incoherentes(self):
        for value in ("...", "*", "12.34", "0.0", "NaN", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                data = self.fixture()
                data["data"][0]["values"] = [value]
                swiss.decode(data)
        for i, code in enumerate(("sa", "var", "r", "999", "2026M01")):
            with self.subTest(code=code), self.assertRaises(ValueError):
                data = self.fixture()
                data["data"][0]["key"][i] = code
                swiss.decode(data)

    def test_refus_trous_doublons_et_changement_de_base(self):
        data = self.fixture()
        data["data"].pop()
        with self.assertRaises(ValueError):
            swiss.decode(data)
        data["data"].append(data["data"][0])
        with self.assertRaises(ValueError):
            swiss.decode(data)
        data = self.fixture()
        data["data"][-1]["values"] = ["150.0"]
        with self.assertRaises(ValueError):
            swiss.decode(data)


if __name__ == "__main__":
    unittest.main()
