"""Cas tirés de vrais produits Open Food Facts (décembre 2026) qui étaient mal classés.

Lancer : python3 -m unittest discover tests
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from remunera_score import evaluer  # noqa: E402

CAS = [
    # (description, catégories, labels, référence attendue ou None)
    ("beurre doux", "en:dairies,en:spreads,en:fats,en:dairy-spreads,en:milkfat,en:butters", "", "Beurre plaquette 250 g"),
    ("beurre de cacahuète", "en:plant-based-foods,en:spreads,en:legume-butters,en:peanut-butters", "", None),
    ("beurre de cacahuète bio", "en:plant-based-foods,en:legume-butters,en:nut-butters,en:peanut-butters", "en:organic", None),
    ("yaourt nature", "en:dairies,en:dairy-desserts,en:yogurts,en:plain-yogurts", "", "Yaourt nature"),
    ("yaourt aux fruits bio", "en:dairies,en:dairy-desserts,en:yogurts,en:fruit-yogurts", "en:organic", None),
    ("yaourt à boire", "en:beverages,en:dairies,en:yogurts,en:yogurt-drinks", "", None),
    ("yaourt soja", "en:plant-based-foods-and-beverages,en:dairy-substitutes,en:non-dairy-yogurts,en:soy-milk-yogurts", "", None),
    ("lait demi-écrémé bio", "en:dairies,en:milks,en:semi-skimmed-milks", "en:organic", "Lait UHT demi-écrémé (bio)"),
    ("jambon cuit", "en:meats-and-their-products,en:cooked-charcuterie,en:hams,en:white-hams", "", "Jambon cuit"),
    ("jambon serrano", "en:meats-and-their-products,en:prepared-meats,en:hams,en:raw-cured-meats,en:dried-hams", "", None),
    ("saucisses Knacki", "en:meats-and-their-products,en:pork-and-its-products,en:sausages,en:pork-sausages", "", None),
    ("steak haché saisi à la main", "en:meats-and-their-products,en:beef,en:Ground beef", "", "Steak haché 15 % MG"),
    ("filet de poulet rôti tranché", "en:meats-and-their-products,en:poultry-hams,en:chicken-breasts,en:cooked-chicken-breast-slices", "", None),
    ("rôti de porc cuit tranché", "en:meats-and-their-products,en:cooked-charcuterie,en:pork,en:cooked-pork-roast-slices,en:pork-roasts", "", None),
    ("pain de mie", "en:plant-based-foods,en:cereals-and-potatoes,en:cereals-and-their-products,en:breads,en:sliced-breads", "", None),
    ("spaghetti", "en:cereals-and-potatoes,en:cereals-and-their-products,en:pastas,en:dry-pastas", "", "Pâtes sèches"),
    ("gnocchi", "en:cereals-and-their-products,en:pastas,en:fresh-pasta,en:gnocchi", "", None),
    ("truite fumée", "en:seafood,en:fishes,en:smoked-fishes,en:trouts,en:smoked-trouts", "", None),
    ("mâche", "en:plant-based-foods,en:vegetables,en:fresh-vegetables,en:corn-salad", "", "Panier de 10 légumes (prix expédition)"),
    ("carottes râpées", "en:vegetables,en:prepared-vegetables,en:fresh-vegetables,en:grated-carrots", "", None),
]


class TestMontant(unittest.TestCase):
    def test_beurre_250g(self):
        res = evaluer(["en:dairies", "en:butters"], quantite=250)
        self.assertAlmostEqual(res["montant_producteur_eur"], 1.535, delta=0.006)  # 6,14 €/kg × 0,25 kg

    def test_sans_poids(self):
        res = evaluer(["en:dairies", "en:butters"])
        self.assertIsNone(res["montant_producteur_eur"])
        self.assertEqual(res["matiere_premiere_eur_par_kg"], 6.14)

    def test_bio(self):
        res = evaluer(["en:dairies", "en:milks", "en:semi-skimmed-milks"], ["en:organic"], quantite=1000, unite="ml")
        self.assertEqual(res["montant_producteur_eur"], 0.33)  # 0,31 × 0,54/0,51


class TestClassement(unittest.TestCase):
    def test_cas_reels(self):
        for desc, cats, labels, attendu in CAS:
            with self.subTest(desc):
                res = evaluer(cats.split(","), [l for l in labels.split(",") if l])
                self.assertEqual(res["reference_ofpm"], attendu)


if __name__ == "__main__":
    unittest.main()
