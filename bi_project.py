"""Méridien — produire la source Power BI des deux rapports de référence."""
import base64
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
import zlib

ROOT = Path(__file__).resolve().parent
POWER = ROOT / "powerbi"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
WHOLE = "#,0"
GBP = '#,0.00" £";-#,0.00" £";0.00" £"'
RATE = "0.00%"
INDEX = "#,0.00"
INK, TEAL, BRONZE = "#19292B", "#0A615E", "#925D25"
CREAM, LINEN, GOLD = "#F5F0E7", "#FFFEFA", "#DBB576"
WEB = {"day": "dateTime", "country": "string", "doc_id": "int64", "kind": "string",
       "amount_pence": "int64", "units": "int64", "lines": "int64"}
RETAIL = {"month": "dateTime", "sector": "string", "index10": "int64"}
M_TYPES = {"string": "type text", "dateTime": "type date", "int64": "Int64.Type"}


# Les montants des avoirs sont déjà positifs. Le changement de signe intervient au net.
WEB_MEASURES = [
    ("Brut ventes GBP", """DIVIDE(
    SUMX('Web', IF('Web'[kind] = "sale", 'Web'[amount_pence], 0)),
    100
)""", GBP),
    ("Avoirs GBP", """DIVIDE(
    SUMX('Web', IF('Web'[kind] = "credit", 'Web'[amount_pence], 0)),
    100
)""", GBP),
    ("Net GBP", "[Brut ventes GBP] - [Avoirs GBP]", GBP),
    ("Commandes", """SUMX('Web', IF('Web'[kind] = "sale", 1, 0))""", WHOLE),
    ("Panier moyen brut GBP", "DIVIDE([Brut ventes GBP], [Commandes])", GBP),
    ("Taux d’avoirs", "DIVIDE([Avoirs GBP], [Brut ventes GBP])", RATE),
]

# Reconstituer uniquement les couples branche / mois demandés, même non consécutifs.
RETAIL_MEASURES = [
    ("Indice moyen", """IF(
    HASONEVALUE('Retail'[sector]),
    DIVIDE(AVERAGE('Retail'[index10]), 10),
    BLANK()
)""", INDEX),
    ("Indice période N-1", """VAR BrancheChoisie = SELECTEDVALUE('Retail'[sector])
VAR MoisCourants = VALUES('Retail'[month])
VAR MoisAnterieurs =
    SELECTCOLUMNS(MoisCourants, "MoisN1", EDATE('Retail'[month], -12))
VAR Comparables =
    FILTER(
        ALL('Retail'),
        'Retail'[sector] = BrancheChoisie && 'Retail'[month] IN MoisAnterieurs
    )
RETURN
    IF(
        HASONEVALUE('Retail'[sector]) &&
        COUNTROWS(MoisCourants) > 0 &&
        COUNTROWS(Comparables) = COUNTROWS(MoisCourants),
        DIVIDE(AVERAGEX(Comparables, 'Retail'[index10]), 10),
        BLANK()
    )""", INDEX),
    ("Variation relative N-1", """VAR ReferenceN1 = [Indice période N-1]
RETURN
    IF(
        ISBLANK(ReferenceN1),
        BLANK(),
        DIVIDE([Indice moyen] - ReferenceN1, ReferenceN1)
    )""", RATE),
]


def uid(key):
    return str(uuid5(NAMESPACE_URL, "urn:meridien:" + key))


def code(key):
    return hashlib.sha256(key.encode()).hexdigest()[:20]


def dump(path, payload, schema=None):
    if schema:
        payload = {"$schema": SCHEMA + schema + "/schema.json", **payload}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def read_csv(folder, name, headers):
    with (folder / name).open(encoding="utf-8-sig", newline="") as fp:
        reader = csv.DictReader(fp)
        if reader.fieldnames != headers:
            raise ValueError(f"{name} · colonnes inattendues")
        return list(reader)


