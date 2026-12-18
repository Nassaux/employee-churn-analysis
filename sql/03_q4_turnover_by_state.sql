-- 03. Q4 2025 voluntary turnover by state, compared with what the state's department mix predicts
WITH active_oct AS (                       -- everyone employed on 1 October
    SELECT *,
           CASE WHEN depart_q = 4 AND status_group = 'Voluntary' THEN 1 ELSE 0 END AS q4_vol
    FROM clean
    WHERE hire_dt < DATE '2025-10-01'
      AND (depart_dt IS NULL OR depart_dt >= DATE '2025-10-01')
),
dept_rate AS (                             -- Q4 voluntary rate per department, company-wide
    SELECT dept, AVG(q4_vol) AS dept_q4_rate
    FROM active_oct
    GROUP BY dept
)
SELECT
    a.state,
    COUNT(*)                                          AS headcount_1_oct,
    SUM(a.q4_vol)                                     AS q4_voluntary_exits,
    ROUND(100.0 * AVG(a.q4_vol), 1)                   AS q4_voluntary_rate_pct,
    ROUND(100.0 * AVG(d.dept_q4_rate), 1)             AS expected_from_dept_mix_pct,
    ROUND(AVG(a.q4_vol) / AVG(d.dept_q4_rate), 2)     AS actual_vs_expected
FROM active_oct a
JOIN dept_rate d USING (dept)
GROUP BY a.state
ORDER BY actual_vs_expected DESC;
