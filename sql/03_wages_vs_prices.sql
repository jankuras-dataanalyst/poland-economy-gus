-- Did wages keep up with prices?
--
-- GUS gives consumer prices only as changes ("previous month = 100").
-- To get a price LEVEL we chain the monthly changes together:
--     price level = product of all monthly changes so far
-- SQL has no PRODUCT() function, so we use the logarithm trick:
--     product(x) = exp(sum(ln(x)))
-- The result is a price index where January 2010 = 100.

WITH monthly AS (
    SELECT
        date,
        MAX(CASE WHEN series_id = 'wage'          THEN value END) AS wage_pln,
        MAX(CASE WHEN series_id = 'cpi_mom'       THEN value END) AS cpi_mom,
        MAX(CASE WHEN series_id = 'wage_yoy'      THEN value END) AS wage_yoy,
        MAX(CASE WHEN series_id = 'cpi_yoy'       THEN value END) AS cpi_yoy,
        MAX(CASE WHEN series_id = 'real_wage_yoy' THEN value END) AS real_wage_yoy_gus
    FROM indicators
    WHERE series_id IN ('wage', 'cpi_mom', 'wage_yoy', 'cpi_yoy', 'real_wage_yoy')
    GROUP BY date
),

running_total AS (
    SELECT
        *,
        SUM(LN(cpi_mom / 100)) OVER (ORDER BY date)         AS log_change_so_far,
        FIRST_VALUE(LN(cpi_mom / 100)) OVER (ORDER BY date) AS log_change_first_month
    FROM monthly
    WHERE cpi_mom IS NOT NULL
),

with_price_level AS (
    SELECT
        *,
        -- the first month is the base (= 100), so its own change is taken out
        100 * EXP(log_change_so_far - log_change_first_month) AS price_level
    FROM running_total
)

SELECT
    CAST(date AS DATE)                                      AS date,
    wage_pln,
    ROUND(price_level, 2)                                   AS price_level_jan2010_100,
    -- the wage expressed in January 2010 prices
    ROUND(wage_pln / price_level * 100, 0)                  AS wage_in_2010_prices,
    ROUND(wage_yoy - 100, 1)                                AS wage_growth_pct,
    ROUND(cpi_yoy - 100, 1)                                 AS inflation_pct,
    -- our own calculation of real wage growth ...
    ROUND((wage_yoy / cpi_yoy) * 100 - 100, 1)              AS real_wage_growth_pct,
    -- ... and the number published by GUS, to check that they agree
    ROUND(real_wage_yoy_gus - 100, 1)                       AS real_wage_growth_pct_gus
FROM with_price_level
ORDER BY date;
