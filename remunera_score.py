#!/usr/bin/env python3
"""
Rémunéra-score estimé à partir d'un code-barres.

1. Interroge l'API produit d'Open Food Facts (categories_tags, labels_tags).
2. Cherche la ligne la plus précise du barème OFPM 2026.
3. Renvoie le coût de la matière première agricole en € par kg et, avec le poids du produit,
   le montant pour ce produit : le même quelle que soit la marque ou le prix payé.

Usage :
    python3 remunera_score.py 3017620422003
    python3 remunera_score.py --categories en:dairies,en:yogurts,en:plain-yogurts   (test hors ligne)

Uniquement la bibliothèque standard Python. Les chiffres sont des moyennes par filière
(Observatoire de la formation des prix et des marges, rapport 2026), pas des chiffres de marque.
"""

import argparse
import json
import sys
import urllib.error
import urllib.request

# Open Food Facts demande un User-Agent identifiant l'appli (nom/version + contact).
USER_AGENT = "RemuneraScore/0.1 (contact@exemple.fr)"
API_URL = "https://world.openfoodfacts.org/api/v2/product/{code}?fields=product_name,brands,categories_tags,labels_tags,product_quantity,product_quantity_unit"

# Barème : du plus précis au plus général. Le premier qui correspond l'emporte.
# "tags"    : catégories Open Food Facts exactes (suffisent à elles seules).
# "mots"    : morceaux de texte cherchés dans les catégories, pour rattraper les noms de tags
#             non vérifiés ou les variantes (ex. "en:plain-yoghurts").
# "famille" : catégorie qui doit aussi être présente pour qu'un mot-clé compte. Évite que
#             "beef" attrape les tomates cœur de bœuf, "butter" le beurre de cacahuète,
#             ou "yogurt" les desserts au soja.
# kg      : coût de la matière première agricole, en € par kg de produit (par litre pour le lait),
#           lu dans les graphiques « Composition du prix moyen annuel au détail » du rapport OFPM 2026.
#           C'est ce que l'industrie paie pour la matière agricole contenue dans 1 kg de produit :
#           le même montant quelle que soit la marque ou le prix en rayon.
# ttc     : prix moyen au détail en GMS, TTC, en € par kg, la même année.
# part    : part de la matière première dans le prix hors TVA (5,5 %), calculée = kg / (ttc / 1,055).
# kg = None : pas de chiffre au kilo utilisable, on passe à la ligne suivante.
LAIT = "en:dairies"
VIANDE = "en:meats-and-their-products"
MER = "en:seafood"
CEREALES = "en:cereals-and-their-products"
BAREME = [
    # --- Lait et produits laitiers (le bio est traité à part, voir plus bas) ---
    {"produit": "Beurre plaquette 250 g", "kg": 6.14, "ttc": 10.34, "annee": 2025, "source": "graphique 123", "tags": ["en:butters"], "mots": ["butter"], "famille": LAIT},
    {"produit": "Bûchette de chèvre", "kg": 7.33, "ttc": 11.34, "annee": 2025, "source": "graphique 163, lait français 6,25 + importé 0,80 + stocks 0,28", "tags": ["en:goat-cheeses"], "mots": ["goat-cheese", "goats-milk-cheese"], "famille": LAIT},
    {"produit": "Emmental", "kg": 4.43, "ttc": 9.12, "annee": 2025, "source": "graphique 118", "tags": ["en:emmentals"], "mots": ["emmental"], "famille": LAIT},
    {"produit": "Camembert", "kg": 2.97, "ttc": 8.74, "annee": 2025, "source": "graphique 120", "tags": ["en:camemberts"], "mots": ["camembert"], "famille": LAIT},
    {"produit": "Yaourt nature", "kg": 0.3, "ttc": 2.36, "annee": 2025, "source": "graphique 116", "tags": ["en:plain-yogurts"], "mots": ["plain-yogurt", "plain-yoghurt", "natural-yogurt"], "famille": LAIT},
    {"produit": "Lait UHT demi-écrémé", "kg": 0.31, "ttc": 1.11, "annee": 2025, "source": "graphique 114, € par litre ; lait payé 0,51 €/L au producteur", "tags": ["en:semi-skimmed-milks"], "mots": ["semi-skimmed-milk"], "famille": LAIT},
    # --- Viande porcine ---
    {"produit": "Jambon cuit", "kg": 4.4, "ttc": 13.6, "annee": 2025, "source": "graphique 42", "tags": ["en:cooked-hams", "en:white-hams"], "mots": ["cooked-ham", "white-ham"], "famille": VIANDE},
    {"produit": "Côte de porc", "kg": 2.81, "ttc": 7.03, "annee": 2025, "source": "graphique 38", "tags": ["en:pork-chops"], "mots": ["pork-chop"], "famille": VIANDE},
    {"produit": "Rôti de porc", "kg": 3.1, "ttc": 6.95, "annee": 2025, "source": "graphique 40", "tags": ["en:pork-roasts"], "mots": ["pork-roast"], "famille": VIANDE},
    {"produit": "Longe de porc (viande de porc par défaut)", "kg": 2.96, "ttc": 8.17, "annee": 2025, "source": "graphique 36", "tags": ["en:pork"], "mots": [], "famille": VIANDE},
    # --- Viande bovine et ovine ---
    {"produit": "Steak haché 15 % MG", "kg": 8.2, "ttc": 14.38, "annee": 2025, "source": "graphique 59", "tags": ["en:ground-beef"], "mots": ["ground-beef", "minced-beef", "beef-burger", "steak-hache", "boeuf-hache"], "famille": VIANDE},
    {"produit": "Panier viande de veau", "kg": 11.57, "ttc": 17.26, "annee": 2025, "source": "graphique 63", "tags": ["en:veal", "en:veal-meat"], "mots": ["veal"], "famille": VIANDE},
    {"produit": "Viande ovine fraîche", "kg": 12.42, "ttc": 18.92, "annee": 2025, "source": "graphique 84, France 6,09 + import 6,33", "tags": ["en:lamb-meat"], "mots": ["lamb", "mutton"], "famille": VIANDE},
    {"produit": "Panier viande de bœuf", "kg": 9.51, "ttc": 15.83, "annee": 2025, "source": "graphique 57", "tags": ["en:beef"], "mots": ["beef"], "famille": VIANDE},
    # --- Volaille ---
    {"produit": "Poulet entier Label Rouge", "kg": 2.9, "ttc": 6.56, "annee": 2025, "source": "graphique 100", "tags": ["en:whole-chickens"], "mots": ["whole-chicken"], "famille": VIANDE},
    {"produit": "Escalope / filet de poulet", "kg": 3.42, "ttc": 11.83, "annee": 2025, "source": "graphique 96", "tags": ["en:chicken-breasts"], "mots": ["chicken-breast", "chicken-fillet", "chicken-escalope"], "famille": VIANDE},
    {"produit": "Cuisse de poulet", "kg": 1.6, "ttc": 5.24, "annee": 2025, "source": "graphique 98", "tags": ["en:chicken-legs", "en:chicken-thighs"], "mots": ["chicken-leg", "chicken-thigh", "drumstick"], "famille": VIANDE},
    # --- Céréales ---
    {"produit": "Baguette", "kg": 0.24, "ttc": 4.05, "annee": 2025, "source": "graphique 171", "tags": ["en:baguettes"], "mots": ["baguette"], "famille": CEREALES},
    {"produit": "Pâtes sèches", "kg": 0.39, "ttc": 1.91, "annee": 2025, "source": "graphique 184", "tags": ["en:dry-pastas"], "mots": ["dry-pasta", "dried-pasta"], "famille": CEREALES},
    # --- Pêche et aquaculture ---
    {"produit": "Moule de bouchot", "kg": 2.43, "ttc": 4.67, "annee": 2024, "source": "graphique 251", "tags": ["en:mussels"], "mots": ["mussel"], "famille": MER},
    {"produit": "Saumon fumé (matière importée)", "kg": 15.81, "ttc": 39.57, "annee": 2025, "source": "graphique 244", "tags": ["en:smoked-salmons"], "mots": ["smoked-salmon"], "famille": MER},
    {"produit": "Truite portion", "kg": 5.4, "ttc": 12.5, "annee": 2024, "source": "graphique 247", "tags": ["en:trouts"], "mots": ["trout"], "famille": MER},
    {"produit": "Filet de lieu noir", "kg": 5.94, "ttc": 12.41, "annee": 2025, "source": "graphique 236, criée 0,71 + import 5,23", "tags": ["en:pollock-fillets"], "mots": ["pollock", "saithe", "coley"], "famille": MER},
    # --- Fruits, légumes, pomme de terre (catégories exactes seulement : "potato" apparaît
    #     dans en:cereals-and-potatoes, que porte tout le pain) ---
    {"produit": "Pomme de terre", "kg": None, "tags": ["en:potatoes"], "mots": [], "famille": None},
    {"produit": "Panier de 9 fruits (prix expédition)", "kg": 1.8, "ttc": 3.42, "annee": 2025, "source": "graphique 206, valeur à l'expédition", "tags": ["en:fresh-fruits"], "mots": [], "famille": None},
    {"produit": "Panier de 10 légumes (prix expédition)", "kg": 1.08, "ttc": 2.32, "annee": 2025, "source": "graphique 194, valeur à l'expédition", "tags": ["en:fresh-vegetables"], "mots": [], "famille": None},
    # --- Filets de sécurité par grande famille ---
    {"produit": "Panier 5 produits laitiers", "kg": None, "part": 0.374, "annee": 2025, "source": "graphique 125 (part du prix HT, pas de prix au kilo)", "tags": ["en:dairies"], "mots": [], "famille": None},
]

