- dashboard: meridien_retail
  title: "Méridien · Commerce de détail suisse"
  description: "OFS suisse, indices nominaux bruts, 2021 = 100. Choisir une seule série pour les cartes."
  layout: newspaper
  filters:
  - name: Série
    title: Série
    type: field_filter
    model: meridien
    explore: retail
    field: retail.sector
    allow_multiple_values: false
    required: true
    default_value: "Vêtements et chaussures"
  - name: Année
    title: Année
    type: field_filter
    model: meridien
    explore: retail
    field: retail.year_key
    allow_multiple_values: false
    required: true
    default_value: "2025"
  - name: Mois
    title: Mois
    type: field_filter
    model: meridien
    explore: retail
    field: retail.month_key
    allow_multiple_values: true
    required: false
  elements:
  - name: retail_1
    title: "Indice de la période"
    model: meridien
    explore: retail
    type: single_value
    fields: [retail.current_index]
    listen:
      Mois: retail.month_key
      Série: retail.sector
      Année: retail.year_key
    row: 0
    col: 0
    width: 8
    height: 4
  - name: retail_2
    title: "Mêmes mois en N-1"
    model: meridien
    explore: retail
    type: single_value
    fields: [retail.previous]
    listen:
      Mois: retail.month_key
      Série: retail.sector
      Année: retail.year_key
    row: 0
    col: 8
    width: 8
    height: 4
  - name: retail_3
    title: "Variation annuelle"
    model: meridien
    explore: retail
    type: single_value
    fields: [retail.change]
    listen:
      Mois: retail.month_key
      Série: retail.sector
      Année: retail.year_key
    row: 0
    col: 16
    width: 8
    height: 4
  - name: retail_4
    title: "Profil mensuel et comparaison à un an"
    model: meridien
    explore: retail
    type: looker_line
    show_null_points: false
    discontinuous_nulls: true
    fields: [retail.period_month, retail.current_index, retail.previous]
    sorts: [retail.period_month]
    limit: 500
    listen:
      Mois: retail.month_key
      Série: retail.sector
      Année: retail.year_key
    row: 4
    col: 0
    width: 24
    height: 8
  - name: retail_5
    title: "Séries et variations"
    model: meridien
    explore: retail
    type: looker_grid
    fields: [retail.sector, retail.period_month, retail.current_index, retail.previous, retail.change]
    sorts: [retail.period_month desc]
    limit: 500
    listen:
      Mois: retail.month_key
      Série: retail.sector
      Année: retail.year_key
    row: 12
    col: 0
    width: 24
    height: 9
