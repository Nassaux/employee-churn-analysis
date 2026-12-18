# Employee Churn Analysis: Q4 2025 Turnover

**Why did 20% of a 12,000-person company leave in 2025, why did Q4 spike, and what should change in hiring?**
Messy 15,000-row HR export → cleaning → statistics → SQL → decision tree, random forest and logistic regression → one-page executive summary.

**Main result:** voluntary turnover is driven by job satisfaction above all (42% of people scoring ≤ 2 left vs 3% above 4). It concentrates in entry-level Sales and Customer Success roles, among strong performers stuck in their role, and in Texas and California.

`Python` · `pandas` · `scikit-learn` · `SciPy` · `SQL (DuckDB)` · `matplotlib / seaborn` · `Jupyter`

**Read:** [Step-by-step notebook](Q4_Employee_Turnover_Analysis.ipynb) · [Executive summary (PDF)](Q4_Turnover_Executive_Summary.pdf) · [SQL queries](sql/)

![Executive summary](images/00_executive_summary.png)

---

## The brief
From a job posting:
> Analyze our employee turnover; the insights will help us make informed decisions for future hiring.
> Deliverables: analyze fourth-quarter data state-by-state · provide insights for data-driven decisions · prepare a report with findings.

The brief mentions "sales data", but the data is an HR file, so I treated it as **Q4 2025 turnover, state by state, to guide hiring**, set against the full year.

## The data
The posting came with a 150-row fictitious sample ([`data/original_sample_150_rows.csv`](data/original_sample_150_rows.csv)). To practise a full workflow at a realistic scale, I generated a **synthetic 15,000-row dataset with the same columns** ([`data/generate_data.py`](data/generate_data.py)). It contains deliberate problems to clean:

| Issue | Found | Fix |
|---|---|---|
| Exact duplicate rows | 3,000 (20%) | Removed → 12,000 employees |
| Department spellings | 27 for 7 departments | Standardised |
| Remote status / state spellings | 7 for 3 / 39 for 20 | Standardised |
| Departure before hire date | 12 rows | Removed |
| Missing performance ratings | 188, all recent hires not yet reviewed | Kept, imputed in the model pipeline |
| Missing satisfaction scores | ~1.5%, survey non-response | Kept, imputed in the model pipeline |

*Transparency note: the patterns in the data come from the generator. The notebook treats the file as if received from a client and recovers them from the data alone.*

## Key findings

**1. About 20% of staff left in 2025, and Q4 was the worst quarter:** 7.3% turnover vs 4.6% on average in Q1–Q3.

![Quarterly turnover](images/01_quarterly_turnover.png)

**2. 69% of exits were voluntary, and job satisfaction is the dominant driver.** Voluntary turnover falls from 42% for scores of 2 or less to 3% above 4.

![Turnover by satisfaction](images/02_turnover_by_satisfaction.png)

**3. Where it concentrates:** Sales and Customer Success, especially at entry level.

![Department × salary band](images/04_department_salary_heatmap.png)

**4. Good performers are leaving.** Strong performers (3.9+) stuck more than 3 years in the same role leave at 20% vs 13%.

![Career stagnation](images/07_career_stagnation.png)

