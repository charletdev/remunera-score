#!/usr/bin/env python3
"""
Recalcule la table des prix par catégorie intégrée à index.html (bloc PRIX_CATEGORIES).

Pour chaque catégorie Open Food Facts du barème (et quelques sous-catégories courantes),
médiane des prix relevés en France sur 18 mois dans Open Prices, hors promotions :
  g / ml : prix au gramme / au millilitre (produits emballés dont on connaît la quantité)
  kg     : prix au kilo des produits vendus au poids (fruits, légumes, viande à la coupe)
  unite  : prix d'un emballage, quand on ne connaît pas le poids du produit
Une valeur n'est gardée qu'avec au moins 5 relevés.

Usage : python3 outils/prix_categories.py   (réécrit le bloc dans index.html)
"""
import datetime as dt
import json
import pathlib
import re
import statistics
import time
import urllib.parse
import urllib.request

RACINE = pathlib.Path(__file__).resolve().parent.parent
UA = "RemuneraScore/0.2 (outil de mise à jour des prix)"
API = "https://prices.openfoodfacts.org/api/v1/prices?product__categories_tags__contains={}&currency=EUR&order_by=-date&size=100&page={}"
EN_PLUS = ["en:salted-butters", "en:unsalted-butters", "en:half-salted-butter", "en:whole-milks", "en:skimmed-milks",
           "en:milks", "en:creams", "en:cheeses", "en:yogurts", "en:hams", "en:chicken-thighs", "en:veal-meat",
           "en:fresh-ground-steaks", "en:beef-steaks", "en:pastas", "en:breads", "en:apples", "en:bananas",
           "en:tomatoes", "en:carrots", "en:smoked-fishes"]


def tags_du_bareme(html):
    bloc = re.search(r"const BAREME = \[(.*?)\n\];", html, re.S).group(1)
    return list(dict.fromkeys(re.findall(r'"(en:[a-z0-9-]+)"', bloc)))


def releves(tag, pages=3):
    out = []
    for page in range(1, pages + 1):
        req = urllib.request.Request(API.format(urllib.parse.quote(tag), page), headers={"User-Agent": UA})
        for essai in range(3):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    items = json.load(r).get("items", [])
                break
            except Exception:
                time.sleep(5)
        else:
            break
        out += items
        if len(items) < 100:
            break
    return out


def mediane(v):
    return round(statistics.median(v), 6) if len(v) >= 5 else None


def stats(items):
    depuis = (dt.date.today() - dt.timedelta(days=548)).isoformat()
    g, ml, kg, unite = [], [], [], []
    for x in items:
        if x.get("price_is_discounted") or str(x.get("date", "")) < depuis:
            continue
        if not re.search("france", ((x.get("location") or {}).get("osm_address_country") or ""), re.I):
            continue
        prix, p = float(x["price"]), x.get("product") or {}
        if x.get("price_per") == "KILOGRAM":
            kg.append(prix)
            continue
        if x.get("price_per"):
            continue
        unite.append(prix)
        q, u = p.get("product_quantity"), str(p.get("product_quantity_unit") or "g").lower()
        if q and float(q) > 0:
            (g if u == "g" else ml if u == "ml" else []).append(prix / float(q))
    res = {k: v for k, v in {"g": mediane(g), "ml": mediane(ml), "kg": mediane(kg), "unite": mediane(unite)}.items() if v}
    if res:
        res["n"] = len(unite) + len(kg)
    return res


def main():
    page = RACINE / "index.html"
    html = page.read_text(encoding="utf-8")
    table = {}
    for tag in tags_du_bareme(html) + EN_PLUS:
        s = stats(releves(tag))
        print(f"{tag:32} {s}")
        if s:
            table[tag] = s
    bloc = ("// PRIX_CATEGORIES (généré par outils/prix_categories.py le " + dt.date.today().isoformat()
            + " à partir d'Open Prices, ne pas modifier à la main)\nconst PRIX_CATEGORIES="
            + json.dumps(table, separators=(",", ":")) + ";\n// FIN_PRIX_CATEGORIES")
    nouveau, n = re.subn(r"// PRIX_CATEGORIES.*?// FIN_PRIX_CATEGORIES", lambda m: bloc, html, flags=re.S)
    if not n:
        raise SystemExit("Bloc PRIX_CATEGORIES introuvable dans index.html")
    page.write_text(nouveau, encoding="utf-8")
    print(f"{len(table)} catégories écrites dans index.html")


if __name__ == "__main__":
    main()
