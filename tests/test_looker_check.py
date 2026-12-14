"""Essais hors connexion du lecteur Looker. Aucune exécution sur une instance."""

import csv
from decimal import Decimal
import io
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools import looker_check as lc


# Les sorties SQL du dépôt alimentent le double. La référence DAX n'est jamais
# copiée dans une réponse simulée. La forme attendue est indépendante de GROUPS.
MEASURES = {
    "web": ["gross", "credits", "net", "orders", "basket", "credit_share"],
    "retail": ["current_index", "previous", "change"],
}


class Offline:
    def __init__(self):
        self.calls = []
        self.rows = {}
        for name, measures in MEASURES.items():
            field = "country" if name == "web" else "sector"
            for row in csv.DictReader(io.StringIO(lc.parity.read(f"exports/{name}.csv"))):
                dims = {}
                if row["period"] != "*":
                    dims["year_key"] = row["period"][:4]
                    if len(row["period"]) == 7:
                        dims["month_key"] = row["period"][5:]
                if row["segment"] != "*":
                    dims[field] = row["segment"]
                record = {**dims, **{m: row[m] or None for m in measures}}
                qualified = {f"{name}.{k}": value for k, value in record.items()}
                self.rows.setdefault((name, tuple(qualified)), []).append(qualified)

    def run(self, *, result_format, body, cache, apply_formatting, apply_vis):
        self.calls.append((body.model, body.view, body.limit, result_format, cache, apply_formatting, apply_vis))
        rows = self.rows[body.view, tuple(body.fields)]
        # Les résultats ne doivent pas dépendre du tri. La réponse du SDK peut être binaire.
        payload = json.dumps(rows[::-1], ensure_ascii=False)
        return payload.encode() if body.view == "web" else payload

    def audit(self):
        return lc.check(self.run, SimpleNamespace)


