-- 06. Manager watchlist: teams of 8+ with voluntary turnover at least twice the company rate
-- (A screening list only: the notebook tests these statistically before flagging anyone.)
WITH company AS (SELECT AVG(voluntary) AS rate FROM clean),
teams AS (
    SELECT manager,
           ANY_VALUE(dept)          AS dept,
           COUNT(*)                 AS team_size,
           SUM(voluntary)           AS voluntary_exits,
           AVG(voluntary)           AS team_rate,
           AVG(satisfaction)        AS team_satisfaction
    FROM clean
    GROUP BY manager
    HAVING COUNT(*) >= 8
)
SELECT manager, dept, team_size, voluntary_exits,
       ROUND(100.0 * team_rate, 1)        AS team_voluntary_rate_pct,
       ROUND(team_satisfaction, 2)        AS team_satisfaction
FROM teams, company
WHERE team_rate >= 2 * company.rate
ORDER BY team_rate DESC, team_size DESC
LIMIT 15;
