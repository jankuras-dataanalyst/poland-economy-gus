-- Which kinds of shops are growing? Real (constant price) retail sales by category.
-- Average year-on-year growth over the last 12 months and over the last 3 months.

WITH retail AS (
    SELECT
        i.series_id,
        s.name,
        i.date,
        i.value - 100 AS growth_pct
    FROM indicators AS i
    JOIN series AS s
        ON s.series_id = i.series_id
    WHERE i.series_id LIKE 'retail_%_real_yoy'
      AND i.series_id <> 'retail_total_real_yoy'
),

newest AS (
    SELECT MAX(date) AS last_date FROM retail
)

SELECT
    REPLACE(r.name, 'Retail sales: ', '')                                        AS category,
    ROUND(AVG(r.growth_pct), 1)                                                  AS avg_growth_last_12m_pct,
    ROUND(AVG(CASE WHEN r.date > n.last_date - INTERVAL 3 MONTH THEN r.growth_pct END), 1)
                                                                                 AS avg_growth_last_3m_pct,
    RANK() OVER (ORDER BY AVG(r.growth_pct) DESC)                                AS rank_12m
FROM retail AS r
CROSS JOIN newest AS n
WHERE r.date > n.last_date - INTERVAL 12 MONTH
GROUP BY r.name
ORDER BY rank_12m;
