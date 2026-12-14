view: web {
  sql_table_name: meridien.web ;;
  dimension: month_key { label: "Mois civil" type: string sql: TO_CHAR(${TABLE}.day, 'MM') ;; }
  dimension: year_key { label: "Année" type: string sql: TO_CHAR(${TABLE}.day, 'YYYY') ;; }

  dimension: doc_id {
    label: "Pièce"
    primary_key: yes
    type: number
    value_format: "0"
    sql: ${TABLE}.doc_id ;;
  }

  dimension_group: posted {
    label: "Émission"
    type: time
    timeframes: [date, month, quarter, year]
    datatype: date
    convert_tz: no
    sql: ${TABLE}.day ;;
  }

  dimension: country { label: "Pays" type: string sql: ${TABLE}.country ;; }
  dimension: kind { label: "Nature de la pièce" type: string sql: ${TABLE}.kind ;; }
  dimension: units { label: "Unités en valeur absolue" type: number sql: ${TABLE}.units ;; }
  dimension: lines { label: "Lignes conservées" type: number sql: ${TABLE}.lines ;; }
  dimension: amount { label: "Montant absolu en GBP" type: number value_format: "£#,##0.00" sql: ${TABLE}.amount_pence / 100.0 ;; }

  set: detail { fields: [doc_id, posted_date, country, kind, amount, units, lines] }

  measure: gross {
    type: sum
    label: "Brut ventes GBP"
    sql: CASE WHEN ${TABLE}.kind = 'sale' THEN ${TABLE}.amount_pence ELSE 0 END * 0.01 ;;
    value_format: "£#,##0.00"
    drill_fields: [detail*]
  }

  measure: credits {
    type: sum
    label: "Avoirs GBP"
    description: "Montant positif des avoirs à la date d’émission."
    sql: CASE WHEN ${TABLE}.kind = 'credit' THEN ${TABLE}.amount_pence ELSE 0 END * 0.01 ;;
    value_format: "£#,##0.00"
    drill_fields: [detail*]
  }

  measure: net {
    type: number
    label: "Net GBP"
    sql: ${gross} - ${credits} ;;
    value_format: "£#,##0.00"
    drill_fields: [detail*]
  }

  measure: orders {
    type: sum
    label: "Commandes"
    description: "Une ligne par pièce, hors avoirs."
    sql: CASE WHEN ${TABLE}.kind = 'sale' THEN 1 ELSE 0 END ;;
    value_format: "#,##0"
    drill_fields: [detail*]
  }

  measure: basket {
    type: number
    label: "Panier moyen brut GBP"
    description: "Recalculé à chaque niveau de détail. Sans vente, la cellule reste vide."
    sql: ${gross} / NULLIF(${orders}, 0) ;;
    value_format: "£#,##0.00"
    drill_fields: [detail*]
  }

  measure: credit_share {
    type: number
    label: "Taux d’avoirs"
    description: "Montant des avoirs divisé par les ventes brutes de la période. Les pièces ne sont pas appariées."
    sql: ${credits} / NULLIF(${gross}, 0) ;;
    value_format_name: percent_2
    drill_fields: [detail*]
  }
}
