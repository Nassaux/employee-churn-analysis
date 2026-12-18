-- 05. Do strong performers stuck in the same role leave more?
SELECT
    CASE WHEN perf_rating >= 3.9 AND yrs_in_role > 3
         THEN 'Strong performer, 3+ years in role'
         ELSE 'Everyone else' END                    AS segment,
    COUNT(*)                                          AS employees,
    ROUND(100.0 * AVG(voluntary), 1)                  AS voluntary_rate_pct,
    ROUND(AVG(satisfaction), 2)                       AS avg_satisfaction
FROM clean
GROUP BY 1
ORDER BY voluntary_rate_pct DESC;
