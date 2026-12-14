"""Comparer Méridien sur Looker API 4 aux exports Desktop avec dix requêtes en lecture seule.

Depuis la racine du dépôt, installer en complément looker-sdk et configurer le SDK
officiel hors dépôt. Puis lancer python -m tools.looker_check. Seule une exécution
complète sur l'instance peut afficher un succès. Aucun résultat local de substitution.
"""

import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import parity
import lkml


# Chaque regroupement passe par Looker, y compris les totaux et les ratios.
MONTH = ("year_key", "month_key")
GROUPS = {
    "web": [((), 1), (("country",), 38), (MONTH, 12), (MONTH + ("country",), 293)],
    "retail": [((), 1), (("sector",), 7), (("year_key",), 5), (("year_key", "sector"), 35),
               (MONTH, 60), (MONTH + ("sector",), 420)],
}
LIMIT = 500  # Marge au-dessus du regroupement le plus large (420).
API_DOC = "https://docs.cloud.google.com/looker/docs/reference/looker-api/latest/methods/Query/run_inline_query"


def unique_fields(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("Champ JSON dupliqué")
    return record


def numeric(value):
    # JSON null est la seule représentation acceptée pour un blanc DAX.
    if value is None:
        return None
    if isinstance(value, str) and re.fullmatch(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", value):
        value = Decimal(value)
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("Mesure absente, formatée ou non numérique")
    return value


def decode(raw, name, dims, count):
    if not isinstance(raw, (str, bytes)):
        raise ValueError("Réponse Looker inattendue")
    rows = json.loads(raw, parse_float=Decimal, parse_int=Decimal, object_pairs_hook=unique_fields)
    if not isinstance(rows, list) or len(rows) >= LIMIT or len(rows) != count:
        raise ValueError(f"{name} {dims} · résultat incomplet ou inattendu, {count} lignes attendues")
    columns = {f"{name}.{key}" for key in (*dims, *parity.MAP[name])}
    for record in rows:
        if not isinstance(record, dict) or set(record) != columns:
            raise ValueError(f"{name} {dims} · champs manquants ou inattendus")
        period = "*"
        if "year_key" in dims:
            period = record[f"{name}.year_key"]
            if not isinstance(period, str) or not re.fullmatch(r"[0-9]{4}", period):
                raise ValueError("Année Looker invalide")
        if "month_key" in dims:
            month = record[f"{name}.month_key"]
            if not isinstance(month, str) or not re.fullmatch(r"0[1-9]|1[0-2]", month):
                raise ValueError("Mois Looker invalide")
            period += "-" + month
        field = "country" if name == "web" else "sector"
        segment = "*"
        if field in dims:
            segment = record[f"{name}.{field}"]
            if not isinstance(segment, str) or segment in ("", "*"):
                raise ValueError("Pays ou branche invalide")
        yield period, segment, *(numeric(record[f"{name}.{metric}"]) for metric in parity.MAP[name])


def check_source():
    if parity.signature(parity.model()) != parity.read("data/dax.sha256").strip():
        raise ValueError("Les mesures DAX ont changé. Revoir la référence Desktop.")
    for name, fingerprint in {
        "web": "03ae704faf77f98c28f8b52901b5dc4a12793c2548d1649df2a3974ac20fb7f9",
        "retail": "770ba330a23f4d5fc616c07b1271210d468ff8499eaf537310875a50d3e64132",
    }.items():
        if hashlib.sha256((parity.ROOT / "dax" / f"{name}.csv").read_bytes()).hexdigest() != fingerprint:
            raise ValueError(f"{name} · l’export ne correspond plus à la référence Desktop.")


def call_api(method, *args, **kwargs):
    """Les détails de transport du SDK peuvent contenir des informations privées."""
    try:
        return method(*args, **kwargs)
    except Exception:
        raise RuntimeError("Validation LookML interrompue. Vérifier l’instance, le projet et les droits.") from None


def validate(sdk, project):
    """Valider le projet ciblé et exiger les tests du modèle, sans publier de changement."""
    expected = {t["name"] for t in lkml.load(parity.read("meridien.model.lkml"))["tests"]}
    if len(expected) != 3:
        raise ValueError("Trois tests LookML sont attendus dans le modèle local.")
    target = call_api(sdk.lookml_model, "meridien", fields="project_name")
    if not target or target.project_name != project:
        raise ValueError("Le projet indiqué ne contient pas le modèle meridien sur cette instance.")
    report = call_api(sdk.validate_project, project)
    if not report or report.models_not_validated or report.errors is None or any(
            item.severity not in ("info", "success") for item in report.errors):
        raise ValueError("Validation LookML incomplète ou anomalie à examiner dans Project Health.")
    tests = call_api(sdk.run_lookml_test, project, model="meridien")
    if not tests or len(tests) != 3 or {t.test_name for t in tests} != expected:
        raise ValueError("Les trois tests LookML attendus n’ont pas tous été exécutés.")
    for result in tests:
        if (result.model_name != "meridien" or result.success is not True or result.errors
                or not result.assertions_count or result.assertions_failed != 0):
            raise ValueError(f"Vérifier le test LookML {result.test_name} dans Project Health.")
    return report.project_digest, sum(len(t.warnings or []) for t in tests)


def check(run_inline_query, write_query):
    """Le client réel est initialisé uniquement dans main. Les tests injectent un double."""
    check_source()
    queries = contexts = cells = blanks = 0
    for name, groups in GROUPS.items():
        expected = parity.native(name)
        actual = []
        seen = set()
        for dims, count in groups:
            body = write_query(model="meridien", view=name, limit=str(LIMIT),
                               fields=[f"{name}.{field}" for field in (*dims, *parity.MAP[name])])
            try:
                raw = run_inline_query(result_format="json", body=body, cache=False,
                                       apply_formatting=False, apply_vis=False)
            except Exception:
                # Ne jamais afficher une erreur de transport susceptible de contenir des identifiants.
                raise RuntimeError(f"Requête Looker interrompue pour {name} {dims}") from None
            queries += 1
            for row in decode(raw, name, dims, count):
                key = row[:2]
                if key in seen or key not in expected:
                    raise ValueError(f"{name} {dims} · clé dupliquée ou inconnue")
                seen.add(key)
                actual.append(row)
                cells += len(row) - 2
                blanks += row[2:].count(None)
        parity.compare(name, expected, actual)
        contexts += len(actual)
    totals = (queries, contexts, cells, blanks)
    if totals != (10, 872, 3648, 412):
        raise ValueError("Couverture différente du contrat Méridien")
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=API_DOC)
    parser.add_argument("--config", type=Path, help="Fichier INI du SDK, conservé en dehors du dépôt.")
    parser.add_argument("--project", help="Nom du projet LookML à valider avant les dix requêtes.")
    options = parser.parse_args()
    if options.config and options.config.resolve().is_relative_to(parity.ROOT):
        parser.error("Conserver le fichier de connexion hors du projet.")
    try:
        import looker_sdk
    except ImportError:
        sys.exit("SDK officiel requis. Installer looker-sdk en complément du projet.")
    try:
        # Sans chemin explicite, utiliser uniquement les variables LOOKERSDK_*.
        sdk = looker_sdk.init40(config_file=str(options.config) if options.config else "")
    except Exception:
        sys.exit("Initialisation impossible. Vérifier la configuration du SDK Looker API 4.")
    try:
        if options.project:
            check_source()
            digest, warnings = validate(sdk, options.project)
            print(f"LookML · projet {options.project} · empreinte {digest or 'indisponible'} · "
                  f"3 tests réussis · {warnings} avertissement(s)")
        queries, contexts, cells, blanks = check(sdk.run_inline_query, looker_sdk.models40.WriteQuery)
    except (ValueError, RuntimeError) as error:
        sys.exit(f"Échec du rapprochement · {error}")
    print(f"Looker API 4 · {queries} requêtes · {contexts} contextes · "
          f"{cells} cellules conformes dont {blanks} blancs")


if __name__ == "__main__":
    main()