class TestLookerCheck(unittest.TestCase):
    def project(self):
        sdk = Mock()
        sdk.lookml_model.return_value = SimpleNamespace(project_name="meridien_test")
        sdk.validate_project.return_value = SimpleNamespace(
            models_not_validated=[], errors=[], project_digest="version-test")
        sdk.run_lookml_test.return_value = [
            SimpleNamespace(test_name=name, model_name="meridien", assertions_count=1,
                            assertions_failed=0, success=True, errors=[], warnings=[])
            for name in ("volume_de_ventes", "rapprochement_du_net", "aucune_reference_avant_2021")]
        return sdk

    def test_validation_cible_uniquement_le_bon_projet(self):
        sdk = self.project()
        with self.assertRaisesRegex(ValueError, "projet indiqué"):
            lc.validate(sdk, "autre")
        sdk.validate_project.assert_not_called()
        self.assertEqual(lc.validate(sdk, "meridien_test"), ("version-test", 0))
        sdk.run_lookml_test.assert_called_once_with("meridien_test", model="meridien")

    def test_validation_incomplete_ou_en_erreur(self):
        for field, value in (("errors", [SimpleNamespace(severity="error")]),
                             ("errors", None), ("models_not_validated", ["meridien"])):
            sdk = self.project()
            setattr(sdk.validate_project.return_value, field, value)
            with self.assertRaisesRegex(ValueError, "Validation LookML"):
                lc.validate(sdk, "meridien_test")
            sdk.run_lookml_test.assert_not_called()

    def test_test_natif_absent_ou_invalide(self):
        for field, value in (("test_name", "autre"), ("success", False), ("assertions_count", 0),
                             ("assertions_failed", 1), ("model_name", "autre"), ("errors", ["erreur"])):
            sdk = self.project()
            setattr(sdk.run_lookml_test.return_value[0], field, value)
            with self.subTest(field=field), self.assertRaises(ValueError):
                lc.validate(sdk, "meridien_test")
        sdk = self.project()
        sdk.run_lookml_test.return_value = []
        with self.assertRaisesRegex(ValueError, "trois tests"):
            lc.validate(sdk, "meridien_test")

    def test_sdk_officiel_serialisation_sans_reseau(self):
        try:
            import looker_sdk
            from looker_sdk.rtl.transport import HttpMethod, Response, ResponseMode
        except ImportError:
            self.skipTest("Test facultatif du transport. Installer looker-sdk.")
        stub = Offline()
        with patch.dict(os.environ, {"LOOKERSDK_BASE_URL": "https://meridien.invalid"}, clear=True):
            sdk = looker_sdk.init40(config_file="")

        def intercept(method, path, *, query_params, body, **kwargs):
            self.assertEqual(method, HttpMethod.POST)
            self.assertTrue(path.endswith("/queries/run/json"))
            self.assertEqual(query_params, {"cache": "false", "apply_vis": "false",
                                            "apply_formatting": "false"})
            query = json.loads(body)
            self.assertEqual(query["model"], "meridien")
            self.assertEqual(query["limit"], "500")
            rows = stub.rows[query["view"], tuple(query["fields"])]
            return Response(True, json.dumps(rows).encode(), ResponseMode.STRING)

        with patch.object(sdk.transport, "request", side_effect=intercept) as request:
            totals = lc.check(sdk.run_inline_query, looker_sdk.models40.WriteQuery)
            self.assertEqual(totals, (10, 872, 3648, 412))
            self.assertEqual(request.call_count, 10)

        # Le SDK sérialise les appels et décode les réponses. Aucun serveur n’est contacté.
        responses = [
            {"project_name": "meridien_test"},
            {"errors": [], "models_not_validated": [], "project_digest": "version-test"},
            [vars(test) for test in self.project().run_lookml_test.return_value],
        ]
        replies = [Response(True, json.dumps(x).encode(), ResponseMode.STRING) for x in responses]
        with patch.object(sdk.transport, "request", side_effect=replies) as request:
            self.assertEqual(lc.validate(sdk, "meridien_test"), ("version-test", 0))
            self.assertEqual(request.call_count, 3)
            self.assertTrue(request.call_args.args[1].endswith("/projects/meridien_test/lookml_tests/run"))
            self.assertEqual(request.call_args.kwargs["query_params"], {"model": "meridien"})

    def test_dix_groupements_sans_cache_ni_formatage(self):
        stub = Offline()
        self.assertEqual(stub.audit(), (10, 872, 3648, 412))
        self.assertEqual(len(stub.calls), 10)
        for i, call in enumerate(stub.calls):
            self.assertEqual(call, ("meridien", "web" if i < 4 else "retail", "500",
                                    "json", False, False, False))

    def test_zero_et_null_ne_sont_pas_interchangeables(self):
        for name, target in [("retail", "current_index"), ("web", "gross")]:
            with self.subTest(name=name):
                stub = Offline()
                first = next(rows[0] for (view, _), rows in stub.rows.items() if view == name)
                first[f"{name}.{target}"] = 0 if name == "retail" else None
                with self.assertRaisesRegex(ValueError, target):
                    stub.audit()

    def test_champ_absent_meme_si_blanc_attendu(self):
        stub = Offline()
        first = next(rows[0] for (view, _), rows in stub.rows.items() if view == "retail")
        self.assertIsNone(first.pop("retail.previous"))
        with self.assertRaisesRegex(ValueError, "champs"):
            stub.audit()

    def test_troncature_surplus_et_absence_de_liste(self):
        for result in ([], [{}] * 419, [{}] * 421, [{}] * 500, {"error": "échec"}):
            with self.subTest(n=len(result)), self.assertRaisesRegex(ValueError, "420"):
                list(lc.decode(json.dumps(result), "retail", ("year_key", "month_key", "sector"), 420))

    def test_doublon_de_ligne_ou_de_champ_json(self):
        stub = Offline()
        group = next(rows for rows in stub.rows.values() if len(rows) == 293)
        group[0] = group[1]
        with self.assertRaisesRegex(ValueError, "dupliquée"):
            stub.audit()
        with self.assertRaisesRegex(ValueError, "dupliqué"):
            list(lc.decode('[{"web.gross":0, "web.gross":1}]', "web", (), 1))

    def test_dimension_invalide_ou_cle_hors_reference(self):
        for field, value in [("month_key", "1"), ("year_key", None), ("country", "*"), ("country", "XXX")]:
            stub = Offline()
            group = next(rows for rows in stub.rows.values() if len(rows) == 293)
            group[0]["web." + field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                stub.audit()

    def test_valeurs_numeriques_brutes_et_formats_rejetes(self):
        row = {"retail.current_index": 0, "retail.previous": 110.25, "retail.change": "-1.0"}
        self.assertEqual(list(lc.decode(json.dumps([row]), "retail", (), 1)),
                         [("*", "*", Decimal(0), Decimal("110.25"), Decimal("-1"))])
        for bad in [True, "0,60 %", "£1", "", "null", "NaN", float("inf")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                list(lc.decode(json.dumps([{**row, "retail.change": bad}]), "retail", (), 1))

    def test_montant_hors_tolerance_et_commandes_exactes(self):
        for field, wrong in [("orders", "19140.000000001"), ("net", "9325141.981")]:
            stub = Offline()
            next(iter(stub.rows.values()))[0]["web." + field] = wrong
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                stub.audit()

    def test_interruption_sans_fuite_de_detail_ni_resultat_local(self):
        def failed(**kwargs):
            raise OSError("information de transport fictive")

        with self.assertRaisesRegex(RuntimeError, "interrompue") as error:
            lc.check(failed, SimpleNamespace)
        self.assertNotIn("fictive", str(error.exception))

    def test_cli_sans_sdk_echoue_avant_toute_connexion(self):
        with patch.dict("sys.modules", {"looker_sdk": None}), patch("sys.argv", ["looker_check"]):
            with self.assertRaisesRegex(SystemExit, "SDK officiel requis"):
                lc.main()


if __name__ == "__main__":
    unittest.main()