**5. Q4 by state (the brief's deliverable):** Texas and California led Q4, 40–45% above what their department mix predicts.

![Q4 by state](images/05_q4_turnover_by_state.png)

**6. Managers:** after correcting for testing 775 managers at once, 4 stand out, with 55% voluntary turnover and team satisfaction around 2.0.

![Managers](images/08_manager_turnover.png)

## Modelling: decision tree vs random forest
Same workflow as my [Salifort Motors capstone](https://github.com/Nassaux/Employee-Churn-Prediction): scikit-learn pipelines (`ColumnTransformer`, `OneHotEncoder`, imputation), a stratified 80/20 split, logistic regression as baseline, then a decision tree and a random forest tuned with `GridSearchCV`, and an `evaluate_model()` function to score each model on training and test data. The notebook explains in plain words how each model works and how to read each metric.

The decision tree's first splits are all satisfaction, then time in role and tenure: rules HR can apply without a model.

![Decision tree](images/09_decision_tree.png)

Feature importances agree across methods: satisfaction is far ahead of everything else.

![Feature importance](images/10_feature_importance.png)

| Model | Train ROC-AUC | Test ROC-AUC | Test PR-AUC | Test recall |
|---|---|---|---|---|
| Logistic regression | 0.76 | **0.75** | 0.33 | 0.68 |
| Decision tree (tuned) | 0.74 | 0.71 | 0.27 | 0.75 |
| Random forest (tuned) | 0.82 | 0.74 | **0.35** | 0.64 |

![Model comparison](images/11_model_comparison.png)

**Model choice.** The selection rule was set before looking at results: the best test PR-AUC among models whose train–test gap is under 0.05. The random forest still overfits slightly (0.82 vs 0.74), so **logistic regression** is selected: same accuracy on unseen data, easier to explain. Scores of ~0.75 are realistic for HR data. Salifort's 0.98 reflects an unusually easy dataset.

**In practice:** focusing on the 20% of employees with the highest risk scores reaches 48% of future voluntary leavers. Every current employee is scored using out-of-fold predictions ([`outputs/active_employee_risk_scores.csv`](outputs/active_employee_risk_scores.csv); 665 in the high-risk tier).

## SQL
The key checks and KPIs are also written in SQL ([`sql/`](sql/)) and run with DuckDB directly on the CSV files: data-quality checks on the raw export, quarterly turnover using a range join for headcount, Q4 by state against the department-mix expectation, a `PIVOT` by department and salary band, and a manager watchlist. Results match the notebook.

## Recommendations for future hiring
1. **Plan for the Q4 peak:** open pipelines for Sales and Customer Success in Q3; time retention bonuses after year-end.
2. **Invest in the first two years:** realistic job previews, structured onboarding, 6- and 12-month check-ins.
3. **Review entry-level offers** in Sales and Customer Success, and benchmark pay in California, Texas and Washington.
4. **Build visible career paths:** a promotion review for strong performers after 3 years in role.
5. **Track satisfaction quarterly** and use risk scores to prioritise stay interviews, never to judge individuals.
6. **Coach the flagged managers** and fix the HR export at the source.

## If this were real data
1. **Validate the data with HR:** where the duplicates come from, how exit reasons are recorded, whether satisfaction is measured the same way in every team.
2. **Compare Q4 with previous years** to confirm the peak is seasonal, and match it against bonus dates and restructuring.
3. **Talk to people:** interview a few leavers and members of the flagged managers' teams to understand the "why" behind the numbers.
4. **Pilot before rolling out:** e.g. promotion reviews in one department, then compare its turnover with similar departments.
5. **Track a short KPI set every quarter:** voluntary turnover (overall, Sales, Customer Success, first-year hires), average satisfaction, and stay interviews held with high-risk employees.
6. **Re-train and re-check the model each quarter,** and keep it out of performance and pay decisions.

## Methods
| Area | What's used |
|---|---|
| Cleaning | Duplicate removal, label standardisation, date validation, missing-value analysis, IQR outlier check |
| Turnover metrics | Quarterly rates on start-of-quarter headcount, exit-type split, department-mix-adjusted state comparison |
| Statistics | Wilson confidence intervals, chi-square, Mann-Whitney U with effect sizes, binomial tests with Benjamini-Hochberg correction |
| SQL | DuckDB: CTEs, range join, `FILTER` aggregates, `PIVOT`, `STRING_AGG` |
| Modelling | Pipelines, logistic regression, decision tree and random forest with `GridSearchCV`, ROC-AUC / PR-AUC, confusion matrices, overfitting check, built-in and permutation importance, out-of-fold risk scoring, lift table |
| Business | Illustrative cost of turnover (stated assumptions), hiring recommendations |

## Run it
```bash
pip install -r requirements.txt
python data/generate_data.py        # optional: regenerate the raw dataset
jupyter notebook Q4_Employee_Turnover_Analysis.ipynb   # also writes the clean CSV and risk scores
python sql/run_queries.py           # run the SQL queries
python build_summary.py             # rebuild the executive summary PDF
```

## Files
| Path | What it is |
|---|---|
| `Q4_Employee_Turnover_Analysis.ipynb` | Full analysis, 19 steps, with outputs |
| `Q4_Turnover_Executive_Summary.pdf` | One-page summary for leadership |
| `data/employee_turnover_data_15k.csv` | Synthetic raw export (with duplicates and errors) |
| `data/employee_turnover_clean.csv` | Cleaned dataset (11,988 employees), ready for SQL or BI tools |
| `data/generate_data.py` | Generator for the synthetic dataset |
| `data/original_sample_150_rows.csv` | Sample from the original brief |
| `sql/` | SQL queries, runner and results |
| `outputs/active_employee_risk_scores.csv` | Risk score and tier for each current employee |
| `images/` | Charts exported from the notebook and the summary |
| `build_summary.py` | Builds the summary PDF and its charts |

*Author: Antoine Nassaux*
