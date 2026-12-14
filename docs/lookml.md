# Méridien dans Looker

Le [modèle `meridien`](../meridien.model.lkml) expose deux explorations indépendantes et deux tableaux de bord LookML. La première porte sur des pièces commerciales britanniques en livres sterling, la seconde sur des indices suisses. Les périodes, les populations et les unités diffèrent. Aucune jointure entre ces deux sources n’est prévue.

| Exploration | Relation PostgreSQL | Unité d’observation | Tableau de bord |
|---|---|---|---|
| [web](../views/web.view.lkml) | `meridien.web` | Une pièce par `doc_id` | [E-commerce](../dashboards/web.dashboard.lookml), sept tuiles |
| [retail](../views/retail.view.lkml) | `meridien.series` | Un mois pour une série OFS | [Commerce de détail suisse](../dashboards/retail.dashboard.lookml), cinq tuiles |

Les contrôles locaux couvrent le code, les références et les résultats calculés hors de Looker. **La connexion, les validateurs natifs et le rendu des tableaux de bord restent à vérifier sur une instance Looker.**

## 1. Contrôler les fichiers hors ligne

Depuis la racine du dépôt, après installation des [dépendances Python](../requirements.txt), lancer les six contrôles structurels.

```sh
python -m unittest discover -s tests -p test_lookml.py -v
```

Le [test](../tests/test_lookml.py) lit le modèle et les vues avec `lkml`, les tableaux de bord avec PyYAML et le SQL avec SQLGlot. Il vérifie les clés, les champs temporels, les dépendances des 14 mesures dont cinq internes, les colonnes CSV, le rattachement de N−1, les trois assertions et les 12 tuiles. Il contrôle aussi les tris, les filtres, les valeurs par défaut et les liaisons `listen`. L’[audit de parité](../parity.py) traite séparément les valeurs calculées. Ces analyses n’exécutent pas le compilateur de Looker.

## 2. Charger une base de démonstration PostgreSQL

Préparer une base de développement vierge nommée ici `meridien_demo` et un compte de chargement autorisé à créer un schéma. Depuis la racine du dépôt, avec les paramètres de connexion locaux de `psql`, lancer la commande suivante.

```sh
psql -X -d meridien_demo -f sql/load.psql
```

Le [chargeur](../sql/load.psql) crée les [deux tables](../sql/tables.sql) dans une transaction, lit les CSV locaux en UTF-8 avec `\copy`, puis crée la [vue de comparaison](../sql/compare.sql). Le schéma `meridien` doit être libre. Une seconde exécution sur le même schéma échoue pour préserver les objets déjà présents.

Vérifier les deux résultats de fin de chargement. La table web doit contenir 22 830 pièces et autant d’identifiants distincts. Pour les sept séries suisses, on attend 60 mois et 48 références à l’année précédente par série. La jointure gauche associe le même mois de la même série un an plus tôt avant les filtres. Un filtre limité à 2025 conserve ainsi les références de 2024.

Pour examiner le SQL de contrôle directement dans `psql`, ouvrir une session sur cette base depuis la même racine. Le format ISO rend les clés d’année et de mois reproductibles.

```sql
SET DateStyle TO 'ISO, YMD';
\i sql/check_web.sql
\i sql/check_retail.sql
```

Dans les [résultats web](../sql/check_web.sql) et [suisses](../sql/check_retail.sql), `*` désigne un regroupement sur toutes les modalités de l’axe. Les ratios y sont exprimés en fractions. Multiplier par 100 pour les lire en pourcentage.

## 3. Raccorder le modèle

