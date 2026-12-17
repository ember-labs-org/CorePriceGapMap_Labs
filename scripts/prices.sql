-- Monthly average day-ahead price per Core country, from Ember's internal BigQuery price data.
-- Each month's price is the simple average of its hourly prices (not weighted by demand).
-- Run in BigQuery (project emb-prod-376511) and save the result as prices.csv for build_data.py.
-- Germany and Luxembourg share one price zone; it is reported here as DEU.
SELECT
  COUNTRY_CODE                                   AS country_code,
  FORMAT_DATETIME('%Y-%m', DELIVERY_DATETIME)     AS month,
  ROUND(AVG(PRICE), 3)                            AS price_eur_mwh,
  COUNT(*)                                        AS hours,
  MAX(DELIVERY_DATETIME)                          AS last_hour
FROM `emb-prod-376511.price.mart_price_country_hourly`
WHERE COUNTRY_CODE IN ('AUT','BEL','CZE','DEU','FRA','HRV','HUN','NLD','POL','ROU','SVN','SVK')
  AND DELIVERY_DATETIME >= '2022-07-01'
  AND PRICE IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 2
