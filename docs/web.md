# Ventes en ligne · Source et reconstruction

## Origine et attribution

Le fichier [web.csv](../data/web.csv) est une adaptation de **Daqing Chen, Online Retail (2015)**, [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/352/online+retail), [DOI 10.24432/C5BW33](https://doi.org/10.24432/C5BW33). Les données d'origine et cet extrait dérivé sont fournis sous [licence Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Les transformations de Méridien sont décrites ci-dessous. L'auteur et UCI ne cautionnent pas cette analyse.

Le classeur porte sur un commerçant britannique de vente à distance, dont une partie de la clientèle achète en gros. Les montants sont en livres sterling. L'archive couvre le 1er décembre 2010 au 9 décembre 2011. L'extrait conserve **douze mois civils complets**, du 1er décembre 2010 au 30 novembre 2011 inclus. Il ne décrit ni le marché actuel ni les performances d'une autre enseigne.

## Des lignes aux pièces

Le [script de reconstruction](../tools/uci.py) lit les cinq colonnes utiles du classeur, sans utiliser les identifiants client, les descriptions ou les codes articles. Il conserve le jour de la facture selon le calendrier du fichier Excel. Aucune conversion de fuseau n'est appliquée.

| Étape | Lignes exclues à cette étape | Lignes restantes |
|---|---:|---:|
| Classeur original | 0 | 541 909 |
| Exclusion de décembre 2011, mois incomplet | 25 525 | 516 384 |
| Prix unitaire non positif | 2 463 | 513 921 |
| Type de pièce ou sens de quantité non admissible | 1 | 513 920 |

Parmi les prix non positifs, 2 461 sont nuls et deux sont négatifs. Les trois écritures d'ajustement de créances dont la référence commence par A sont hors du périmètre commercial. Deux ont déjà été écartées au contrôle de prix et la troisième l'est au contrôle du type, sans double exclusion.

- **Vente**. Numéro composé de six chiffres et quantité strictement positive.
- **Avoir**. Référence C suivie de six chiffres et quantité strictement négative. Cette convention reprend les annulations signalées par UCI. L'avoir reste daté de son émission et n'est pas réaffecté à une vente antérieure.
- **Montant**. Le lecteur reprend la représentation décimale courte de chaque nombre Excel, puis multiplie en décimal exact le prix unitaire par la quantité absolue et par 100. Il arrondit chaque ligne au penny avec `ROUND_HALF_UP` avant la somme. Quatre lignes à 0,001 £ arrondies à zéro penny restent comptées dans les volumes. Aucune pièce agrégée n'a un montant nul.
- **Grain**. Après les filtres, une pièce regroupe toutes les lignes du même numéro, du même jour et du même pays. Si un numéro concernait plusieurs jours ou pays, il serait ventilé. Aucun des 22 830 numéros retenus ne présente ce cas. Les répétitions de lignes ne sont pas supprimées arbitrairement en l'absence de clé de ligne certifiée.

Le numéro d'origine sert uniquement au regroupement et au tri en mémoire. L'ordre des pièces suit le jour, le pays puis le numéro d'origine. Une nouvelle clé entière est créée de 1 à 22 830. L'extrait n'embarque ni numéro de facture original, ni identifiant client, ni heure précise. Il ne permet pas de dénombrer les clients, de suivre leur fidélité ou de distinguer de façon certaine un retour physique d'une correction de facture. Les montants atypiques et les éventuels frais positifs restent inclus selon les mêmes règles.

## Dictionnaire de web.csv

CSV UTF-8 séparé par des virgules, fins de ligne LF.

| Champ | Sens |
|---|---|
| `day` | Jour civil ISO, au format AAAA-MM-JJ. |
| `country` | Libellé de résidence du client dans UCI. Les 38 libellés restent distincts et ne représentent pas nécessairement 38 États. |
| `doc_id` | Clé séquentielle de la pièce dans cet extrait. |
| `kind` | `sale` pour une vente ou `credit` pour un avoir. |
| `amount_pence` | Montant absolu entier en pence, après arrondi par ligne. Diviser par 100 pour afficher des GBP. |
| `units` | Somme des quantités absolues des lignes retenues. |
| `lines` | Nombre de lignes d'origine conservées pour cette pièce. |

Les libellés anglais restent inchangés. `EIRE` désigne l'Irlande et `RSA` l'Afrique du Sud. `Channel Islands`, `European Community` et `Unspecified` restent des catégories séparées, sans imputation à un pays voisin. Aucun montant n'est converti d'après le pays.

## Réconciliation en pence

| Type | Pièces | Lignes retenues | Unités absolues | Montant absolu en pence |
|---|---:|---:|---:|---:|
| Vente | 19 140 | 504 992 | 5 274 127 | 1 001 682 980 |
| Avoir | 3 690 | 8 928 | 193 993 | 69 168 782 |
| Ensemble | 22 830 | 513 920 | 5 468 120 | 1 070 851 762 |

Le montant commercial net dans cette convention vaut **932 514 198 pence**, soit **9 325 141,98 £**. Il soustrait les avoirs aux ventes sans déduire une seconde fois les quantités négatives. Le total absolu de la dernière ligne sert au rapprochement technique.

## Pourquoi une moyenne de paniers peut tromper

Le panier brut de vente est calculé uniquement sur les pièces `sale`. Les 1 001 682 980 pence sont divisés par 19 140 ventes puis par 100. Le résultat est **523,35 £** par vente. Cette mesure diffère d'un montant net après avoirs par facture de vente.

| Méthode sur les douze mois | Groupes non vides | Résultat par vente | Écart avec le panier global | Erreur relative |
|---|---:|---:|---:|---:|
| Montant total des ventes / nombre de ventes | 1 | 523,35 £ | 0,00 £ | 0,00 % |
| Moyenne simple des paniers mensuels | 12 | 520,56 £ | −2,79 £ | −0,53 % |
| Moyenne simple des paniers par libellé de pays | 38 | 925,90 £ | +402,56 £ | +76,92 % |
| Moyenne simple des paniers par mois et pays | 284 | 1 016,80 £ | +493,45 £ | +94,29 % |

Les écarts sont calculés avant arrondi. Le Royaume-Uni représente 17 272 ventes. Les catégories Brazil, Lebanon, RSA et Saudi Arabia comptent chacune une vente. Donner un poids identique à chaque pays répond donc à une autre question. Pour restituer le panier global à partir de groupes, pondérer chaque panier par son nombre de ventes ou diviser les sommes des montants par les sommes des volumes de pièces. Une cellule sans vente ne contribue pas au calcul.

## Vérification et reproduction

La bibliothèque standard de Python 3.13 suffit. Depuis la racine du dépôt, ces tests relisent le CSV sans réseau. Ils vérifient son empreinte, ses clés, ses bornes, les agrégats SQL, les arrondis et la pondération.

```sh
python -m unittest discover -s tests -p test_uci.py -v
```

Pour reconstruire depuis l'[archive officielle](https://archive.ics.uci.edu/static/public/352/online+retail.zip), choisir une des deux commandes suivantes. La première lit l'archive en mémoire. La seconde utilise une copie locale du ZIP.

```sh
python tools/uci.py --download
python tools/uci.py --archive "online+retail.zip"
```

Le script compare le fichier existant avec le résultat attendu ou le crée s'il est absent. L'option `--output copie.csv` produit une copie distincte. Un fichier existant différent est refusé. Les contrôles utilisent les empreintes SHA-256 suivantes.

| Fichier | SHA-256 |
|---|---|
| Archive ZIP UCI | `f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b` |
| Online Retail.xlsx | `43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d` |
| web.csv avec fins de ligne LF | `9a37c59a0b18cd3e10c11f31496d557c54aa00c2a24b2d2bd8063e8844abeb6a` |

Une nouvelle version de l'archive nécessite une revue de la structure et des résultats avant modification de ces empreintes.
