# Rémunéra-score

Appli web mobile : on scanne le code-barres d'un produit alimentaire et on affiche la part du prix
qui revient au producteur, en euros : coût moyen de la matière première agricole par kilo (OFPM 2026)
× poids du produit. Le montant est le même quelle que soit la marque ou le prix payé ; le prix sert
seulement à dire quelle part du prix il représente.

**Les chiffres sont des moyennes par filière** (€ par kilo lus dans les graphiques « Composition du prix
moyen annuel au détail » du rapport 2026, chiffres 2025 ; le numéro du graphique est indiqué pour chaque ligne) (Observatoire de la formation des prix et des marges
des produits alimentaires, rapport 2026), pas le chiffre réel d'une marque ou d'un produit.

- `index.html` : page statique (scan caméra avec html5-qrcode, API Open Food Facts v2, historique local).
- `remunera_score.py` : même logique en Python, sans dépendance (`python3 remunera_score.py <EAN>`).

Données produits : [Open Food Facts](https://world.openfoodfacts.org) ; prix : [Open Prices](https://prices.openfoodfacts.org). Licence ODbL.

Prix par catégorie (estimation instantanée, sans réseau) : table intégrée à `index.html`,
à régénérer de temps en temps avec `python3 outils/prix_categories.py` (Open Prices, médianes France sur 18 mois).

Tests : `python3 -m unittest discover tests` (cas tirés de vrais produits Open Food Facts).
