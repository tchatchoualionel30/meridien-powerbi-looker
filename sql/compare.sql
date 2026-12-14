-- Rattachement de N-1 AVANT tout filtrage de la période du tableau de bord.
-- Une clé manquante produit un NULL. Pas de décalage par rang de ligne.
CREATE VIEW meridien.series AS
SELECT r.month, r.sector, r.index10, p.index10 AS previous10
FROM meridien.retail AS r
LEFT JOIN meridien.retail AS p
    ON p.sector = r.sector
   AND p.month = r.month - INTERVAL '1 year';
