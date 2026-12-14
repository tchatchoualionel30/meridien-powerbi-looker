- dashboard: meridien_web
  title: "Méridien · E-commerce"
  description: "Sources UCI. La période couvre décembre 2010 à novembre 2011. Avoirs en valeur positive."
  layout: newspaper
  filters:
  - name: Pays
    title: Pays
    type: field_filter
    model: meridien
    explore: web
    field: web.country
    allow_multiple_values: true
    required: false
  - name: Mois
    title: Mois
    type: field_filter
    model: meridien
    explore: web
    field: web.month_key
    allow_multiple_values: true
    required: false
  - name: Année
    title: Année
    type: field_filter
    model: meridien
    explore: web
    field: web.year_key
    allow_multiple_values: true
    required: false
  elements:
  - name: web_1
    title: "Ventes nettes en GBP"
    model: meridien
    explore: web
    type: single_value
    fields: [web.net]
    listen:
      Année: web.year_key
      Pays: web.country
      Mois: web.month_key
    row: 0
    col: 0
    width: 6
    height: 4
  - name: web_2
    title: "Commandes"
    model: meridien
    explore: web
    type: single_value
    fields: [web.orders]
    listen:
      Année: web.year_key
      Pays: web.country
      Mois: web.month_key
    row: 0
    col: 6
    width: 6
    height: 4
  - name: web_3
    title: "Panier moyen en GBP"
    model: meridien
    explore: web
    type: single_value
    fields: [web.basket]
    listen:
      Année: web.year_key
      Pays: web.country
      Mois: web.month_key
    row: 0
    col: 12
    width: 6
    height: 4
  - name: web_4
    title: "Taux d’avoirs"
    model: meridien
    explore: web
    type: single_value
    fields: [web.credit_share]
    listen:
      Année: web.year_key
      Pays: web.country
      Mois: web.month_key
    row: 0
    col: 18
    width: 6
    height: 4
  - name: web_5
    title: "Ventes et avoirs en GBP"
    model: meridien
    explore: web
    type: looker_line
    show_null_points: false
    discontinuous_nulls: true
    fields: [web.posted_month, web.gross, web.net, web.credits]
    sorts: [web.posted_month]
    limit: 500
    listen:
      Année: web.year_key
      Pays: web.country
      Mois: web.month_key
    row: 4
    col: 0
    width: 14
    height: 8
  - name: web_6
    title: "Panier par pays"
    model: meridien
    explore: web
    type: looker_bar
    fields: [web.country, web.basket]
    sorts: [web.basket desc]
    limit: 10
    listen:
      Année: web.year_key
      Pays: web.country
      Mois: web.month_key
    row: 4
    col: 14
    width: 10
    height: 8
  - name: web_7
    title: "Détail par marché"
    model: meridien
    explore: web
    type: looker_grid
    fields: [web.country, web.gross, web.credits, web.net, web.orders, web.basket, web.credit_share]
    sorts: [web.net desc]
    limit: 500
    listen:
      Année: web.year_key
      Pays: web.country
      Mois: web.month_key
    row: 12
    col: 0
    width: 24
    height: 9