# Une catégorie qui contient un de ces mots n'est jamais rattachée par mot-clé.
EXCLUS = ("peanut", "nut-butter", "legume", "cocoa", "shea", "plant-based", "non-dairy", "dairy-substitute",
          "soy", "almond", "oat-", "rice-milk", "coconut", "vegan", "vegetarian", "substitute", "analogue",
          "broth", "stock", "flavour", "flavor", "crisps", "chips", "sauce", "soup", "meals", "pizza",
          "sandwich", "biscuit", "cake", "candies", "chocolate", "lettuce", "tomato")

# Produits transformés que l'OFPM ne suit pas : s'ils portent aussi une catégorie
# comme en:beef (cas réel : un fond de veau déshydraté), on ne doit pas leur donner le score de la viande.
# Pas "dessert", "spread" ni "beverage" : Open Food Facts range aussi les yaourts nature dans
# en:dairy-desserts et le beurre dans en:dairy-spreads. Pas "cooked-charcuterie" : le jambon cuit en fait partie.
HORS_PERIMETRE = ("broth", "stock", "sauce", "condiment", "meals", "snack", "canned",
                  "soup", "pizza", "sandwich", "biscuit", "confection", "dehydrated",
                  "baby-food", "compote",
                  # yaourts aux fruits, aromatisés, à boire : l'OFPM ne suit que le yaourt nature
                  "fruit-yogurt", "yogurt-with-fruit", "flavoured-yogurt", "yogurt-drink",
                  "fermented-milk-drink", "with-fruits",
                  # charcuterie autre que le jambon cuit, viandes cuites ou élaborées
                  "raw-cured", "dry-cured", "dried-ham", "sausage", "merguez", "salami", "rillette",
                  "-pate", "terrine", "meat-ball", "nugget", "breaded", "poultry-ham", "cooked-chicken",
                  "cooked-poultr", "roasted", "-rotis", "roast-slices",
                  # poisson fumé autre que le saumon (seul suivi par l'OFPM), pâtes fraîches, légumes préparés (râpés…)
                  "smoked-trout", "fresh-pasta", "gnocchi", "prepared-vegetables")

