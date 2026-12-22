-- Monthly average day-ahead price per Nordic bidding zone, from ENTSO-E day-ahead prices held in Ember's BigQuery.
-- Each month's price is the simple average of its hourly prices (15-minute prices are averaged to the hour first).
-- Save the result as nordic_prices.csv for build_data.py.
WITH r AS (
  SELECT MAP_CODE z, DATE_TIME t, RESOLUTION_CODE res, AVG(PRICE) p
  FROM `emb-prod-376511.sources.entsoe_price`
  WHERE MAP_CODE IN ('SE1','SE2','SE3','SE4','NO1','NO2','NO3','NO4','NO5','DK1','DK2','FI')
    AND AREA_TYPE_CODE = 'BZN' AND DATE_TIME >= '2024-11-01' AND PRICE IS NOT NULL
  GROUP BY 1, 2, 3),
h AS (
  SELECT z, DATETIME_TRUNC(t, HOUR) hr,
    COALESCE(AVG(IF(res = 'PT15M', p, NULL)), AVG(IF(res = 'PT60M', p, NULL))) p
  FROM r GROUP BY 1, 2)
SELECT z AS zone, FORMAT_DATETIME('%Y-%m', hr) AS month, ROUND(AVG(p), 3) AS price_eur_mwh, COUNT(*) AS hours, MAX(hr) AS last_hour
FROM h GROUP BY 1, 2 ORDER BY 1, 2