def embedded(rows, columns):
    """Embarquer des lignes de valeurs et les typer en Power Query sans chemin machine."""
    raw = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    compressed = base64.b64encode(zlib.compress(raw, 9)[2:-4]).decode("ascii")
    # Les morceaux sont des multiples de quatre caractères Base64.
    chunks = [compressed[i:i + 16000] for i in range(0, len(compressed), 16000)]
    payload = ",\n".join(f'    Binary.FromText("{s}", BinaryEncoding.Base64)' for s in chunks)
    names = ", ".join(f'"{name}"' for name in columns)
    casts = ", ".join('{"' + name + '", ' + M_TYPES[kind] + '}' for name, kind in columns.items())
    return [
        "let", "  Blocs = Binary.Combine({", *payload.splitlines(), "  }),",
        "  Donnees = Json.Document(Binary.Decompress(Blocs, Compression.Deflate)),",
        "  Lignes = Table.FromRows(Donnees, {" + names + "}),",
        '  Types = Table.TransformColumnTypes(Lignes, {' + casts + '}, "en-US")',
        "in", "  Types",
    ]


def add_model(project, folder):
    for name, columns, dimension, alias, measures in [
        ("Web", WEB, "country", "Pays", WEB_MEASURES),
        ("Retail", RETAIL, "sector", "Branche", RETAIL_MEASURES),
    ]:
        rows = read_csv(folder, name.lower() + ".csv", list(columns))
        unique = set()
        values = []
        when = next(iter(columns))
        for row in rows:
            parsed = date.fromisoformat(row[when])
            key = row["doc_id"] if name == "Web" else (row["sector"], row["month"])
            if key in unique or not row[dimension]:
                raise ValueError(f"{name} · clé en double ou dimension absente")
            unique.add(key)
            if name == "Web" and (row["kind"] not in ("credit", "sale") or int(row["amount_pence"]) < 0):
                raise ValueError("Web · vérifier le type et le signe du document")
            if name == "Retail" and parsed.day != 1:
                raise ValueError("Retail · les dates attendues sont en début de mois")
            values.append([int(row[col]) if dtype == "int64" else row[col] for col, dtype in columns.items()])
        if not rows:
            raise ValueError(f"{name} · source vide")
        # La colonne de période trie chronologiquement les deux millésimes web.
        source = embedded(values, columns)[:-2]
        source[-1] += ","
        source.extend([
            f'  Annee = Table.AddColumn(Types, "Année", each Date.ToText([{when}], "yyyy", "fr-FR"), type text),',
            f'  Mois = Table.AddColumn(Annee, "Mois", each Date.ToText([{when}], "MM · MMMM", "fr-FR"), type text),',
            f'  Periode = Table.AddColumn(Mois, "Période", each Date.ToText([{when}], "yyyy-MM", "fr-FR"), type text),',
            f'  Dimension = Table.DuplicateColumn(Periode, "{dimension}", "{alias}", type text)',
            "in", "  Dimension",
        ])
        extras = {"Année": "string", "Mois": "string", "Période": "string", alias: "string"}
        project.table(name, columns | extras, source, measures)


def literal(value):
    return {"expr": {"Literal": {"Value": value}}}


def color(value):
    return {"solid": {"color": literal("'" + value + "'")}}


def props(**kwargs):
    return [{"properties": kwargs}]


def background(tint):
    return props(show=literal("true"), color=color(tint), transparency=literal("0D"))


