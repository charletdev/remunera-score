# Rémunéra-score

Appli web mobile : on scanne le code-barres d'un produit alimentaire et on affiche la part du prix
qui revient au producteur, avec une note de A à E.

**Les chiffres sont des moyennes par filière** (Observatoire de la formation des prix et des marges
des produits alimentaires, rapport 2026), pas le chiffre réel d'une marque ou d'un produit.
Les seuils A à E sont un choix de ce prototype, pas une norme officielle.

- `index.html` : page statique (scan caméra avec html5-qrcode, API Open Food Facts v2, historique local).
- `remunera_score.py` : même logique en Python, sans dépendance (`python3 remunera_score.py <EAN>`).

Données produits : [Open Food Facts](https://world.openfoodfacts.org), licence ODbL.

Tests : `python3 -m unittest discover tests` (cas tirés de vrais produits Open Food Facts).
