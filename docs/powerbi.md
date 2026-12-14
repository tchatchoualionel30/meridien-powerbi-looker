# Méridien · Rapport source Power BI

**[Ouvrir Meridien.pbip](../powerbi/Meridien.pbip)** dans Power BI Desktop sous Windows après extraction du dépôt. Garder les dossiers `Meridien.Report` et `Meridien.SemanticModel` à côté du fichier projet. Utiliser une version compatible PBIP et PBIR.

Au premier lancement, sélectionner **Accueil → Actualiser**. Les données sont embarquées dans les requêtes Power Query. En l’absence du cache local, les cartes restent vides jusqu’à cette étape. Il n’y a aucun serveur de données à configurer.

## Deux parcours indépendants

| Page | Granularité | Sélecteurs | Question de contrôle |
|---|---|---|---|
| 01 · Ventes web | Une pièce, vente ou avoir. 22 830 pièces dans 38 pays. | Année, mois, pays | Quel est le montant net après déduction des avoirs et comment varie le panier brut ? |
| 02 · Commerce suisse | Un indice mensuel par branche. 420 observations pour 7 séries. | Année, mois, branche | Comment le chiffre d’affaires nominal brut évolue-t-il par rapport aux mêmes mois de N-1 ? |

Les tables `Web` et `Retail` ne sont pas reliées. Leurs périodes, leurs périmètres et leurs unités diffèrent. Sous chaque graphique, le tableau donne les valeurs détaillées. Les cartes peuvent utiliser des abréviations automatiques. Replier les panneaux latéraux de Desktop pour agrandir les visuels.

Le rapport web s’ouvre sur les douze mois complets de décembre 2010 à novembre 2011. Le rapport suisse s’ouvre sur **Vêtements et chaussures en 2025**. Les trois cartes suisses affichent alors **101,38**, **102,39** et **−0,98 %**. Effacer le filtre de branche pour comparer les lignes détaillées. Les cartes deviennent vides dès que plusieurs branches entrent dans le même calcul. La série « Total du détail » provient directement de l’OFS.

## Les neuf mesures à rapprocher

Le [modèle tabulaire](../powerbi/Meridien.SemanticModel/model.bim) conserve les noms des colonnes des [pièces web](../data/web.csv) et des [indices suisses](../data/retail.csv). Les requêtes M convertissent les dates, gardent les pence et les dixièmes d’indice en nombres entiers et ajoutent les champs de filtrage en français. `Période` désigne un mois civil précis au format AAAA-MM. Le segment `Mois` permet aussi de sélectionner le même mois sur plusieurs années.

| Table | Mesure DAX | Champ cible | Définition |
|---|---|---|---|
| Web | Brut ventes GBP | `gross` | Somme des pence des ventes divisée par 100 |
| Web | Avoirs GBP | `credits` | Somme positive des avoirs en pence divisée par 100 |
| Web | Net GBP | `net` | Brut diminué des avoirs |
| Web | Commandes | `orders` | Nombre de pièces de vente |
| Web | Panier moyen brut GBP | `basket` | Brut divisé par les commandes |
| Web | Taux d’avoirs | `credit_share` | Montant des avoirs divisé par le brut |
| Retail | Indice moyen | `current_index` | Moyenne des dixièmes divisée par 10 si une seule branche est présente |
| Retail | Indice période N-1 | `previous` | Même branche et mêmes mois décalés de douze mois, avec comparatif complet |
| Retail | Variation relative N-1 | `change` | Écart des deux indices moyens divisé par l’indice moyen N-1 |

Les ratios sont recalculés au niveau du total. Les divisions utilisent `DIVIDE` et laissent les dénominateurs nuls sans valeur. Sur une sélection d’avoirs seuls, le brut et les commandes valent zéro. Si la sélection ne contient aucune pièce, les six mesures restent vides.

Pour N-1, `EDATE` décale chaque mois de la sélection, y compris les mois disjoints. La mesure recherche les valeurs dans la même branche en levant le filtre de période. Le contrôle de cardinalité exige autant d’observations en N-1 que de mois sélectionnés. Cette comparaison suppose l’unicité du couple branche et mois, contrôlée à la génération. Si un comparable manque, l’indice courant reste lisible et les deux mesures comparatives sont vides.

