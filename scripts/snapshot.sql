-- Run by scripts/snapshot.py with the DE-1 warehouse attached as `src` (read-only).
SET TimeZone = 'UTC';

CREATE OR REPLACE TABLE hourly_market AS
SELECT * FROM src.main_gold.gold_hourly_market;

CREATE OR REPLACE TABLE daily_summary AS
SELECT * FROM src.main_gold.gold_daily_summary;

CREATE OR REPLACE TABLE series AS
SELECT * FROM src.main.series_map;

-- Generation only: load, cross-border trading, pumped-storage consumption and the two
-- share series (in %, not MW) are left out, so summing mwh always gives generation.
CREATE OR REPLACE TABLE hourly_generation AS
SELECT timezone('Europe/Berlin', date_trunc('hour', p.ts_utc)::timestamptz) AS hour_berlin,
       p.series_id,
       sum(p.mw) / 4 AS mwh
FROM src.main_silver.silver_power AS p
JOIN src.main.series_map AS s USING (series_id)
WHERE s.category IN ('renewable', 'fossil', 'other')
GROUP BY 1, 2;
