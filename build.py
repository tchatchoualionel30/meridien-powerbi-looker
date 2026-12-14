"""Créer la démo autonome à partir des périmètres réellement contrôlés."""
import json
from parity import MAP, audit, totals, read, save


def render(data):
    page = read("ui/index.html")
    page = page.replace("/*CSS*/", read("ui/style.css")).replace("/*JS*/", read("ui/site.js"))
    return page.replace("/*PAYLOAD*/", json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c"))


def publish():
    data = audit(export=True)
    save("docs/index.html", render(data))
    print(sum(len(domain['cases']) for domain in data.values()), "périmètres", totals(data), "comparaisons")


if __name__ == "__main__":
    publish()
