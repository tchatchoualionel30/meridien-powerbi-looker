WITH base AS (
  SELECT *,
    SUBSTR(CAST(month AS VARCHAR), 1, 7) AS ym,
    SUBSTR(CAST(month AS VARCHAR), 1, 4) AS yr,
    sector AS seg
  FROM meridien.series
)
SELECT COALESCE(ym, yr, '*') AS period_key, COALESCE(seg, '*') AS segment_key,
  CASE WHEN (COUNT(DISTINCT src.sector)) = 1 THEN (AVG(src.index10 / 10.0)) END AS current_index,
  CASE WHEN (COUNT(DISTINCT src.sector)) = 1 AND (SUM(CASE WHEN src.previous10 IS NULL THEN 0 ELSE 1 END)) = (SUM(1)) THEN (AVG(src.previous10 / 10.0)) END AS previous,
  (CASE WHEN (COUNT(DISTINCT src.sector)) = 1 THEN (AVG(src.index10 / 10.0)) END) / NULLIF((CASE WHEN (COUNT(DISTINCT src.sector)) = 1 AND (SUM(CASE WHEN src.previous10 IS NULL THEN 0 ELSE 1 END)) = (SUM(1)) THEN (AVG(src.previous10 / 10.0)) END), 0) - 1 AS change
FROM base AS src
GROUP BY GROUPING SETS ((), (seg), (ym), (ym, seg), (yr), (yr, seg))
ORDER BY 1, 2;