BIO_LAITIER = {"produit": "Panier bio lait + beurre", "part": 0.411}
# Lait bio payé 0,54 €/L au producteur contre 0,51 €/L en conventionnel (graphiques 114 et 136, 2025) :
# on applique ce rapport au coût de la matière première du lait et du beurre bio.
FACTEUR_BIO = round(0.54 / 0.51, 3)

TVA = 0.055
for _l in BAREME:
    if _l.get("kg") is not None:
        _l["part"] = round(_l["kg"] / (_l["ttc"] / (1 + TVA)), 3)
    _l.setdefault("part", None)
DEFAUT = {"produit": "Défaut : moyenne des produits OFPM", "part": 0.44}

# Le chiffre bio de l'OFPM porte sur le lait et le beurre : on ne l'applique qu'à ces lignes.
FAMILLE_BIO = {"Beurre plaquette 250 g", "Lait UHT demi-écrémé"}


def score(part):
    """Seuils choisis pour ce prototype (pas une norme officielle)."""
    if part is None:
        return "?"
    if part >= 0.60:
        return "A"
    if part >= 0.45:
        return "B"
    if part >= 0.30:
        return "C"
    if part >= 0.15:
        return "D"
    return "E"


def trouver_ligne(categories, labels=()):
    """Renvoie (ligne du barème, comment elle a été trouvée)."""
    # Open Food Facts garde parfois le texte saisi tel quel ("en:Ground beef") : on normalise.
    categories = [c.lower().replace(" ", "-") for c in categories]
    if any(h in c for h in HORS_PERIMETRE for c in categories):
        return DEFAUT, "produit transformé hors des filières suivies"
    est_bio = any(l.lower() in ("en:organic", "fr:ab-agriculture-biologique", "en:eu-organic") for l in labels)

    sans_chiffre = None
    for ligne in BAREME:
        trouve = None
        if any(t in categories for t in ligne["tags"]):
            trouve = "catégorie exacte"
        elif (ligne["famille"] is None or ligne["famille"] in categories) and any(
                m in c and not any(x in c for x in EXCLUS) for m in ligne["mots"] for c in categories):
            trouve = "mot-clé dans les catégories"
        if not trouve:
            continue
        if ligne["part"] is None:
            # Produit reconnu mais pas de chiffre publié : on continue vers une ligne plus générale.
            sans_chiffre = sans_chiffre or ligne["produit"]
            continue
        if est_bio and ligne["produit"] in FAMILLE_BIO:
            bio = dict(ligne, produit=ligne["produit"] + " (bio)", kg=round(ligne["kg"] * FACTEUR_BIO, 2),
                       part=BIO_LAITIER["part"])
            return bio, "lait ou beurre bio"
        return ligne, trouve

    if sans_chiffre:
        return DEFAUT, f"reconnu ({sans_chiffre}) mais l'OFPM ne publie pas de chiffre"
    return DEFAUT, "aucune catégorie reconnue"


