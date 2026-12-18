"""Shared settings for the monthly turnover pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCOMING = ROOT / "incoming"            # monthly HR exports land here (raw, messy)
QUARANTINE = ROOT / "quarantine"        # rejected batches and rejected rows
WAREHOUSE = ROOT / "warehouse"          # clean tables (CSV, queryable with DuckDB)
DOCS = ROOT / "docs"                    # GitHub Pages dashboard

EMPLOYEES = WAREHOUSE / "employees.csv"             # one row per employee, latest known state
LOAD_LOG = WAREHOUSE / "load_log.csv"               # one row per batch processed
SATISFACTION = WAREHOUSE / "satisfaction_monthly.csv"
KPI_MONTHLY = WAREHOUSE / "kpi_monthly.csv"
KPI_DEPT = WAREHOUSE / "kpi_dept_monthly.csv"
KPI_STATE = WAREHOUSE / "kpi_state_quarterly.csv"
MODEL_MONITOR = WAREHOUSE / "model_monitor.csv"
RISK_SCORES = WAREHOUSE / "risk_scores.csv"
ALERTS = WAREHOUSE / "alerts.csv"
NEW_ALERTS = WAREHOUSE / "new_alerts.json"          # alerts raised by the latest run (turned into GitHub issues)
SNAPSHOTS = WAREHOUSE / "snapshots"                 # active employees' features at each quarter start

RAW_COLUMNS = ["Employee_ID", "Name", "Department", "Job_Title", "State", "Hire_Date", "Departure_Date", "Status",
               "Tenure_Years", "Years_in_Current_Role", "Performance_Rating", "Job_Satisfaction_Score",
               "Number_of_Promotions", "Salary_Band", "Remote_Status", "Manager_Name", "Manager_Tenure_Years",
               "Exit_Type", "Reason_for_Departure"]
DEPARTMENTS = ["Customer Success", "Engineering", "Finance", "HR", "Marketing", "Operations", "Sales"]
STATES = ["AZ", "CA", "CO", "FL", "GA", "IL", "MA", "MD", "MI", "MO", "NC", "NJ", "NY", "OH", "PA", "TN", "TX", "VA", "WA", "WI"]
BANDS = ["Entry", "Mid", "Senior", "Executive"]
REMOTE = ["On-site", "Hybrid", "Remote"]

# ---- data-quality rules
MAX_DUPLICATE_SHARE = .05      # warn above this share of duplicate rows
MAX_REJECTED_ROW_SHARE = .10   # reject the whole batch above this share of invalid rows
MIN_ROWS = 50                  # a monthly export smaller than this is suspicious → reject

# ---- business alert rules
TARGET_VOLUNTARY_12M = .14     # company target: rolling 12-month voluntary turnover
DEPT_SPIKE_FACTOR = 1.75       # department month vs the higher of its trailing 12-month average and the same month last year
DEPT_SPIKE_MIN_EXITS = 12
STATE_SPIKE_FACTOR = 1.4       # state quarter vs the higher of its trailing 4-quarter average and the same quarter last year
STATE_SPIKE_MIN_EXITS = 15
SATISFACTION_DROP = .25        # drop in a department's average satisfaction between two pulse surveys
MODEL_MIN_AUC = .65            # quarterly model check

MODEL_FEATURES_NUM = ["satisfaction", "perf_rating", "tenure", "yrs_in_role", "promotions", "mgr_tenure_yrs"]
MODEL_FEATURES_CAT = ["dept", "salary_band", "remote", "state"]
