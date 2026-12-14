# Méridien · Commerce de détail en Suisse

Le [fichier de référence](../data/retail.csv) contient **420 indices mensuels** de chiffre d’affaires nominal brut du commerce de détail en Suisse. Chaque série couvre les 60 mois de janvier 2021 à décembre 2025, sans interruption. La moyenne annuelle 2021 de chaque série vaut 100, aux arrondis près.

**Source à conserver lors de la réutilisation**

© Office fédéral de la statistique (OFS), Suisse, [Statistique des chiffres d’affaires du commerce de détail, séries mensuelles](https://www.pxweb-admin-a.bfs.admin.ch/pxweb/fr/px-x-0603020000_101/-/px-x-0603020000_101.px/), tableau `px-x-0603020000_101`, état du 2 février 2026, extrait le 14 décembre 2026. Sélection, libellés courts et conversion en dixièmes par Méridien.

L’OFS [autorise la réutilisation gratuite avec mention de source](https://www.bfs.admin.ch/fr/utilisation-commerciale), y compris à des fins commerciales. Conserver cette attribution lors de la diffusion des données et des graphiques.

## Lire les séries

Le champ `sector` identifie la série. L’OFS propose plusieurs niveaux de regroupement et distingue les branches d’activité des groupes de produits.

| Libellé de Méridien | Code PX-Web | Périmètre |
|---|---|---|
| Total du détail | `47` | Ensemble du commerce de détail, stations-service comprises |
| Vêtements et chaussures | `uBekl` | Groupe de produits vendu dans plusieurs types de commerces |
| Non-alimentaire | `Non_Food` | Branches 4719 et 474 à 479, hors stations-service |
| Équipement du foyer | `475` | Autres équipements du foyer en magasin spécialisé |
| Culture et loisirs | `476` | Biens culturels et de loisirs en magasin spécialisé |
| Autres magasins spécialisés | `477` | Autres activités de détail en magasin spécialisé |
| Informatique et télécoms | `474` | Équipements d’information et de communication en magasin spécialisé |

Ces périmètres se recoupent. **Les indices ne s’additionnent pas.** Pour une vue nationale, sélectionner la série publiée `Total du détail`. La moyenne des sept séries mélangerait des populations différentes et compterait certaines ventes plusieurs fois. Une même valeur d’indice dans deux branches peut correspondre à des montants de ventes très différents.

Le groupe vêtements et chaussures donne un repère de consommation lié à la mode, tous segments de prix confondus. Cette table ne permet d’isoler ni l’horlogerie, ni le luxe, ni les résultats d’une enseigne.

## Calcul et limites

- `month` désigne le premier jour du mois observé, au format ISO `AAAA-MM-01`.
- `index10` est un entier. Diviser par 10 pour retrouver le niveau d’indice publié au dixième. Ainsi, `1327` représente 132,7 points, soit un niveau supérieur de 32,7 % à la moyenne mensuelle de 2021.
- Pour une variation annuelle, comparer deux mois homologues de la même série avec `100 × (indice courant / indice un an plus tôt − 1)`. Les vêtements et chaussures passent de 131,6 en décembre 2024 à 132,7 en décembre 2025, soit **+0,84 %** sur les niveaux publiés. Les variations calculées sur les indices arrondis peuvent différer légèrement des taux diffusés directement par l’OFS.
- Les indices nominaux reflètent à la fois les prix et les quantités. Les données brutes conservent les effets de calendrier et de saison. Une hausse de novembre à décembre peut notamment tenir aux achats de fin d’année.

Le [tableau OFS](https://www.pxweb-admin-a.bfs.admin.ch/pxweb/fr/px-x-0603020000_101/-/px-x-0603020000_101.px/) indique que les résultats sont d’abord provisoires, puis définitifs après cinq mois. Les derniers mois de 2025 pouvaient donc encore être révisés dans cette édition. La date de référence est celle affichée dans les notes du tableau. Le champ technique `metadata.updated` de la réponse JSON donne une date de 2015 antérieure aux observations et ne sert pas à dater cet extrait.

## Reproduire et vérifier

Le [script Python](../tools/swiss.py) interroge l’[API PX-Web de l’OFS](https://www.pxweb-admin-a.bfs.admin.ch/api/v1/fr/px-x-0603020000_101/px-x-0603020000_101.px). La requête sélectionne `brut` pour les données brutes, `ind` pour les indices, `n` pour les valeurs nominales, les sept codes ci-dessus et les mois `2021M01` à `2025M12`. La conversion décimale est exacte. Le script rejette les doubles clés, les données absentes et les niveaux incompatibles avec la base 2021. Aucune valeur n’est interpolée.

Depuis la racine du dépôt, ces commandes contrôlent le fichier livré et lancent les tests sans réseau. Seule la bibliothèque standard de Python est utilisée.

```sh
python tools/swiss.py
python -m unittest discover -s tests -p test_swiss.py -v
```

Pour solliciter l’API sans compte et comparer les résultats à l’extrait, utiliser la première commande ci-dessous. Les deux suivantes permettent d’archiver une réponse puis de rejouer la conversion hors ligne. Choisir des chemins libres, car les fichiers existants sont préservés.

```sh
python tools/swiss.py --download
python tools/swiss.py --download --save-json ../ofs.json
python tools/swiss.py --snapshot ../ofs.json --output ../retail-verifie.csv
```

La relecture s’appuie sur les codes de dimensions et sur les clés des cellules, quel que soit l’ordre des lignes. Lors de l’extraction, les 420 valeurs issues du format JSON ont aussi été comparées à la réponse JSON-stat2 du même tableau. Le fichier final est un CSV UTF-8 sans BOM, à virgules, avec fins de ligne LF. La vérification locale tolère les conversions CRLF sous Windows.

| Fichier | Octets | SHA-256 du 14 décembre 2026 |
|---|---:|---|
| Réponse JSON originale | 27 064 | `f8f34a9f73a8e6fa3785bb9c95b073df4f43ee85b0a66b748fb83dfce4c0ddda` |
| CSV canonique | 15 865 | `b2c43984743f75c8ce4b3eb4e2fe21375a09a71d25b429a79e7951ec185180cc` |

Une modification des métadonnées peut changer l’empreinte JSON sans toucher aux indices. Le script vérifie l’empreinte du CSV normalisé et signale tout écart avant d’écrire une copie. L’API peut évoluer ou publier des corrections. Le CSV du dépôt conserve les résultats de cette édition et reste utilisable hors ligne.