1. Prévoir un rôle PostgreSQL de lecture, distinct du compte de chargement. Pour un rôle existant `meridien_reader`, les autorisations ci-dessous suffisent à la consultation de ces deux relations dans une base standard.
2. Dans l’administration de Looker, créer et tester la [connexion PostgreSQL](https://docs.cloud.google.com/looker/docs/db-config-postgresql) `meridien_postgres` vers la base de développement. Utiliser une liaison chiffrée et renseigner les identifiants dans la configuration de connexion. Aucune table dérivée persistante n’est nécessaire.
3. En mode développement, reprendre le modèle à la racine du projet LookML avec les répertoires `views/` et `dashboards/`. Conserver le nom `meridien.model.lkml` car les tuiles ciblent le modèle `meridien`. Autoriser la connexion pour ce modèle et donner au rôle de recette accès à celui-ci.

```sql
GRANT CONNECT ON DATABASE meridien_demo TO meridien_reader;
GRANT USAGE ON SCHEMA meridien TO meridien_reader;
GRANT SELECT ON meridien.web, meridien.series TO meridien_reader;
```

## 4. Valider dans Looker

- Lancer [Validate LookML](https://docs.cloud.google.com/looker/docs/lookml-validation) dans l’IDE. Examiner les erreurs de résolution des inclusions, des champs et des explorations.
- Dans **Project Health**, lancer [Run Data Tests](https://docs.cloud.google.com/looker/docs/reference/param-model-test). Les trois assertions attendent 19 140 ventes, 9 325 141,98 £ de net et une valeur antérieure absente pour les sept séries de 2021. Ouvrir la requête du troisième test pour confirmer la présence des sept lignes.
- Exécuter le [Content Validator](https://docs.cloud.google.com/looker/docs/content-validation) sur le périmètre concerné et examiner les références cassées dans les contenus existants. Ouvrir ensuite les deux tableaux de bord LookML pour contrôler le rendu et les interactions. Chaque filtre doit être [relié aux tuiles par `listen`](https://docs.cloud.google.com/looker/docs/building-lookml-dashboards).
- Conserver les résultats, la version du projet et le SQL généré pour chaque écart. Vérifier les requêtes des tuiles, les filtres réellement appliqués et les données de la base avant toute diffusion.

## 5. Recette fonctionnelle

Les chiffres de cette grille proviennent des deux CSV fournis. Comparer les montants au penny et les taux à deux décimales après calcul. Une cellule vide est attendue lorsque le dénominateur est nul ou que la comparaison est impossible.

| Action | Résultat attendu |
|---|---|
| Ouvrir E-commerce sans filtre | 9 325 141,98 £ nets, 19 140 commandes, panier de 523,35 £ et taux d’avoirs de 6,91 %. La courbe couvre douze mois. |
| Choisir `France` et novembre 2011 | Les sept tuiles se mettent à jour. 64 ventes, 31 758,71 £ bruts, 1 061,20 £ d’avoirs, 30 697,51 £ nets et panier de 496,23 £. |
| Choisir `Japan` et janvier 2011 | Un avoir de 109,80 £, net de −109,80 £, zéro vente. Panier et taux d’avoirs restent vides. |
| Ouvrir le tableau suisse par défaut | Pour « Vêtements et chaussures » en 2025, moyenne 101,38, référence 102,39, évolution −0,98 %. La courbe et le tableau présentent douze mois. |
| Examiner décembre 2025 dans ce tableau | 132,7 contre 131,6 un an plus tôt, soit +0,84 %. |
| Basculer sur 2021 | L’indice courant reste visible. La référence et la variation sont vides dans les cinq tuiles lorsqu’elles sont présentes. |
| Dans l’exploration `retail`, retirer la dimension et le filtre de série | Les trois mesures visibles restent vides sur plusieurs séries. Ajouter `sector` pour retrouver des valeurs distinctes par série. |

### Interpréter les écarts

Les [ventes web UCI](web.md) couvrent décembre 2010 à novembre 2011. Le brut compte les ventes et les avoirs sont présentés en valeur absolue à leur date d’émission. Le net les soustrait une fois. Le panier divise le brut par le nombre de ventes. Le taux d’avoirs divise le montant des avoirs par le brut. Ces calculs sont refaits pour chaque sélection. Les avoirs ne sont pas appariés aux ventes. À la descente dans les pièces, contrôler `kind` et filtrer sur `sale` ou `credit` selon la mesure à rapprocher. Le détail commun peut contenir les deux natures de pièces.

Les [indices suisses OFS](retail.md) sont nominaux, bruts et non additifs, en base 2021 = 100. Une carte requiert une seule série. La variation compare les moyennes des mêmes mois sur deux années et exige une référence pour chaque observation. La moyenne des variations mensuelles donnerait un résultat différent. La série vêtements et chaussures couvre tous les niveaux de prix. Elle ne permet pas de mesurer spécifiquement le luxe.
