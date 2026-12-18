-- 02. Quarterly turnover rate by exit type (clean data)
-- Rate = departures in the quarter / headcount at the start of the quarter
WITH quarters AS (
    SELECT * FROM (VALUES
        (1, DATE '2025-01-01'), (2, DATE '2025-04-01'),
        (3, DATE '2025-07-01'), (4, DATE '2025-10-01')) AS q(quarter, q_start)
),
headcount AS (
    SELECT q.quarter, COUNT(*) AS headcount_start
    FROM quarters q
    JOIN clean e
      ON e.hire_dt < q.q_start
     AND (e.depart_dt IS NULL OR e.depart_dt >= q.q_start)
    GROUP BY q.quarter
),
exits AS (
    SELECT
        CAST(depart_q AS INT)                                  AS quarter,
        COUNT(*)                                               AS departures,
        COUNT(*) FILTER (WHERE status_group = 'Voluntary')     AS voluntary,
        COUNT(*) FILTER (WHERE status_group = 'Involuntary')   AS involuntary,
        COUNT(*) FILTER (WHERE status_group = 'Retirement')    AS retirement
    FROM clean
    WHERE depart_dt IS NOT NULL
    GROUP BY 1
)
SELECT
    'Q' || h.quarter                                        AS quarter,
    h.headcount_start,
    x.departures,
    ROUND(100.0 * x.voluntary   / h.headcount_start, 2)     AS voluntary_rate_pct,
    ROUND(100.0 * x.involuntary / h.headcount_start, 2)     AS involuntary_rate_pct,
    ROUND(100.0 * x.retirement  / h.headcount_start, 2)     AS retirement_rate_pct,
    ROUND(100.0 * x.departures  / h.headcount_start, 2)     AS total_rate_pct
FROM headcount h
JOIN exits x USING (quarter)
ORDER BY h.quarter;
