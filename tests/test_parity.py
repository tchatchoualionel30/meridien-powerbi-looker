"""Recette des mesures et des fichiers publiés, sans requête sur un serveur BI."""

import unittest
from decimal import Decimal as D
from pathlib import Path
from shutil import copyfile
from statistics import mean
from tempfile import TemporaryDirectory
from unittest.mock import patch

import parity

SECTOR = "Vêtements et chaussures"


class Rapprochement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Régénérer les exports sans risquer d'écraser les témoins versionnés.
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        for path in (
            "data/web.csv",
            "data/retail.csv",
            "data/dax.sha256",
            "dax/web.csv",
            "dax/retail.csv",
            "powerbi/Meridien.SemanticModel/model.bim",
            "sql/tables.sql",
            "sql/compare.sql",
            "views/web.view.lkml",
            "views/retail.view.lkml",
        ):
            target = cls.root / path
            target.parent.mkdir(exist_ok=True, parents=True)
            copyfile(parity.ROOT / path, target)
        with patch.object(parity, "ROOT", cls.root):
            cls.report = parity.audit(export=True)
        cls.results = {
            name: {(p, s): sql for p, s, _, sql in item["cases"]}
            for name, item in cls.report.items()
        }

    def test_neuf_mesures_sur_tous_les_groupes(self):
        self.assertEqual(set(self.report), {"web", "retail"})
        self.assertEqual(parity.totals(self.report), 3648)
        for name, rows, groups, metrics, blanks in (
            ("web", 22830, 344, 6, 18),
            ("retail", 420, 528, 3, 394),
        ):
            item = self.report[name]
            self.assertEqual(item["n"], rows)
            self.assertEqual(len(item["metrics"]), metrics)
            self.assertEqual(len(item["cases"]), groups)
            self.assertEqual(len(self.results[name]), groups)
            self.assertEqual(sum(r[2].count(None) for r in item["cases"]), blanks)
            for period, segment, ref, sql in item["cases"]:
                self.assertEqual(len(sql), metrics)
                for a, b in zip(ref, sql, strict=True):
                    if a is None or b is None:
                        self.assertIs(a, b, (name, period, segment))
                    else:
                        self.assertAlmostEqual(a, b, delta=1e-9, msg=(name, period, segment))

    def test_exports_csv_et_sql_reproductibles(self):
        for name in self.report:
            for path in (f"exports/{name}.csv", f"sql/check_{name}.sql"):
                with self.subTest(path=path):
                    self.assertEqual(
                        (self.root / path).read_bytes(), (parity.ROOT / path).read_bytes()
                    )

    def test_ventes_et_panier_pondere(self):
        web = self.results["web"]
        gross, credits, net, n, basket, share = web["*", "*"]
        self.assertEqual((gross, credits, net, n), (10016829.80, 691687.82, 9325141.98, 19140))
        self.assertAlmostEqual(basket, gross / n)
        self.assertAlmostEqual(share, credits / gross)
        by_month = [v[4] for (p, s), v in web.items() if p != "*" and s == "*"]
        by_country = [v[4] for (p, s), v in web.items() if p == "*" and s != "*"]
        self.assertAlmostEqual(mean(by_month), 520.5601729249)
        self.assertAlmostEqual(mean(by_country), 925.9042724780)
        for wrong in (mean(by_month), mean(by_country)):
            self.assertNotAlmostEqual(wrong, basket)

    def test_avoirs_seuls_et_taux_superieur_a_cent_pour_cent(self):
        web = self.results["web"]
        self.assertEqual(web["2011-01", "Japan"], [0, 109.80, -109.80, 0, None, None])
        self.assertAlmostEqual(web["2011-03", "Japan"][5], 122.56 / 48.90)

    def test_historique_absent_et_periode_complete(self):
        retail = self.results["retail"]
        self.assertEqual(retail["2021-01", SECTOR], [72.6, None, None])
        self.assertEqual(retail["2021", SECTOR][1:], [None, None])
        current, previous, change = retail["2025", SECTOR]
        self.assertAlmostEqual(current, 12166 / 120)
        self.assertAlmostEqual(previous, 12287 / 120)
        self.assertAlmostEqual(change, 12166 / 12287 - 1)

    def test_un_mois_manquant_invalide_le_comparatif_annuel_de_sa_seule_branche(self):
        rows = parity.snapshot(parity.model()["retail"], "retail")
        hole = ("2024-11-01", SECTOR)
        reduced = [r for r in rows if tuple(r[:2]) != hole]
        self.assertEqual(len(reduced), 419)
        ref = dict(parity.reference("retail", reduced))
        with parity.db() as conn:
            conn.execute("DELETE FROM meridien.retail WHERE month = ? AND sector = ?", hole)
            rows_sql = conn.execute(parity.read("sql/check_retail.sql")).fetchall()
        parity.compare("retail", ref, rows_sql)
        self.assertEqual(ref["2025", SECTOR], [D(12166) / 120, None, None])
        self.assertEqual(ref["2025-11", SECTOR][1:], [None, None])
        self.assertIsNotNone(ref["2025-12", SECTOR][1])
        self.assertIsNotNone(ref["2025", "Total du détail"][1])

    def test_aucune_moyenne_de_plusieurs_branches(self):
        combined = [v for (p, s), v in self.results["retail"].items() if s == "*"]
        self.assertEqual(len(combined), 1 + 5 + 60)
        for values in combined:
            self.assertEqual(values, [None, None, None])


