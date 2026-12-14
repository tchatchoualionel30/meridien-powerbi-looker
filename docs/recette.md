# Recette de migration

## Contrat métier

| Indicateur | Définition au niveau de la sélection | Piège contrôlé |
|---|---|---|
| Brut | Montant des ventes en pence, ramené en livres | Mélange de ventes et d’avoirs |
| Avoirs | Montant positif des avoirs à la date d’émission | Double inversion du signe |
| Net | Brut moins avoirs | Écart de solde sur une sélection sans vente |
| Commandes | Nombre de pièces de vente | Comptage de lignes de facture |
| Panier | Brut divisé par le nombre de ventes | Moyenne non pondérée de paniers |
| Taux d’avoirs | Montant des avoirs sur le brut | Confusion entre taux en valeur et proportion de commandes |
| Indice | Moyenne mensuelle d’une seule série | Cumul de séries qui se recoupent |
| Indice N−1 | Moyenne des mêmes mois un an avant | Comparaison partielle en début d’historique |
| Variation | Rapport des indices moyens moins un | Moyenne des variations mensuelles |

Les deux ratios web restent vides si leur dénominateur est nul. Le taux d’avoirs d’un marché peut dépasser 100 % sur une courte période. Un avoir peut concerner un achat antérieur. En janvier 2011 au Japon, le brut vaut 0 et les avoirs 109,80 £. Le net vaut −109,80 £, tandis que le panier et le taux restent vides. Un groupe sans pièce est absent de la grille web.

## Périmètres de test

La clé est le couple `period` et `segment` à l’intérieur d’un rapport. Un astérisque désigne toutes les modalités. Les dates n’ont pas d’heure.

- **Web.** Un total, douze mois, 38 libellés de marché et 293 couples mois-marché observés donnent 344 clés. Sur neuf de ces couples, les pièces sont exclusivement des avoirs. Le panier et le taux sont donc vides, soit 18 cellules.
- **Retail.** La période peut être l’intégralité, une des cinq années ou un des soixante mois. Pour chaque possibilité, sept séries et un total multisélection donnent 66 × 8 = 528 clés. Chaque total multisélection rend trois blancs car les séries sont non additives. La série « Total du détail » est un chiffre officiel à part entière. Sur chaque série, l’année 2021, ses douze mois et l’ensemble des cinq années ont un historique incomplet. Les mesures N−1 et variation y restent vides. On obtient 66 × 3 + 14 × 7 × 2 = 394 blancs.

Les requêtes [Web](../dax/web.dax) et [Retail](../dax/retail.dax) constituent ces clés dans le contexte DAX. Les deux requêtes SQL regroupent les mêmes dimensions à l’aide de `GROUPING SETS`. La comparaison se fait par clé, indépendamment de l’ordre de tri et de la langue de Desktop. Le taux est une fraction, par exemple 0,1 pour 10 %.

## Vérification du passage de DAX à LookML

1. Vérifier les empreintes des fichiers publics et l’égalité ligne à ligne entre les tables embarquées et les CSV. Conserver les exports bruts de Desktop et les définitions de mesures qui les ont produits.
2. Relire le modèle LookML, les vues et les tableaux de bord avec les contrôles de structure. Pour chaque champ visible, résoudre les dépendances des mesures de type `number` et substituer les champs SQL de la vue. L’outil prend en charge les agrégations `sum`, `average` et `count_distinct` utilisées ici. Les filtres de mesure, cycles de dépendances et agrégations imbriquées sont refusés.
3. Exécuter le [SQL web](../sql/check_web.sql) et le [SQL suisse](../sql/check_retail.sql) dans DuckDB. Les deux requêtes sont générées à partir des définitions incluses. Comparer les résultats aux [exports de Desktop](../dax) et à une implémentation décimale indépendante en Python. Refaire le calcul sur PostgreSQL avec le [contrôle PGlite](../tools/postgres.mjs).
4. Refuser toute clé manquante, dupliquée ou inattendue. Un blanc et un zéro sont toujours distincts. Les commandes doivent correspondre exactement. Pour les autres mesures, la tolérance absolue est de 10⁻⁸ dans l’unité de calcul. L’écart maximal entre les deux séries de CSV publiées est de 5 × 10⁻¹¹. Les décimales d’affichage de la démo sont appliquées après vérification.

Les [fichiers natifs](powerbi.md) sont des instantanés. Si le jeu de données ou les mesures changent, refaire les exports dans Desktop, examiner les écarts puis renouveler les témoins après validation métier. La référence Python et le code SQL restent indépendants. L’outil local ne remplace pas le compilateur de Looker.

## Essais négatifs

Les tests automatisés substituent notamment le net au brut dans le panier, retirent la condition de série unique ou autorisent un historique N−1 incomplet. Chaque modification doit empêcher la validation. Le navigateur propose en plus trois simulations sur les résultats affichés.

| Erreur dans la démo | Effet attendu |
|---|---|
| Panier non pondéré | 13 totaux incorrects sur les douze mois et le cumul |
| Avoirs ajoutés au brut | 196 soldes erronés sur les périmètres comprenant des avoirs |
| Indices cumulés entre séries | 66 cellules indûment remplies |

## Avant une mise en service

Appliquer la [procédure Looker](lookml.md) sur une instance de développement. Valider notamment les trois tests natifs, le SQL généré par les explorations, les sélecteurs, les droits de lecture et les douze tuiles. Comparer les exports réels de la cible à la grille DAX, vérifier les temps d’exécution et faire relire les cas d’écart aux utilisateurs. Conserver le rapport précédent pendant la recette pour pouvoir revenir à la version approuvée si une différence demeure.
