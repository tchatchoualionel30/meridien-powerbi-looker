"""Contrôles structurels du projet LookML. Aucune connexion réseau ou SQL."""
import csv
from decimal import Decimal
from pathlib import Path
import re
import unittest

import lkml
import sqlglot
from sqlglot import exp
import yaml

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {
    "web": [
        "net", "orders", "basket", "credit_share", "posted_month gross net credits",
        "country basket", "country gross credits net orders basket credit_share",
    ],
    "retail": [
        "current_index", "previous", "change", "period_month current_index previous",
        "sector period_month current_index previous change",
    ],
}
SORTS = {
    "web_5": "web.posted_month", "web_6": "web.basket desc",
    "web_7": "web.net desc", "retail_4": "retail.period_month",
    "retail_5": "retail.period_month desc",
}
FILTERS = {
    "web": {"Pays": "web.country", "Mois": "web.month_key", "Année": "web.year_key"},
    "retail": {"Série": "retail.sector", "Année": "retail.year_key", "Mois": "retail.month_key"},
}
DEFAULTS = {"Série": "Vêtements et chaussures", "Année": "2025"}
MEASURES = {
    "web": {
        "gross": "sum", "credits": "sum", "orders": "sum", "net": "number",
        "basket": "number", "credit_share": "number",
    },
    "retail": {
        "series_count": "count_distinct", "observation_count": "sum",
        "matched_count": "sum", "mean_now": "average", "mean_prior": "average",
        "current_index": "number", "previous": "number", "change": "number",
    },
}
DEPENDENCIES = {
    "net": {"gross", "credits"}, "basket": {"gross", "orders"},
    "credit_share": {"credits", "gross"}, "current_index": {"series_count", "mean_now"},
    "previous": {"series_count", "matched_count", "observation_count", "mean_prior"},
    "change": {"current_index", "previous"},
}


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def unique(items, key="name"):
    result = {item[key]: item for item in items}
    if len(result) != len(items):
        raise ValueError(f"{key} dupliqué")
    return result


class StrictYaml(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep=deep)
        if len(result) != len(node.value):
            raise ValueError(f"Clé YAML dupliquée à la ligne {node.start_mark.line + 1}")
        return result


