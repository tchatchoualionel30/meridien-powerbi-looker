WITH base AS (
  SELECT *,
    SUBSTR(CAST(day AS VARCHAR), 1, 7) AS ym,
    SUBSTR(CAST(day AS VARCHAR), 1, 4) AS yr,
    country AS seg
  FROM meridien.web
)
SELECT COALESCE(ym, '*') AS period_key, COALESCE(seg, '*') AS segment_key,
  SUM(CASE WHEN src.kind = 'sale' THEN src.amount_pence ELSE 0 END * 0.01) AS gross,
  SUM(CASE WHEN src.kind = 'credit' THEN src.amount_pence ELSE 0 END * 0.01) AS credits,
  (SUM(CASE WHEN src.kind = 'sale' THEN src.amount_pence ELSE 0 END * 0.01)) - (SUM(CASE WHEN src.kind = 'credit' THEN src.amount_pence ELSE 0 END * 0.01)) AS net,
  SUM(CASE WHEN src.kind = 'sale' THEN 1 ELSE 0 END) AS orders,
  (SUM(CASE WHEN src.kind = 'sale' THEN src.amount_pence ELSE 0 END * 0.01)) / NULLIF((SUM(CASE WHEN src.kind = 'sale' THEN 1 ELSE 0 END)), 0) AS basket,
  (SUM(CASE WHEN src.kind = 'credit' THEN src.amount_pence ELSE 0 END * 0.01)) / NULLIF((SUM(CASE WHEN src.kind = 'sale' THEN src.amount_pence ELSE 0 END * 0.01)), 0) AS credit_share
FROM base AS src
GROUP BY GROUPING SETS ((), (seg), (ym), (ym, seg))
ORDER BY 1, 2;
