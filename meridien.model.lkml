connection: "meridien_postgres"
include: "/views/*.view.lkml"
include: "/dashboards/*.dashboard.lookml"

explore: web {
  label: "01 · E-commerce"
  description: "Pièces positives et avoirs en GBP. Une ligne par document. Période de décembre 2010 à novembre 2011."
}

explore: retail {
  label: "02 · Commerce de détail suisse"
  description: "Une observation par série et mois. Filtrer une série ou la mettre en ligne. Indices nominaux bruts, base 2021 = 100."
}

test: volume_de_ventes {
  explore_source: web {
    column: orders { field: web.orders }
  }
  assert: ventes_uniquement {
    expression: ${web.orders} = 19140 ;;
  }
}

test: rapprochement_du_net {
  explore_source: web {
    column: net { field: web.net }
  }
  assert: solde_en_livres {
    expression: abs(${web.net} - 9325141.98) < 0.005 ;;
  }
}

test: aucune_reference_avant_2021 {
  explore_source: retail {
    column: sector { field: retail.sector }
    column: previous { field: retail.previous }
    filters: [retail.year_key: "2021"]
  }
  assert: absence_historique {
    expression: is_null(${retail.previous}) ;;
  }
}