def recuperer_produit(code):
    req = urllib.request.Request(API_URL.format(code=code), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as rep:
        data = json.load(rep)
    if data.get("status") != 1:
        raise LookupError(f"Produit {code} introuvable sur Open Food Facts")
    return data["product"]


def montant_producteur(ligne, quantite=None, unite="g"):
    """€ de matière première agricole pour ce produit : € par kg × poids. Indépendant du prix payé."""
    if ligne.get("kg") is None or not quantite or unite not in ("g", "ml"):
        return None
    return round(ligne["kg"] * quantite / 1000, 2)


def evaluer(categories, labels=(), nom=None, code=None, quantite=None, unite="g"):
    ligne, comment = trouver_ligne(categories, labels)
    if ligne is DEFAUT:
        # Produit hors des filières suivies (soda, chips, plat préparé...) : pas de score.
        return {
            "code": code,
            "nom": nom,
            "reference_ofpm": None,
            "part_producteur": None,
            "score": "?",
            "correspondance": comment,
            "moyenne_ofpm_pour_info": DEFAUT["part"],
            "avertissement": "Produit hors des filières suivies par l'OFPM : pas d'estimation possible.",
        }
    return {
        "code": code,
        "nom": nom,
        "reference_ofpm": ligne["produit"],
        "matiere_premiere_eur_par_kg": ligne.get("kg"),
        "montant_producteur_eur": montant_producteur(ligne, quantite, unite),
        "part_producteur": ligne["part"],
        "score": score(ligne["part"]),
        "correspondance": comment,
        "source": f"OFPM, rapport 2026, {ligne.get('source', '')} ({ligne.get('annee', '')})",
        "avertissement": ("Coût moyen de la matière première agricole pour ce type de produit (OFPM 2026) : "
                          "le même quelle que soit la marque ou le prix payé."),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("code", nargs="?", help="code-barres EAN")
    p.add_argument("--categories", help="test hors ligne : catégories séparées par des virgules")
    p.add_argument("--labels", default="", help="test hors ligne : labels séparés par des virgules")
    p.add_argument("--quantite", type=float, help="test hors ligne : poids du produit en g (ou volume en ml)")
    args = p.parse_args()

    if args.categories:
        res = evaluer(args.categories.split(","), [l for l in args.labels.split(",") if l], quantite=args.quantite)
    elif args.code:
        try:
            prod = recuperer_produit(args.code)
        except (urllib.error.URLError, LookupError) as e:
            sys.exit(f"Erreur : {e}")
        nom = " – ".join(x for x in (prod.get("product_name"), prod.get("brands")) if x) or None
        try:
            q = float(prod.get("product_quantity") or 0) or None
        except ValueError:
            q = None
        res = evaluer(prod.get("categories_tags", []), prod.get("labels_tags", []), nom, args.code,
                      quantite=q, unite=str(prod.get("product_quantity_unit") or "g").lower())
    else:
        p.error("donne un code-barres ou --categories")

    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
