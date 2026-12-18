-- 04. 2025 voluntary turnover by department and salary band (pivot)
PIVOT (
    SELECT dept, salary_band, voluntary FROM clean
)
ON salary_band IN ('Entry', 'Mid', 'Senior', 'Executive')
USING ROUND(100.0 * AVG(voluntary), 1)
GROUP BY dept
ORDER BY dept;