class Project:
    """Sérialisation des définitions .pbip, Tabular et PBIR."""

    def __init__(self, path):
        self.path = path
        self.report = path / "Meridien.Report"
        self.model = path / "Meridien.SemanticModel"
        self.tables, self.relations, self.pages = [], [], []
        self.refs = {}

    def table(self, name, columns, expression, measures=()):
        cols, calc = [], []
        for field, kind in columns.items():
            cols.append(dict(name=field, dataType=kind, sourceColumn=field,
                             summarizeBy="none", lineageTag=uid(name + "." + field)))
            if kind == "dateTime":
                cols[-1].update(formatString="yyyy-MM-dd")
            self.refs[name + "." + field] = "Column"
        for field, formula, mask in measures:
            calc.append(dict(name=field, expression=formula, formatString=mask,
                             lineageTag=uid(name + "." + field)))
            self.refs[name + "." + field] = "Measure"
        partition = dict(name=name, mode="import", source=dict(type="m", expression=expression))
        table = dict(name=name, lineageTag=uid(name), columns=cols, partitions=[partition],
                     annotations=[dict(name="PBI_ResultType", value="Table")])
        if calc:
            table["measures"] = calc
        self.tables.append(table)

    def projection(self, ref):
        table, field = ref.split(".", 1)
        source = dict(Expression=dict(SourceRef=dict(Entity=table)), Property=field)
        return dict(field={self.refs[ref]: source}, queryRef=ref, nativeQueryRef=field)

    def visual(self, kind, pos, title="", fields=None, sort=(), text="", size=16, tint=INK, widths=(), selected=None,
               font="Segoe UI Semibold", fontcolor=LINEN, align="left"):
        self.counter += 1
        identifier = code(self.page_id + ":" + str(self.counter))
        x, y, w, h = pos
        position = dict(x=x, y=y, width=w, height=h, z=self.counter * 1000, tabOrder=self.counter * 1000)
        box = dict(background=background(LINEN))
        obj = {}
        visual = dict(visualType=kind, visualContainerObjects=box)
        if title:
            box["title"] = props(show=literal("true"), text=literal("'" + title.replace("'", "''") + "'"),
                                 fontColor=color(INK), fontSize=literal("13D"))
        if fields:
            roles = {k: dict(projections=[self.projection(ref) for ref in values]) for k, values in fields.items()}
            if "Category" in roles:
                roles["Category"]["projections"][0]["active"] = True
            visual["query"] = dict(queryState=roles)
            if sort:
                order = [dict(field=self.projection(ref)["field"], direction=direction)
                         for ref, direction in sort]
                visual["query"]["sortDefinition"] = dict(sort=order)
        if kind == "textbox":
            box["background"] = background(tint)
            style = dict(fontFamily=font, fontSize=f"{size}px", color=fontcolor)
            paragraph = dict(textRuns=[dict(value=text, textStyle=style)], horizontalTextAlignment=align)
            obj["general"] = props(paragraphs=[paragraph])
        elif kind == "slicer":
            obj.update(data=props(mode=literal("'Dropdown'")), header=props(show=literal("true")))
            if selected:
                entity, field = fields["Values"][0].split(".", 1)
                column = dict(Column=dict(Expression=dict(SourceRef=dict(Source="t")), Property=field))
                clause = dict(In=dict(Expressions=[column], Values=[[dict(Literal=dict(Value="'" + selected + "'"))]]))
                query = dict(Version=2, From=[dict(Name="t", Entity=entity, Type=0)], Where=[dict(Condition=clause)])
                obj["general"] = props(filter=dict(filter=query))
        elif kind == "cardVisual":
            for key, font, shade in [("value", "20D", tint), ("label", "11D", INK)]:
                obj[key] = [dict(properties=dict(fontSize=literal(font), fontColor=color(shade)),
                                 selector=dict(id="default"))]
        elif kind == "tableEx":
            obj.update(columnHeaders=props(fontColor=color("#FFFFFF"), backColor=color(INK),
                                           fontSize=literal("11D")),
                       values=props(fontSize=literal("11D"), wordWrap=literal("true")),
                       grid=props(rowPadding=literal("4D")))
            if widths:
                obj["columnHeaders"][0]["properties"]["autoSizeColumnWidth"] = literal("false")
                obj["columnWidth"] = [
                    dict(properties=dict(value=literal(f"{width}D")), selector=dict(metadata=ref))
                    for ref, width in zip(fields["Values"], widths, strict=True)
                ]
        elif kind.endswith("Chart"):
            obj.update(categoryAxis=props(showAxisTitle=literal("false")),
                       valueAxis=props(showAxisTitle=literal("false")))
            if len(fields["Y"]) == 1:
                obj["dataPoint"] = props(defaultColor=color(tint))
            else:
                obj["dataPoint"] = [
                    dict(properties=dict(fill=color(shade)), selector=dict(metadata=ref))
                    for ref, shade in zip(fields["Y"], [TEAL, BRONZE], strict=True)
                ]
        if obj:
            visual["objects"] = obj
        dump(self.folder / "visuals" / identifier / "visual.json",
             dict(name=identifier, position=position, visual=visual),
             "item/report/definition/visualContainer/2.9.0")

    def page(self, name, title, note):
        self.counter = 0
        self.page_id = code("Meridien:" + name)
        self.pages.append(self.page_id)
        self.folder = self.report / "definition" / "pages" / self.page_id
        bg = props(color=color(CREAM), transparency=literal("0D"))
        dump(self.folder / "page.json", dict(name=self.page_id, displayName=name, displayOption="FitToPage",
             height=948, width=1560, objects=dict(background=bg)), "item/report/definition/page/2.1.0")
        self.visual("textbox", (20, 18, 264, 70), text="MÉRIDIEN", size=35, font="Georgia",
                    fontcolor=GOLD, align="center")
        self.visual("textbox", (284, 18, 850, 70), text=title, size=32, font="Georgia")
        self.visual("textbox", (1134, 18, 406, 70), text=note, size=20, tint=TEAL,
                    fontcolor=CREAM, align="center")

    def filters(self, entity, caption, year=None, sector=None):
        def slicer(x, width, field, selected=None):
            self.visual("slicer", (x, 102, width, 78), fields={"Values": [entity + "." + field]}, selected=selected)
        slicer(20, 165, "Année", year)
        slicer(197, 250, "Mois")
        slicer(459, 388, "Pays" if entity == "Web" else "Branche", sector)
        self.visual("textbox", (859, 102, 681, 78), text=caption, size=17,
                    tint="#EAE0CF", fontcolor=INK, font="Segoe UI")

    def cards(self, metrics):
        span = 1532 // len(metrics)
        for i, (metric, tint) in enumerate(metrics):
            self.visual("cardVisual", (20 + i * span, 194, span - 12, 108),
                        fields={"Data": [metric]}, tint=tint)

    def save(self):
        dump(self.path / "Meridien.pbip",
             dict(version="1.0", artifacts=[dict(report=dict(path=self.report.name))],
                  settings=dict(enableAutoRecovery=True)), "pbip/pbipProperties/1.0.0")
        for folder, kind in [(self.report, "Report"), (self.model, "SemanticModel")]:
            dump(folder / ".platform", dict(metadata=dict(type=kind, displayName="Méridien"),
                 config=dict(version="2.0", logicalId=uid(folder.name))), "gitIntegration/platformProperties/2.0.0")
        dump(self.model / "definition.pbism", dict(version="1.0", settings={}),
             "item/semanticModel/definitionProperties/1.0.0")
        model = dict(culture="fr-FR", sourceQueryCulture="fr-FR", defaultPowerBIDataSourceVersion="powerBI_V3",
                     tables=self.tables, relationships=self.relations,
                     annotations=[dict(name="PBI_QueryOrder", value=json.dumps([t["name"] for t in self.tables])),
                                  dict(name="__PBI_TimeIntelligenceEnabled", value="0")])
        dump(self.model / "model.bim", dict(name="Meridien", compatibilityLevel=1600, model=model))
        dump(self.report / "definition.pbir",
             dict(version="4.0", datasetReference=dict(byPath=dict(path="../" + self.model.name))),
             "item/report/definitionProperties/2.0.0")
        base = self.report / "definition"
        dump(base / "report.json", dict(themeCollection={}, settings=dict(useEnhancedTooltips=True,
             useStylableVisualContainerHeader=True, defaultDrillFilterOtherVisuals=True)),
             "item/report/definition/report/3.3.0")
        dump(base / "version.json", {"version": "2.0.0"}, "item/report/definition/versionMetadata/1.0.0")
        dump(base / "pages" / "pages.json", dict(pageOrder=self.pages, activePageName=self.pages[0]),
             "item/report/definition/pagesMetadata/1.1.0")