class LookML(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = lkml.load(read("meridien.model.lkml"))
        cls.views, cls.dashboards, cls.fields = {}, {}, {}
        for name in FIELDS:
            view, = lkml.load(read(f"views/{name}.view.lkml"))["views"]
            cls.views[name] = view
            dashboard, = yaml.load(read(f"dashboards/{name}.dashboard.lookml"), Loader=StrictYaml)
            cls.dashboards[name] = dashboard
            fields = view["dimensions"] + view["measures"]
            for group in view["dimension_groups"]:
                fields += [dict(name=f"{group['name']}_{t}") for t in group["timeframes"]]
            cls.fields[name] = unique(fields)

    def test_modele_et_deux_explorations_independantes(self):
        self.assertEqual(self.model["connection"], "meridien_postgres")
        files = {f.relative_to(ROOT).as_posix() for pattern in self.model["includes"]
                 for f in ROOT.glob(pattern.lstrip("/"))}
        self.assertEqual(files, {f"views/{n}.view.lkml" for n in FIELDS}
                         | {f"dashboards/{n}.dashboard.lookml" for n in FIELDS})
        explores = unique(self.model["explores"])
        self.assertEqual(set(explores), set(FIELDS))
        for name, view in self.views.items():
            self.assertEqual(view["name"], name)
            self.assertEqual(explores[name].get("from", name), name)
            self.assertFalse(explores[name].get("joins"))
            pk = [f["name"] for f in view["dimensions"] if f.get("primary_key") == "yes"]
            self.assertEqual(pk, ["doc_id" if name == "web" else "observation"])
            group, = view["dimension_groups"]
            self.assertEqual((group["type"], group["datatype"], group["convert_tz"]),
                             ("time", "date", "no"))
            self.assertEqual(group["timeframes"],
                             (["date"] if name == "web" else []) + ["month", "quarter", "year"])

    def test_sources_postgresql_et_correspondance_csv(self):
        tables = sqlglot.parse(read("sql/tables.sql"), read="postgres")
        columns = {q.find(exp.Table).sql(): [f.name for f in q.find_all(exp.ColumnDef)]
                   for q in tables if q.args["kind"] == "TABLE"}
        self.assertEqual(set(columns), {"meridien.web", "meridien.retail"})
        load = read("sql/load.psql")
        self.assertIn(r"\set ON_ERROR_STOP on", load)
        self.assertLess(load.index(r"\ir tables.sql"), load.index(r"\copy"))
        self.assertLess(load.rindex(r"\copy"), load.index(r"\ir compare.sql"))
        for table, names in columns.items():
            path = "data/" + table.split(".")[1] + ".csv"
            with (ROOT / path).open(encoding="utf-8", newline="") as stream:
                self.assertEqual(next(csv.reader(stream)), names)
            self.assertIn(f"\\copy {table} FROM '{path}'", load)
        view = sqlglot.parse_one(read("sql/compare.sql"), read="postgres")
        self.assertEqual(view.args["kind"], "VIEW")
        self.assertEqual(view.find(exp.Table).sql(), "meridien.series")
        projected = view.expression
        columns["meridien.series"] = projected.named_selects
        self.assertEqual(projected.named_selects, ["month", "sector", "index10", "previous10"])
        self.assertEqual(projected.expressions[-1].this.sql(), "p.index10")
        self.assertIsNone(projected.args.get("where"))
        join, = projected.args["joins"]
        self.assertEqual(join.args["side"], "LEFT")
        self.assertEqual(join.args["on"], sqlglot.parse_one(
            "p.sector = r.sector AND p.month = r.month - INTERVAL '1 year'", read="postgres"))
        for name, expected in (("web", "meridien.web"), ("retail", "meridien.series")):
            item = self.views[name]
            self.assertEqual(item["sql_table_name"], expected)
            fields = item["dimensions"] + item["dimension_groups"] + item["measures"]
            references = {c for f in fields for c in re.findall(r"\$\{TABLE\}\.(\w+)", f["sql"])}
            self.assertEqual(references, set(columns[expected]))
            audit = sqlglot.parse_one(read(f"sql/check_{name}.sql"), read="postgres")
            visible = {m["name"] for m in item["measures"] if m.get("hidden") != "yes"}
            self.assertEqual(audit.named_selects[:2], ["period_key", "segment_key"])
            self.assertEqual(set(audit.named_selects[2:]), visible)
            self.assertIn(expected, {t.sql() for t in audit.find_all(exp.Table)})

    def test_mesures_dependances_et_details(self):
        for name, view in self.views.items():
            measures = unique(view["measures"])
            self.assertEqual({k: f["type"] for k, f in measures.items()}, MEASURES[name])
            for key, f in measures.items():
                refs = set(re.findall(r"\$\{([^}]+)\}", f["sql"])) - {"TABLE"}
                self.assertEqual(refs, DEPENDENCIES.get(key, set()))
                self.assertTrue(refs <= set(measures))
                if name == "retail":
                    self.assertEqual(f.get("hidden") == "yes", f["type"] != "number")
                else:
                    self.assertEqual(f["drill_fields"], ["detail*"])
                if key in {"basket", "credit_share", "change"}:
                    self.assertIn("NULLIF(", f["sql"].upper())
        for key in ("amount", "gross", "credits", "net", "basket"):
            field = self.fields["web"][key]
            self.assertEqual(field.get("value_format_name"), "gbp", key)
            self.assertNotIn("value_format", field, key)
        detail, = self.views["web"]["sets"]
        self.assertEqual(detail["name"], "detail")
        self.assertEqual(detail["fields"], "doc_id posted_date country kind amount units lines".split())
        self.assertTrue(set(detail["fields"]) <= set(self.fields["web"]))

    def test_six_filtres_et_defauts(self):
        with (ROOT / "data/retail.csv").open(encoding="utf-8", newline="") as stream:
            self.assertEqual(sum(r["sector"] == DEFAULTS["Série"] and r["month"][:4] == DEFAULTS["Année"]
                                 for r in csv.DictReader(stream)), 12)
        for name, dashboard in self.dashboards.items():
            filters = unique(dashboard["filters"])
            self.assertEqual({k: f["field"] for k, f in filters.items()}, FILTERS[name])
            for key, f in filters.items():
                self.assertEqual((f["type"], f["model"], f["explore"]), ("field_filter", "meridien", name))
                self.assertIn(f["field"].split(".")[1], self.fields[name])
                self.assertIs(f["required"], name == "retail" and key != "Mois")
                self.assertIs(f["allow_multiple_values"], name == "web" or key == "Mois")
                self.assertEqual(f.get("default_value"), DEFAULTS.get(key) if name == "retail" else None)

    def test_douze_tuiles_champs_tri_et_grille(self):
        for name, dashboard in self.dashboards.items():
            self.assertEqual(dashboard["dashboard"], f"meridien_{name}")
            self.assertEqual(dashboard["layout"], "newspaper")
            elements = unique(dashboard["elements"])
            self.assertEqual(len(elements), len(FIELDS[name]))
            used = set()
            for i, layout in enumerate(FIELDS[name], 1):
                key = f"{name}_{i}"
                tile = elements[key]
                self.assertEqual((tile["model"], tile["explore"]), ("meridien", name))
                self.assertEqual(tile["listen"], FILTERS[name])
                self.assertEqual(tile["fields"], [f"{name}.{f}" for f in layout.split()])
                for field in layout.split():
                    self.assertNotEqual(self.fields[name][field].get("hidden"), "yes")
                self.assertEqual(tile.get("sorts", []), [SORTS[key]] if key in SORTS else [])
                for order in tile.get("sorts", []):
                    self.assertIn(order.split()[0], tile["fields"])
                expected = {"web_5": "looker_line", "web_6": "looker_bar", "web_7": "looker_grid",
                            "retail_4": "looker_line", "retail_5": "looker_grid"}
                self.assertEqual(tile["type"], expected.get(key, "single_value"))
                if tile["type"] == "looker_line":
                    self.assertIs(tile.get("show_null_points"), False, key)
                    self.assertIs(tile.get("discontinuous_nulls"), True, key)
                    self.assertNotIn(tile.get("stacking"), ("normal", "percent"), key)
                if key in SORTS:
                    self.assertEqual(tile["limit"], 10 if key == "web_6" else 500)
                x, y, w, h = (tile[k] for k in ("col", "row", "width", "height"))
                self.assertTrue(min(x, y) >= 0 and min(w, h) > 0 and x + w <= 24)
                area = {(a, b) for a in range(x, x + w) for b in range(y, y + h)}
                self.assertFalse(area & used, key)
                used |= area

    def test_trois_assertions_lookml_et_leurs_sources(self):
        with (ROOT / "data/web.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        orders = sum(r["kind"] == "sale" for r in rows)
        net = sum(int(r["amount_pence"]) * (1 if r["kind"] == "sale" else -1) for r in rows)
        expected = {
            "volume_de_ventes": ("web", ["orders"], "${web.orders} = " + str(orders)),
            "rapprochement_du_net": ("web", ["net"], "abs(${web.net} - "
                                     + str(Decimal(net) / 100) + ") < 0.005"),
            "aucune_reference_avant_2021": ("retail", ["sector", "previous"],
                                            "is_null(${retail.previous})"),
        }
        tests = unique(self.model["tests"])
        self.assertEqual(set(tests), set(expected))
        for key, (name, names, expression) in expected.items():
            test = tests[key]
            query = test["explore_source"]
            self.assertEqual(query["name"], name)
            self.assertEqual({c["name"]: c["field"] for c in query["columns"]},
                             {f: f"{name}.{f}" for f in names})
            self.assertTrue(set(names) <= set(self.fields[name]))
            filters = [[{"retail.year_key": "2021"}]] if name == "retail" else []
            self.assertEqual(query.get("filters__all", []), filters)
            assertion, = test["asserts"]
            self.assertEqual(assertion["expression"], expression)
