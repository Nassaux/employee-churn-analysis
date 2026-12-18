# SQL queries

The key checks and KPIs from the notebook, written in SQL and run with [DuckDB](https://duckdb.org/) directly on the CSV files (no database setup needed). Results match the notebook.

| Query | What it answers | Data |
|---|---|---|
| [`01_data_quality_checks.sql`](01_data_quality_checks.sql) | How many duplicate rows, label spellings and impossible dates? | raw export |
| [`02_quarterly_turnover.sql`](02_quarterly_turnover.sql) | Turnover rate per quarter and exit type (headcount at quarter start) | clean |
| [`03_q4_turnover_by_state.sql`](03_q4_turnover_by_state.sql) | Q4 voluntary turnover by state vs what its department mix predicts | clean |
| [`04_department_salary_band.sql`](04_department_salary_band.sql) | Voluntary turnover by department × salary band (`PIVOT`) | clean |
| [`05_career_stagnation.sql`](05_career_stagnation.sql) | Do strong performers stuck in their role leave more? | clean |
| [`06_manager_watchlist.sql`](06_manager_watchlist.sql) | Teams of 8+ with at least twice the company's voluntary rate | clean |

SQL features used: CTEs, `FILTER` aggregates, conditional `CASE`, a range join for headcount, `PIVOT`, `STRING_AGG`, date parsing.

**Run them** (from the repo root):
```bash
pip install duckdb tabulate
python sql/run_queries.py      # writes each result to sql/results/*.md
```
Results: [`results/`](results/)