def add_pages(p):
    p.page("01 · Ventes web", "01   /   Ventes web et avoirs", "UCI    ·    Déc. 2010 – nov. 2011")
    p.filters("Web", "Les avoirs sont présentés en positif puis déduits des ventes. "
              "Le panier brut porte sur les commandes de vente, en livres sterling.")
    p.cards([("Web.Brut ventes GBP", INK), ("Web.Avoirs GBP", BRONZE), ("Web.Net GBP", TEAL),
             ("Web.Commandes", INK), ("Web.Panier moyen brut GBP", TEAL), ("Web.Taux d’avoirs", BRONZE)])
    p.visual("clusteredColumnChart", (20, 316, 841, 226), "Ventes nettes par mois    /    GBP",
             {"Category": ["Web.Période"], "Y": ["Web.Net GBP"]},
             [("Web.Période", "Ascending")], tint=TEAL)
    p.visual("tableEx", (873, 316, 667, 226), "Marchés    /    Ventes nettes décroissantes",
             {"Values": ["Web.Pays", "Web.Net GBP", "Web.Commandes", "Web.Taux d’avoirs"]},
             [("Web.Net GBP", "Descending")], widths=(189, 170, 127, 141))
    p.visual("tableEx", (20, 556, 1520, 372), "Détail mensuel    /    Les ratios sont recalculés sur la sélection",
             {"Values": ["Web.Période"] + ["Web." + m[0] for m in WEB_MEASURES]},
             [("Web.Période", "Ascending")], widths=(142, 223, 201, 218, 172, 300, 225))

    p.page("02 · Commerce suisse", "02   /   Commerce de détail en Suisse", "OFS    ·    Base 2021 = 100")
    p.filters("Retail", "Indice nominal brut. Sélectionner une seule branche pour les cartes et graphiques. "
              "La comparaison exige les mêmes mois un an plus tôt.", "2025", "Vêtements et chaussures")
    p.cards([("Retail.Indice moyen", TEAL), ("Retail.Indice période N-1", BRONZE),
             ("Retail.Variation relative N-1", INK)])
    p.visual("lineChart", (20, 316, 851, 226), "Indice mensuel    /    Période et année précédente",
             {"Category": ["Retail.Période"], "Y": ["Retail.Indice moyen", "Retail.Indice période N-1"]},
             [("Retail.Période", "Ascending")])
    p.visual("clusteredColumnChart", (883, 316, 657, 226), "Variation par rapport au même mois de N-1",
             {"Category": ["Retail.Période"], "Y": ["Retail.Variation relative N-1"]},
             [("Retail.Période", "Ascending")], tint=BRONZE)
    p.visual("tableEx", (20, 556, 1520, 372), "Détail par branche et par mois    /    Aucune moyenne entre branches",
             {"Values": ["Retail.Branche", "Retail.Période"] + ["Retail." + m[0] for m in RETAIL_MEASURES]},
             [("Retail.Branche", "Ascending"), ("Retail.Période", "Ascending")],
             widths=(455, 181, 249, 288, 308))


def build(data=ROOT / "data", path=POWER):
    p = Project(path)
    add_model(p, data)
    add_pages(p)
    p.save()
    return p


if __name__ == "__main__":
    project = build()
    print(f"Meridien.pbip · {len(project.tables)} tables, {sum(len(t['measures']) for t in project.tables)} mesures, {len(project.pages)} pages")
