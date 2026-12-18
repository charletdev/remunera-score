#!/usr/bin/env python3
"""
Rémunéra-score estimé à partir d'un code-barres.

1. Interroge l'API produit d'Open Food Facts (categories_tags, labels_tags).
2. Cherche la ligne la plus précise du barème OFPM 2026 (part producteur par filière).
3. Renvoie la part estimée et un score A à E.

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
API_URL = "https://world.openfoodfacts.org/api/v2/product/{code}?fields=product_name,brands,categories_tags,labels_tags"

# Barème : du plus précis au plus général. Le premier qui correspond l'emporte.
# "tags"    : catégories Open Food Facts exactes (suffisent à elles seules).
# "mots"    : morceaux de texte cherchés dans les catégories, pour rattraper les noms de tags
#             non vérifiés ou les variantes (ex. "en:plain-yoghurts").
# "famille" : catégorie qui doit aussi être présente pour qu'un mot-clé compte. Évite que
#             "beef" attrape les tomates cœur de bœuf, "butter" le beurre de cacahuète,
#             ou "yogurt" les desserts au soja.
# part = None : chiffre non publié par l'OFPM, on passe à la ligne suivante.
LAIT = "en:dairies"
VIANDE = "en:meats-and-their-products"
MER = "en:seafood"
CEREALES = "en:cereals-and-their-products"
BAREME = [
    # --- Lait et produits laitiers (le bio est traité à part, voir plus bas) ---
    {"produit": "Beurre plaquette 250 g", "part": 0.626, "tags": ["en:butters"], "mots": ["butter"], "famille": LAIT},
    {"produit": "Bûchette de chèvre", "part": 0.581, "tags": ["en:goat-cheeses"], "mots": ["goat-cheese", "goats-milk-cheese"], "famille": LAIT},
    {"produit": "Emmental", "part": 0.512, "tags": ["en:emmentals"], "mots": ["emmental"], "famille": LAIT},
    {"produit": "Camembert", "part": None, "tags": ["en:camemberts"], "mots": ["camembert"], "famille": LAIT},
    {"produit": "Yaourt nature", "part": 0.133, "tags": ["en:plain-yogurts"], "mots": ["plain-yogurt", "plain-yoghurt", "natural-yogurt"], "famille": LAIT},
    {"produit": "Lait UHT demi-écrémé", "part": 0.489, "tags": ["en:semi-skimmed-milks"], "mots": ["semi-skimmed-milk"], "famille": LAIT},
    # --- Viande porcine ---
    {"produit": "Jambon cuit", "part": 0.169, "tags": ["en:cooked-hams", "en:white-hams"], "mots": ["cooked-ham", "white-ham"], "famille": VIANDE},
    {"produit": "Côte de porc", "part": 0.421, "tags": ["en:pork-chops"], "mots": ["pork-chop"], "famille": VIANDE},
    {"produit": "Rôti de porc", "part": None, "tags": ["en:pork-roasts"], "mots": ["pork-roast"], "famille": VIANDE},
    {"produit": "Longe de porc (viande de porc par défaut)", "part": 0.493, "tags": ["en:pork"], "mots": [], "famille": VIANDE},
    # --- Viande bovine et ovine ---
    {"produit": "Steak haché 15 % MG", "part": 0.602, "tags": ["en:ground-beef"], "mots": ["ground-beef", "minced-beef", "beef-burger", "steak-hache", "boeuf-hache"], "famille": VIANDE},
    {"produit": "Panier viande de veau", "part": 0.707, "tags": ["en:veal", "en:veal-meat"], "mots": ["veal"], "famille": VIANDE},
    {"produit": "Viande ovine fraîche", "part": 0.340, "tags": ["en:lamb-meat"], "mots": ["lamb", "mutton"], "famille": VIANDE},
    {"produit": "Panier viande de bœuf", "part": 0.634, "tags": ["en:beef"], "mots": ["beef"], "famille": VIANDE},
    # --- Volaille ---
    {"produit": "Poulet entier Label Rouge", "part": 0.466, "tags": ["en:whole-chickens"], "mots": ["whole-chicken"], "famille": VIANDE},
    {"produit": "Escalope / filet de poulet", "part": 0.396, "tags": ["en:chicken-breasts"], "mots": ["chicken-breast", "chicken-fillet", "chicken-escalope"], "famille": VIANDE},
    {"produit": "Cuisse de poulet", "part": 0.364, "tags": ["en:chicken-legs", "en:chicken-thighs"], "mots": ["chicken-leg", "chicken-thigh", "drumstick"], "famille": VIANDE},
    # --- Céréales ---
    {"produit": "Baguette", "part": 0.06, "tags": ["en:baguettes"], "mots": ["baguette"], "famille": CEREALES},
    {"produit": "Pâtes sèches", "part": 0.22, "tags": ["en:dry-pastas"], "mots": ["dry-pasta", "dried-pasta"], "famille": CEREALES},
    # --- Pêche et aquaculture ---
    {"produit": "Moule de bouchot", "part": 0.55, "tags": ["en:mussels"], "mots": ["mussel"], "famille": MER},
    {"produit": "Saumon fumé (matière importée)", "part": 0.41, "tags": ["en:smoked-salmons"], "mots": ["smoked-salmon"], "famille": MER},
    {"produit": "Truite portion", "part": 0.45, "tags": ["en:trouts"], "mots": ["trout"], "famille": MER},
    {"produit": "Filet de lieu noir", "part": None, "tags": ["en:pollock-fillets"], "mots": ["pollock", "saithe", "coley"], "famille": MER},
    # --- Fruits, légumes, pomme de terre (catégories exactes seulement : "potato" apparaît
    #     dans en:cereals-and-potatoes, que porte tout le pain) ---
    {"produit": "Pomme de terre", "part": None, "tags": ["en:potatoes"], "mots": [], "famille": None},
    {"produit": "Panier de 9 fruits (prix expédition)", "part": 0.50, "tags": ["en:fresh-fruits"], "mots": [], "famille": None},
    {"produit": "Panier de 10 légumes (prix expédition)", "part": 0.50, "tags": ["en:fresh-vegetables"], "mots": [], "famille": None},
    # --- Filets de sécurité par grande famille ---
    {"produit": "Panier 5 produits laitiers", "part": 0.374, "tags": ["en:dairies"], "mots": [], "famille": None},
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
            return BIO_LAITIER, "lait ou beurre bio"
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


def evaluer(categories, labels=(), nom=None, code=None):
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
        "part_producteur": ligne["part"],
        "score": score(ligne["part"]),
        "correspondance": comment,
        "avertissement": "Estimation par filière (OFPM 2026), pas le chiffre réel de cette marque.",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("code", nargs="?", help="code-barres EAN")
    p.add_argument("--categories", help="test hors ligne : catégories séparées par des virgules")
    p.add_argument("--labels", default="", help="test hors ligne : labels séparés par des virgules")
    args = p.parse_args()

    if args.categories:
        res = evaluer(args.categories.split(","), [l for l in args.labels.split(",") if l])
    elif args.code:
        try:
            prod = recuperer_produit(args.code)
        except (urllib.error.URLError, LookupError) as e:
            sys.exit(f"Erreur : {e}")
        nom = " – ".join(x for x in (prod.get("product_name"), prod.get("brands")) if x) or None
        res = evaluer(prod.get("categories_tags", []), prod.get("labels_tags", []), nom, args.code)
    else:
        p.error("donne un code-barres ou --categories")

    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
