-- Latest value of every series, compared with the same month (or quarter) one year earlier.
-- GUS publishes many series as an index where "same period last year = 100",
-- so for those the percent change is simply value - 100.

WITH ranked AS (
    SELECT
        series_id,
        date,
        value,
        ROW_NUMBER() OVER (PARTITION BY series_id ORDER BY date DESC) AS position
    FROM indicators
),

latest AS (
    SELECT series_id, date, value
    FROM ranked
    WHERE position = 1
)

SELECT
    s.series_id,
    s.name,
    s.category,
    s.unit,
    s.value_type,
    CAST(l.date AS DATE)            AS latest_date,
    l.value                         AS latest_value,
    year_ago.value                  AS value_year_ago,
    CASE
        WHEN s.value_type IN ('index_yoy', 'index_mom') THEN ROUND(l.value - 100, 2)
        WHEN s.value_type = 'level' THEN ROUND(100 * (l.value / year_ago.value - 1), 2)
    END                             AS change_pct
FROM series AS s
JOIN latest AS l
    ON l.series_id = s.series_id
LEFT JOIN indicators AS year_ago
    ON year_ago.series_id = s.series_id
   AND year_ago.date = l.date - INTERVAL 1 YEAR
ORDER BY s.category, s.name;
