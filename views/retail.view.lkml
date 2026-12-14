view: retail {
  sql_table_name: meridien.series ;;
  dimension: month_key { label: "Mois civil" type: string sql: TO_CHAR(${TABLE}.month, 'MM') ;; }

  dimension: observation {
    hidden: yes
    primary_key: yes
    type: string
    sql: CONCAT(${TABLE}.sector, '|', CAST(${TABLE}.month AS VARCHAR)) ;;
  }
  dimension: sector { label: "Série OFS" type: string sql: ${TABLE}.sector ;; }
  dimension: year_key { label: "Année" type: string sql: CAST(EXTRACT(YEAR FROM ${TABLE}.month) AS INTEGER)::VARCHAR ;; }
  dimension_group: period {
    label: "Période"
    type: time
    datatype: date
    timeframes: [month, quarter, year]
    convert_tz: no
    sql: ${TABLE}.month ;;
  }

  measure: series_count { hidden: yes type: count_distinct sql: ${TABLE}.sector ;; }
  measure: observation_count { hidden: yes type: sum sql: 1 ;; }
  measure: matched_count { hidden: yes type: sum sql: CASE WHEN ${TABLE}.previous10 IS NULL THEN 0 ELSE 1 END ;; }
  measure: mean_now { hidden: yes type: average sql: ${TABLE}.index10 / 10.0 ;; }
  measure: mean_prior { hidden: yes type: average sql: ${TABLE}.previous10 / 10.0 ;; }

  measure: current_index {
    label: "Indice moyen"
    type: number
    description: "Moyenne des mois d’une même série. Le total multisélection reste vide."
    sql: CASE WHEN ${series_count} = 1 THEN ${mean_now} END ;;
    value_format: "0.00"
  }
  measure: previous {
    label: "Indice période N-1"
    type: number
    description: "Même série et mêmes mois un an avant. Historique intégral exigé."
    sql: CASE WHEN ${series_count} = 1 AND ${matched_count} = ${observation_count} THEN ${mean_prior} END ;;
    value_format: "0.00"
  }
  measure: change {
    label: "Variation relative N-1"
    type: number
    description: "Ratio des moyennes à périmètre comparable, moins un."
    sql: ${current_index} / NULLIF(${previous}, 0) - 1 ;;
    value_format_name: percent_2
  }
}