## Recette native de référence

Le 14 décembre 2026, une copie sans cache a été ouverte et actualisée dans Power BI Desktop. Les deux pages ont été parcourues. Les résultats suivants ont été relevés directement dans la vue de requête DAX. Les décimales du panier et des indices sont limitées à dix, celles des ratios à douze. Le symbole « — » représente `BLANK()`.

### Pièces web

| Sélection | Brut £ | Avoirs £ | Net £ | Commandes | Panier £ | Taux en ratio |
|---|---:|---:|---:|---:|---:|---:|
| Ensemble | 10 016 829,80 | 691 687,82 | 9 325 141,98 | 19 140 | 523,3453396029 | 0,069052567909 |
| Décembre 2010 | 823 746,14 | 74 789,12 | 748 957,02 | 1 559 | 528,3811032713 | 0,090791466410 |
| France, novembre 2011 | 31 758,71 | 1 061,20 | 30 697,51 | 64 | 496,2298437500 | 0,033414455436 |
| Pièce 1334, avoir | 0 | 227,44 | −227,44 | 0 | — | — |
| Pièce 1, vente | 358,25 | 0 | 358,25 | 1 | 358,25 | 0 |
| Pièce −1, inexistante | — | — | — | — | — | — |

### Commerce de détail en Suisse

| Sélection | Indice | N-1 | Variation en ratio |
|---|---:|---:|---:|
| Vêtements et chaussures, année 2025 | 101,3833333333 | 102,3916666667 | −0,009847806625 |
| Même branche, janvier et novembre 2025 | 106,1 | 106,85 | −0,007019185774 |
| Même branche, année 2021 | 99,9833333333 | — | — |
| Même branche, janvier 2021 et novembre 2025 | 93,75 | — | — |
| Toutes les branches, année 2025 | — | — | — |

### Rejouer deux témoins dans Desktop

Après actualisation, ouvrir la **vue de requête DAX**. Exécuter chaque bloc séparément. Les filtres des pages n’interviennent pas dans ces requêtes. Le formatage explicite permet de lire les fractions avec plus de précision que sur les cartes.

```dax
EVALUATE
CALCULATETABLE(
    ROW(
        "Brut", [Brut ventes GBP],
        "Avoirs", [Avoirs GBP],
        "Net", [Net GBP],
        "Commandes", [Commandes],
        "Panier", FORMAT([Panier moyen brut GBP], "0.0000000000", "en-US"),
        "Taux", FORMAT([Taux d’avoirs], "0.000000000000", "en-US")
    ),
    'Web'[Période] = "2011-11",
    'Web'[Pays] = "France"
)
```

```dax
EVALUATE
CALCULATETABLE(
    ROW(
        "Indice", FORMAT([Indice moyen], "0.0000000000", "en-US"),
        "N-1", FORMAT([Indice période N-1], "0.0000000000", "en-US"),
        "Variation", FORMAT([Variation relative N-1], "0.000000000000", "en-US")
    ),
    'Retail'[Branche] = "Vêtements et chaussures",
    'Retail'[Période] IN {"2025-01", "2025-11"}
)
```

## Export natif de 872 contextes de filtre

Une deuxième copie locale de Méridien a servi à la recette élargie. Les deux tables de données et les neuf mesures sont identiques à celles du modèle livré. Deux tables calculées de contrôle ont été ajoutées à cette seule copie. Leurs expressions reprennent les requêtes DAX du tableau ci-dessous, sans la première ligne `EVALUATE`. Chaque table a été recalculée par Power BI Desktop lors de l’actualisation, puis exportée en CSV depuis son propre visuel de tableau.

| Source | Contextes obtenus | Mesures par ligne | Cellules contrôlées | Dont vides |
|---|---:|---:|---:|---:|
| [Requête Web](../dax/web.dax) · [export Desktop](../dax/web.csv) | 344 | 6 | 2 064 | 18 |
| [Requête Retail](../dax/retail.dax) · [export Desktop](../dax/retail.csv) | 528 | 3 | 1 584 | 394 |
| **Total** | **872** | | **3 648** | **412** |