class ComparaisonStricte(unittest.TestCase):
    def setUp(self):
        self.key = ("2025", SECTOR)
        self.expected = {self.key: [D(110), D(100), D("0.1")]}
        self.row = (*self.key, 110, 100, 0.1)

    def test_cles_sql_dupliquees_ou_inattendues(self):
        for rows in ([self.row, self.row], [("2026", *self.row[1:])]):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "Clé SQL inattendue"):
                parity.compare("retail", self.expected, rows)

    def test_groupe_absent_meme_si_toutes_les_mesures_sont_vides(self):
        with self.assertRaisesRegex(ValueError, "Groupes absents"):
            parity.compare("retail", {("2025", "*"): [None] * 3}, [])

    def test_serie_dupliquee_dans_la_reference(self):
        rows = [["2025-01-01", SECTOR, n] for n in (1000, 1100)]
        with self.assertRaisesRegex(ValueError, "Plusieurs indices"):
            dict(parity.reference("retail", rows))

    def test_zero_et_absence_ne_sont_pas_interchangeables(self):
        for a, b in ((None, 0), (D(0), None)):
            ref = {self.key: [D(110), a, None]}
            with self.subTest(attendu=a), self.assertRaisesRegex(ValueError, "previous"):
                parity.compare("retail", ref, [(*self.key, 110, b, None)])

    def test_tolerance_absolue_et_denombrement_exact(self):
        parity.compare("retail", self.expected, [(*self.key, 110, 100, 0.10000001)])
        with self.assertRaisesRegex(ValueError, "change"):
            parity.compare("retail", self.expected, [(*self.key, 110, 100, 0.100000011)])
        ref = {("*", "*"): [D(1), D(0), D(1), D(1), D(1), D(0)]}
        with self.assertRaisesRegex(ValueError, "orders"):
            parity.compare("web", ref, [("*", "*", 1, 0, 1, 1.000000001, 1, 0)])


class Alterations(unittest.TestCase):
    def test_snapshot_colonnes_et_valeurs(self):
        table = parity.model()["retail"]
        renamed = dict(table, columns=[{"name": "date"}, *table["columns"][1:]])
        with self.assertRaisesRegex(ValueError, "colonnes modifiées"):
            parity.snapshot(renamed, "retail")
        source = parity.read("data/retail.csv")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "data/retail.csv"
            path.parent.mkdir()
            path.write_text(source.replace(",870\n", ",871\n", 1), encoding="utf-8")
            with (
                patch.object(parity, "ROOT", Path(tmp)),
                self.assertRaisesRegex(ValueError, "ligne 1$"),
            ):
                parity.snapshot(table, "retail")

    def test_signature_dax_modifiee(self):
        tables = parity.model()
        tables["web"]["measures"][0]["expression"] = "0"
        with (
            patch.object(parity, "model", return_value=tables),
            self.assertRaisesRegex(ValueError, "DAX"),
        ):
            parity.audit()

    def test_formules_sql_valides_mais_fausses(self):
        for name, metric, sql in (
            ("web", "basket", "${net} / NULLIF(${orders}, 0)"),
            ("retail", "current_index", "${mean_now}"),
            ("retail", "previous", "CASE WHEN ${series_count} = 1 THEN ${mean_prior} END"),
        ):
            with self.subTest(metric=metric):
                views = {k: parity.view(k) for k in ("web", "retail")}
                measure = next(m for m in views[name]["measures"] if m["name"] == metric)
                measure["sql"] = sql
                with (
                    patch.object(parity, "view", side_effect=views.__getitem__),
                    self.assertRaisesRegex(ValueError, rf"{name} .* {metric} · attendu"),
                ):
                    parity.audit()

    def test_compilation_refuse_cycle_agregation_imbriquee_et_filtre_ignore(self):
        for changes, cause in (
            ({"sql": "${basket}"}, "Cycle de mesures"),
            ({"type": "sum"}, "Agrégation imbriquée"),
            ({"filters": [{"kind": "sale"}]}, "Paramètre de mesure non géré"),
        ):
            measures = {m["name"]: m for m in parity.view("web")["measures"]}
            measures["basket"].update(changes)
            with self.subTest(modification=changes), self.assertRaisesRegex(ValueError, cause):
                parity.compile_metric(measures, "basket")


if __name__ == "__main__":
    unittest.main()
