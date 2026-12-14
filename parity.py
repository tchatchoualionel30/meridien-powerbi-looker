"""Recette des neuf mesures. Référence Python sur les lignes du PBIP et cible SQL issue du LookML."""
import base64
import csv
from collections import defaultdict
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path
import re
import zlib

import duckdb
import lkml
import sqlglot

ROOT = Path(__file__).resolve().parent
MAP = {
    "web": {
        "gross": "Brut ventes GBP", "credits": "Avoirs GBP", "net": "Net GBP",
        "orders": "Commandes", "basket": "Panier moyen brut GBP", "credit_share": "Taux d’avoirs"
    },
    "retail": {
        "current_index": "Indice moyen", "previous": "Indice période N-1",
        "change": "Variation relative N-1"
    }
}


def read(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


def save(path, text):
    path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")


def model():
    data = json.loads(read("powerbi/Meridien.SemanticModel/model.bim"))
    return {t["name"].lower(): t for t in data["model"]["tables"]}


def snapshot(table, name):
    """Le contenu compressé est contrôlé ligne à ligne, indépendamment du chargement CSV par SQL."""
    src = "\n".join(table["partitions"][0]["source"]["expression"])
    blocks = re.findall(r'Binary.FromText\("([^"]+)"', src)
    compressed = b"".join(base64.b64decode(b, validate=True) for b in blocks)
    rows = json.loads(zlib.decompress(compressed, -15))
    with (ROOT / "data" / f"{name}.csv").open(encoding="utf8", newline="") as stream:
        source = csv.reader(stream)
        header = next(source)
        if [c["name"] for c in table["columns"]][:len(header)] != header:
            raise ValueError(f"{name} · colonnes modifiées")
        for i, (a, b) in enumerate(zip(source, rows, strict=True), 1):
            if a != list(map(str, b)):
                raise ValueError(f"{name} · écart entre CSV et PBIP à la ligne {i}")
    return rows


def signature(tables):
    # Le témoin doit rester fixe si les mesures sont éditées. Relecture requise à chaque changement.
    contract = {name: {m["name"]: m["expression"] for m in src["measures"]}
                for name, src in tables.items()}
    text = json.dumps(contract, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def reference(name, rows):
    """Implémentation indépendante des définitions métier. Le moteur DAX n'est pas appelé."""
    buckets = defaultdict(list)
    if name == "web":
        for row in rows:
            day, country = row[:2]
            for period in ("*", day[:7]):
                for segment in ("*", country):
                    buckets[period, segment].append(row)
        for key, items in buckets.items():
            sales = [r[4] for r in items if r[3] == "sale"]
            gross = D(sum(sales)) / 100
            credits = D(sum(r[4] for r in items if r[3] == "credit")) / 100
            n = len(sales)
            yield key, [gross, credits, gross - credits, D(n), gross / n if n else None,
                        credits / gross if gross else None]
    else:
        lookup = {(day[:7], sector): D(val) / 10 for day, sector, val in rows}
        if len(lookup) != len(rows):
            raise ValueError("Plusieurs indices pour le même mois et la même série")
        for (month, sector), val in lookup.items():
            prior = str(int(month[:4])-1) + month[4:]
            for period in ("*", month[:4], month):
                for segment in ("*", sector):
                    buckets[period, segment].append((sector, val, lookup.get((prior, sector))))
        for key, items in buckets.items():
            if len({s for s, _, _ in items}) != 1:
                yield key, [None, None, None]
                continue
            now = sum(v for _, v, _ in items) / len(items)
            prev = None if any(p is None for _, _, p in items) else sum(p for _, _, p in items) / len(items)
            yield key, [now, prev, (now-prev)/prev if prev else None]


def view(name):
    return lkml.load(read(f"views/{name}.view.lkml"))["views"][0]


def compile_metric(measures, metric, parents=()):
    """Sous-ensemble explicite des seules constructions LookML utilisées dans les deux vues."""
    if metric in parents:
        raise ValueError(f"Cycle de mesures {parents} → {metric}")
    item = measures[metric]
    if set(item) - {"name", "sql", "type", "description", "label", "value_format", "value_format_name",
                    "hidden", "drill_fields"}:
        raise ValueError(f"Paramètre de mesure non géré dans {metric}")

    def expand(m):
        key = m.group(1)
        if key == "TABLE":
            return "src"
        if item["type"] != "number":
            raise ValueError(f"Agrégation imbriquée dans {metric}")
        return "(" + compile_metric(measures, key, parents + (metric,)) + ")"

    sql = re.sub(r"\$\{([^}]+)\}", expand, item["sql"])
    kinds = {"sum": "SUM({})", "count_distinct": "COUNT(DISTINCT {})", "average": "AVG({})", "number": "{}"}
    return kinds[item["type"]].format(sql)


def query(name, data):
    measures = {m["name"]: m for m in data["measures"]}
    projections = []
    for metric, label in MAP[name].items():
        if measures[metric]["label"] != label:
            raise ValueError("Intitulé modifié " + metric)
        projections.append(compile_metric(measures, metric) + " AS " + metric)
    web = name == "web"
    d, s = ("day", "country") if web else ("month", "sector")
    group = "(), (seg), (ym), (ym, seg)"
    if not web:
        group += ", (yr), (yr, seg)"
    column = "ym" if web else "ym, yr"
    sql = f"""WITH base AS (
  SELECT *,
    SUBSTR(CAST({d} AS VARCHAR), 1, 7) AS ym,
    SUBSTR(CAST({d} AS VARCHAR), 1, 4) AS yr,
    {s} AS seg
  FROM {data['sql_table_name']}
)
SELECT COALESCE({column}, '*') AS period_key, COALESCE(seg, '*') AS segment_key,
  {',\n  '.join(projections)}
FROM base AS src
GROUP BY GROUPING SETS ({group})
ORDER BY 1, 2;"""
    tree = sqlglot.parse_one(sql, read="postgres")
    if tree.key != "select" or len(tree.expressions) != len(MAP[name]) + 2:
        raise ValueError("Projection SQL incorrecte")
    return sql


def db():
    conn = duckdb.connect(":memory:")
    conn.execute("SET threads=1")
    conn.execute(read("sql/tables.sql"))
    for name in MAP:
        path = (ROOT / "data" / (name + ".csv")).as_posix().replace("'", "''")
        conn.execute(f"COPY meridien.{name} FROM '{path}' (FORMAT CSV, HEADER TRUE)")
    conn.execute(read("sql/compare.sql"))
    return conn


def compare(name, expected, actual):
    """Pas de tolérance sur les clés. NULL, zéro et groupe absent sont trois états distincts."""
    seen = set()
    for period, segment, *values in actual:
        key = (period, segment)
        if key in seen or key not in expected:
            raise ValueError(f"Clé SQL inattendue {name} {key}")
        seen.add(key)
        for metric, a, b in zip(MAP[name], expected[key], values, strict=True):
            tol = D(0) if metric == "orders" else D("0.00000001")
            if a is None or b is None:
                equal = a is b
            else:
                equal = abs(a - D(str(b))) <= tol
            if not equal:
                raise ValueError(f"{name} {key} {metric} · attendu {a} · observé {b}")
    if set(expected) != seen:
        raise ValueError(f"Groupes absents {name} · {len(set(expected)-seen)}")


def value(x):
    return None if x is None else float(round(D(str(x)), 10))


def native(name):
    """Relire les tables calculées exportées de Desktop, sans confondre vide et zéro."""
    data = {}
    with (ROOT / "dax" / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows) != ["period", "segment", *MAP[name]]:
            raise ValueError(f"{name} · en-tête DAX inattendu")
        for row in rows:
            if not row:
                continue
            p, s, *cells = row
            if (p, s) in data or len(cells) != len(MAP[name]):
                raise ValueError(f"{name} · clé DAX en double ou mesure absente {row[:2]}")
            # L'export texte de Desktop protège les nombres négatifs par une apostrophe.
            data[p, s] = [D(x[1:] if x.startswith("'-") else x) if x else None for x in cells]
    return data


def audit(export=False):
    tables = model()
    if signature(tables) != read("data/dax.sha256").strip():
        raise ValueError("La définition DAX a changé. Revoir la référence avant de la valider.")
    payload = {}
    with db() as c:
        for name, labels in MAP.items():
            table = tables[name]
            rows = snapshot(table, name)
            source = dict(reference(name, rows))
            dax = {m["name"]: m["expression"] for m in table["measures"]}
            target = view(name)
            measures = {m["name"]: m for m in target["measures"]}
            sql = query(name, target)
            results = sorted(c.execute(sql).fetchall(), key=lambda r: r[:2])
            compare(name, source, results)
            actual_dax = native(name)
            compare(name, actual_dax, results)
            compare(name, source, [(p, s, *v) for (p,s),v in actual_dax.items()])
            if export:
                save(f"sql/check_{name}.sql", sql)
                path = ROOT / f"exports/{name}.csv"
                path.parent.mkdir(exist_ok=True)
                with path.open("w", encoding="utf8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(["period", "segment", *labels])
                    writer.writerows([[p,s,*[value(x) for x in v]] for p,s,*v in results])
            metrics = {m: {"label": title, "dax": dax[title], "type": measures[m]["type"],
                           "sql": measures[m]["sql"], "expanded": compile_metric(measures, m)}
                       for m, title in labels.items()}
            payload[name] = {
                "metrics": metrics, "n": len(rows),
                "cases": [[p, s, [value(x) for x in actual_dax[p,s]], [value(x) for x in a]]
                          for p,s,*a in results]
            }
    return payload


def totals(payload):
    return sum(len(x["cases"])*len(x["metrics"]) for x in payload.values())


if __name__ == "__main__":
    data = audit(True)
    for name, domain in data.items():
        print(name, domain["n"], "lignes", len(domain["cases"]), "périmètres", domain["cases"][0])
    print(totals(data), "comparaisons de valeurs, y compris les blancs attendus")
