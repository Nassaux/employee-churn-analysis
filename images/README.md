# Chart gallery

All charts from the project in one place. Each one is explained in context in the [notebook](../Q4_Employee_Turnover_Analysis.ipynb); the dashboard screenshots come from the [live dashboard](https://nassaux.github.io/employee-churn-analysis/).

## Executive summary
![Executive summary](00_executive_summary.png)

## 2025 analysis (notebook)
**Quarterly turnover by exit type:** Q4 turnover was 7.3% vs 4.6% on average in Q1–Q3.
![Quarterly turnover](01_quarterly_turnover.png)

**Voluntary turnover by satisfaction:** from 42% for scores of 2 or less to 3% above 4.
![Turnover by satisfaction](02_turnover_by_satisfaction.png)

**Voluntary turnover by department, with 95% confidence intervals:** Sales and Customer Success well above average.
![Department turnover](03_department_turnover.png)

**Department × salary band:** entry-level roles are the weak spot everywhere; entry-level Sales is highest (22%).
![Department × salary band](04_department_salary_heatmap.png)

**Q4 voluntary turnover by state:** Texas and California lead.
![Q4 by state](05_q4_turnover_by_state.png)

**Salary band, work arrangement and tenure:** entry level, on-site staff and the first two years leave most.
![Band, remote, tenure](06_band_remote_tenure.png)

**Career stagnation:** strong performers stuck 3+ years in the same role leave at 20% vs 13%.
![Career stagnation](07_career_stagnation.png)

**Managers:** team turnover vs team satisfaction; 4 managers flagged after correcting for multiple tests.
![Managers](08_manager_turnover.png)

## Modelling (notebook)
**Decision tree:** first three levels; the top splits are all satisfaction.
![Decision tree](09_decision_tree.png)

**Feature importance:** random forest built-in importances next to permutation importance.
![Feature importance](10_feature_importance.png)

**Model comparison:** ROC curves and confusion matrices for logistic regression, decision tree and random forest.
![Model comparison](11_model_comparison.png)

## Live dashboard
**Turnover Overview**
![Turnover Overview](dashboard_overview.png)

**Departments & States**
![Departments & States](dashboard_departments_states.png)

**Risk Model**
![Risk Model](dashboard_risk_model.png)

**Data Health & Alerts**
![Data Health & Alerts](dashboard_data_health.png)

## Executive summary charts
![Quarterly turnover (summary)](summary_quarterly_turnover.png)
![Turnover by satisfaction (summary)](summary_turnover_by_satisfaction.png)
