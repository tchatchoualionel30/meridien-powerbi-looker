"""Vérification hors ligne de l'extrait public, avec une somme de contrôle SQL."""

import csv
import io
import sqlite3
import unittest
from collections import Counter
from datetime import date
from decimal import Decimal
from fractions import Fraction

from tools.uci import (
    CSV_HASH,
    FIRST,
    HEADERS,
    LAST,
    TARGET,
    aggregate,
    baskets,
    pence,
    serialize,
    sha,
    workbook_rows,
)


class SourceTests(unittest.TestCase):
    def test_arrondi_par_ligne_et_demi_penny(self):
        self.assertEqual(pence(Decimal("0.005"), 1), 1)
        self.assertEqual(pence(Decimal("0.005"), -3), 2)
        self.assertEqual(pence(Decimal("0.001"), 1), 0)
        line = ("500002", 1, FIRST, Decimal("0.005"), "France")
        data, _ = aggregate([line, line])
        self.assertEqual(data[0]["amount_pence"], 2)
        self.assertEqual(data[0]["lines"], 2)

    def test_bornes_sens_et_ajustement_comptable(self):
        d = Decimal("3.70")
        rows = [
            ("500002", 2, FIRST, d, "France"),
            ("C500007", -1, LAST, d, "France"),
            ("C500007", -1, date(2011, 12, 1), d, "France"),
            ("500001", 1, date(2010, 11, 30), d, "France"),
            ("500008", 1, FIRST, Decimal(0), "France"),
            ("500009", 1, FIRST, -d, "France"),
            ("A500010", 1, FIRST, d, "France"),
            ("500011", -1, FIRST, d, "France"),
            ("C500012", 1, FIRST, d, "France"),
            ("500013", 0, FIRST, d, "France"),
        ]
        data, stats = aggregate(rows)
        self.assertEqual(
            [(r["kind"], r["amount_pence"], r["units"]) for r in data],
            [("sale", 740, 2), ("credit", 370, 1)],
        )
        self.assertEqual(stats["hors_periode"], 2)
        self.assertEqual(stats["prix_non_positif"], 2)
        self.assertEqual(stats["autre_type_ou_signe"], 4)

    def test_ventilation_et_ordre_stable(self):
        rows = [
            ("500001", 1, FIRST, Decimal("1.11"), "EIRE"),
            ("500001", 3, FIRST, Decimal("0.10"), "France"),
            ("500001", 1, LAST, Decimal("2.22"), "France"),
        ]
        data, stats = aggregate(rows)
        self.assertEqual(stats["pieces_ventilees"], 1)
        self.assertEqual(len(data), 3)
        self.assertEqual(sum(r["amount_pence"] for r in data), 363)
        self.assertEqual(serialize(data), serialize(aggregate(reversed(rows))[0]))
        self.assertNotIn(b"500001", serialize(data))

    def test_refus_archive_differente(self):
        with self.assertRaisesRegex(ValueError, "Empreinte"):
            list(workbook_rows(b"fichier de test"))


class ExtraitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = TARGET.read_bytes().replace(b"\r\n", b"\n")
        cls.rows = list(csv.DictReader(io.StringIO(cls.payload.decode("utf-8"))))

    def test_empreinte_et_schema_sans_cle_client(self):
        self.assertEqual(sha(self.payload), CSV_HASH)
        self.assertEqual(tuple(self.rows[0]), HEADERS)
        self.assertEqual(
            HEADERS,
            ("day", "country", "doc_id", "kind", "amount_pence", "units", "lines"),
        )
        self.assertEqual([int(r["doc_id"]) for r in self.rows], list(range(1, 22831)))
        self.assertEqual({r["kind"] for r in self.rows}, {"sale", "credit"})
        for key in ("amount_pence", "units", "lines"):
            self.assertTrue(
                all(r[key].isdigit() and int(r[key]) > 0 for r in self.rows)
            )

    def test_periode_et_libelles(self):
        days = {date.fromisoformat(r["day"]) for r in self.rows}
        self.assertEqual((min(days), max(days)), (FIRST, LAST))
        self.assertEqual(len({(d.year, d.month) for d in days}), 12)
        labels = Counter(r["country"] for r in self.rows if r["kind"] == "sale")
        self.assertEqual(len(labels), 38)
        self.assertEqual(
            (labels["United Kingdom"], labels["EIRE"], labels["Unspecified"]),
            (17272, 278, 13),
        )

    def test_sommes_independantes_en_pence(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute(
            "CREATE TABLE pieces(kind TEXT, pence INTEGER, units INTEGER, n INTEGER)"
        )
        db.executemany(
            "INSERT INTO pieces VALUES (:kind,:amount_pence,:units,:lines)", self.rows
        )
        totals = db.execute("""SELECT kind, COUNT(*), SUM(pence), SUM(units), SUM(n)
                              FROM pieces GROUP BY kind ORDER BY kind""").fetchall()
        self.assertEqual(
            totals,
            [
                ("credit", 3690, 69168782, 193993, 8928),
                ("sale", 19140, 1001682980, 5274127, 504992),
            ],
        )
        net = db.execute(
            "SELECT SUM(CASE kind WHEN 'sale' THEN pence ELSE -pence END) FROM pieces"
        ).fetchone()[0]
        self.assertEqual(net, 932514198)

    def test_panier_reconstruit_et_biais_des_moyennes(self):
        results = baskets(self.rows)
        target = Fraction(1001682980, 19140)
        self.assertEqual(results["ventes"], (1, target))
        self.assertEqual(results["mois"][0], 12)
        self.assertEqual(results["pays"][0], 38)
        self.assertEqual(results["mois_pays"][0], 284)
        for key, amount in [
            ("mois", 520.560173),
            ("pays", 925.904272),
            ("mois_pays", 1016.797511),
        ]:
            self.assertAlmostEqual(float(results[key][1] / 100), amount, places=6)
        for key in (
            lambda r: r["day"][:7],
            lambda r: r["country"],
            lambda r: (r["day"][:7], r["country"]),
        ):
            counts, values = Counter(), Counter()
            for row in self.rows:
                if row["kind"] == "sale":
                    counts[key(row)] += 1
                    values[key(row)] += int(row["amount_pence"])
            weighted = sum(
                Fraction(values[k], counts[k]) * counts[k] for k in counts
            ) / sum(counts.values())
            self.assertEqual(weighted, target)