- Pour le web, les contextes couvrent le total général, les 38 pays, les douze mois et les 293 couples mois et pays qui possèdent au moins une pièce. Les combinaisons sans pièce ne sont pas ajoutées artificiellement. Le témoin individuel de la pièce −1 couvre séparément une sélection vide.
- Pour la Suisse, les 66 périodes comprennent la série complète, les cinq années et les 60 mois. Chaque période se décline sur les sept branches et sur le contexte toutes branches. Dans ce dernier contexte, les trois mesures restent vides.

Le couple `period` et `segment` identifie une ligne. Une étoile représente l’absence de filtre sur l’axe concerné. Les requêtes énumèrent les clés à partir des données Power BI et appliquent leur contexte aux mesures du modèle avec `CALCULATE`. Les valeurs cibles SQL n’interviennent pas dans ces calculs.

### Reproduire les fichiers de contrôle

1. Sur une copie du projet, ouvrir puis actualiser le rapport. Utiliser **Modélisation → Nouvelle table**. Donner à la première table le nom `ExecutionWeb` et, après le signe égal, coller le contenu de `web.dax` en omettant la première ligne `EVALUATE`. Répéter avec `ExecutionRetail` et `retail.dax`. Ne créer aucune relation supplémentaire.
2. Créer un visuel de tableau par table calculée. Y placer toutes ses colonnes dans l’ordre du fichier, sans filtre. Trier d’abord par `period` puis par `segment` pour retrouver l’ordre des extraits. Les rapprochements se font sur la clé, indépendamment de l’ordre des lignes.
3. Sélectionner **Accueil → Actualiser** puis, sur chaque tableau, **Plus d’options → Exporter des données**. Enregistrer en CSV. Pour une consultation ponctuelle, la vue de requête DAX accepte le fichier entier, y compris `EVALUATE`, sans créer de table.

Les requêtes appliquent `FORMAT` après calcul pour préserver les décimales à l’export. Le point sert de séparateur décimal. Les montants totaux sont en livres à deux décimales, les commandes en unités et les autres valeurs à douze décimales. Une valeur DAX vide reste un champ vide. Dans les deux CSV bruts, Desktop ajoute une apostrophe avant les nombres négatifs. Pour lire ces cellules, retirer uniquement l’apostrophe devant le signe moins et conserver le signe.

La comparaison des CSV de Desktop aux résultats [web](../exports/web.csv) et [suisses](../exports/retail.csv) retrouve les mêmes clés et les mêmes valeurs vides. L’écart numérique maximal observé est de **0,00000000005** sur les valeurs exportées. Cette recette couvre les contextes énumérés ci-dessus. Les onze essais de la vue de requête restent utiles pour les pièces individuelles et les sélections disjointes.

## Régénération et limites

Fermer le projet avant de régénérer les fichiers. Sauvegarder les personnalisations dans une autre copie, car [le générateur](../bi_project.py) réécrit les définitions du modèle et du rapport. Depuis la racine du dépôt, avec Python 3.13 et la bibliothèque standard, exécuter les deux commandes suivantes.

```bash
python bi_project.py
python -m unittest discover -s tests -p test_powerbi.py -v
```

L’actualisation Desktop recharge l’instantané embarqué. En cas de changement des CSV, relancer le générateur puis actualiser dans Desktop. Les exports natifs doivent être renouvelés dans Desktop après tout changement de source ou de mesure. Les [neuf tests](../tests/test_powerbi.py) comparent les données décompressées aux CSV, recalculent des témoins, vérifient les neuf noms de mesures et leurs références ainsi que la disposition des 29 éléments visuels. Une reconstruction isolée contrôle la reproductibilité. Ces tests Python ne lancent ni Power Query ni DAX.

### Crédits à conserver

- Daqing Chen, *Online Retail* (2015), UCI Machine Learning Repository, [DOI 10.24432/C5BW33](https://doi.org/10.24432/C5BW33), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Détail des transformations en pièces](web.md).
- © Office fédéral de la statistique, Suisse, *Statistique des chiffres d’affaires du commerce de détail*, tableau `px-x-0603020000_101`. [Provenance, millésime et sélection des séries](retail.md).
