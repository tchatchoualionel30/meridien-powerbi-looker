# Méridien · Migration Power BI vers Looker

**Le panier moyen est-il de 523,35 £ ou de 925,90 £ ?** Les deux rapports peuvent être justes sur chaque marché et diverger sur le total. Méridien vérifie ce qui arrive aux ventes, aux avoirs et aux indices de commerce de détail quand on traduit neuf mesures DAX en LookML.

[Essayer la démo](https://tchatchoualionel30.github.io/meridien-powerbi-looker/) · [Lire les deux pages de synthèse](docs/guide.pdf) · [Télécharger le projet](https://github.com/tchatchoualionel30/meridien-powerbi-looker/archive/refs/heads/main.zip) · [Ouvrir Power BI](docs/powerbi.md) · [Reprendre le projet dans Looker](docs/lookml.md)

![Ventes nettes par mois et effet de la pondération sur le panier](docs/ventes.png)

## Trois vérifications à faire dans la démo

1. **E-commerce → Comparer les calculs.** Le rapport part de 19 140 ventes et de 3 690 avoirs. Le Royaume-Uni compte 17 272 ventes, le Brésil une seule. Une moyenne simple des 38 paniers par marché produit 925,90 £. Le rapport entre le brut et le nombre de commandes donne 523,35 £. La première méthode surestime le panier de **76,92 %**. Passer du marché au mois pour mesurer l’effet d’un autre regroupement.
2. **Retail suisse → Vêtements et chaussures.** En 2025, l’indice nominal moyen de chiffre d’affaires recule de 0,98 % sur un an. Sélectionner décembre dans la courbe. L’évolution passe à +0,84 %. Revenir à 2021 pour vérifier que les mesures de comparaison restent vides sans historique.
3. **Recette BI → Simuler une erreur.** Choisir le panier non pondéré, les avoirs ajoutés au brut ou les indices cumulés entre séries. La démo recalcule les erreurs, isole les valeurs touchées et exporte les résultats. Ouvrir une mesure pour comparer DAX, LookML et SQL, puis rétablir le modèle. Ces erreurs sont introduites à la demande dans le navigateur.

![Comparaison des indices nominaux de vêtements et chaussures en Suisse](docs/retail.png)

## Ce qui a été vérifié

| Source et périmètre | Filtres et regroupements | Mesures | Valeurs comparées | Blancs attendus |
|---|---:|---:|---:|---:|
| [Factures et avoirs UCI](docs/web.md) | 344 | 6 | 2 064 | 18 |
| [Séries du commerce suisse](docs/retail.md) | 528 | 3 | 1 584 | 394 |
| Ensemble | 872 | 9 | **3 648** | **412** |

Les 3 648 valeurs concordent dans la tolérance fixée. Les blancs sont contrôlés séparément. La grille couvre les combinaisons documentées, sans prétendre couvrir tous les filtres libres.

- **Source Power BI.** Un [projet PBIP](powerbi/Meridien.pbip) de deux pages contient les données et les mesures. Après extraction, l’ouvrir dans Desktop sur Windows et choisir **Accueil → Actualiser**. Deux tables calculées de recette ont été ajoutées dans une copie séparée, avec les mêmes définitions. Les [résultats DAX](dax) sont les exports natifs de Desktop. [Protocole et exemples](docs/powerbi.md).
- **Cible Looker.** Le [modèle LookML](meridien.model.lkml) contient deux explorations, deux [vues](views), neuf mesures visibles, cinq mesures de calcul internes, trois tests de données et deux [tableaux de bord](dashboards) de douze tuiles au total. Les six filtres sont reliés aux tuiles de leur page. Le SQL extrait des mesures a été exécuté dans DuckDB puis dans PostgreSQL 17.5 embarqué. Les validateurs, les tests natifs et le rendu sur une instance Looker restent à vérifier. [Procédure d’intégration](docs/lookml.md).
- **Troisième calcul.** Le [programme de contrôle](parity.py) décompresse les lignes du modèle source, rapproche les CSV, calcule les résultats en décimal et les compare aux exports DAX et au SQL. Il refuse un changement non revu des mesures DAX. Le [détail de la recette](docs/recette.md) précise les clés, la tolérance et les scénarios d’erreur.

Pour [contrôler le modèle sur une instance Looker](docs/lookml.md#5-comparer-les-résultats-de-looker-à-ceux-de-power-bi), le [programme de recette](tools/looker_check.py) exécute les tests natifs et compare les réponses de dix requêtes Looker aux 3 648 cellules de référence Power BI. La procédure nécessite une instance configurée.

La démo HTML est une interface autonome qui lit les résultats locaux. Elle peut aussi être ouverte hors ligne depuis `docs/index.html`. Elle ne requiert aucun identifiant.

## Reproduire les calculs

Depuis la racine du dépôt extrait, avec Python 3.13 dans un environnement virtuel. L’installation des dépendances nécessite un accès au registre des paquets. Les extractions publiques et les exports DAX sont fournis, le reste peut tourner hors ligne.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python build.py
```

La commande de construction régénère les requêtes `sql/check_*.sql`, les résultats [CSV](exports) et la démo autonome. Les CSV d’entrée, les exports natifs de Desktop et les définitions du rapport restent inchangés. Pour rejouer le SQL sur PostgreSQL sans serveur, utiliser Node.js 24 et PGlite depuis une copie du dépôt.

```sh
npm install --no-save --no-package-lock @electric-sql/pglite@0.3.14
node tools/postgres.mjs
```

Le [parcours de contrôle du navigateur](tools/parcours.py) est facultatif. Il demande le paquet Python Playwright et Google Chrome installé. La commande `python tools/parcours.py --sortie ../captures` teste les largeurs de 1 440 et 390 pixels, les filtres, les cas absents, la lecture des formules, les trois simulations et les exports.

## Données et droits

Le premier rapport adapte [Daqing Chen, Online Retail (2015), UCI Machine Learning Repository](https://doi.org/10.24432/C5BW33), sous [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). L’extrait regroupe 513 920 lignes retenues sur 541 909 en 22 830 pièces sans identifiant client. Les ventes du commerçant britannique couvrent décembre 2010 à novembre 2011.

Le second reprend sept séries du tableau [© Office fédéral de la statistique, Suisse, Statistique des chiffres d’affaires du commerce de détail, séries mensuelles](https://www.pxweb-admin-a.bfs.admin.ch/pxweb/fr/px-x-0603020000_101/-/px-x-0603020000_101.px/), état du 2 février 2026. Les 420 valeurs couvrent 2021 à 2025. Les libellés sont abrégés et les indices stockés en dixièmes. Les résultats les plus récents de cette édition peuvent être révisés.

Ces deux études sont indépendantes. Les séries suisses couvrent toutes les gammes de prix et les marchés du fichier UCI suivent les libellés de la source, y compris « Unspecified ». Aucune donnée interne à une maison de luxe n’a été utilisée.
