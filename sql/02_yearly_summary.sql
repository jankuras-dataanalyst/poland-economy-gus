-- One row per series and year: average, lowest and highest value.
-- Only complete years are kept (12 months, or 4 quarters for GDP).

SELECT
    i.series_id,
    s.name,
    s.category,
    s.unit,
    YEAR(i.date)                AS year,
    COUNT(*)                    AS periods,
    ROUND(AVG(i.value), 2)      AS average_value,
    MIN(i.value)                AS lowest_value,
    MAX(i.value)                AS highest_value
FROM indicators AS i
JOIN series AS s
    ON s.series_id = i.series_id
GROUP BY i.series_id, s.name, s.category, s.unit, s.frequency, YEAR(i.date)
HAVING (s.frequency = 'M' AND COUNT(*) = 12)
    OR (s.frequency = 'Q' AND COUNT(*) = 4)
ORDER BY i.series_id, year;
