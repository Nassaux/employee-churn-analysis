"""
Risk model lifecycle: score active employees at each quarter start, check the scores against
who actually left during the quarter, and retrain on all labelled history.
"""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from pipeline import config as C

NUM, CAT = C.MODEL_FEATURES_NUM, C.MODEL_FEATURES_CAT


def _pipe():
    return Pipeline([("prep", ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), NUM),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CAT)])),
        ("model", LogisticRegression(class_weight="balanced", max_iter=2000))])


def features_at(emp: pd.DataFrame, date: pd.Timestamp) -> pd.DataFrame:
    """Active employees on `date` with their features as known then."""
    a = emp[(emp.hire_dt < date) & (emp.depart_dt.isna() | (emp.depart_dt >= date))].copy()
    a["tenure"] = ((date - a.hire_dt).dt.days / 365.25).round(2)
    a["yrs_in_role"] = (a.yrs_in_role + ((date - a.as_of).dt.days / 365.25).clip(lower=None)).clip(lower=0).round(2)
    return a[["emp_id"] + NUM + CAT]


def training_data() -> pd.DataFrame:
    """2025 baseline (from the notebook's clean data) plus every evaluated quarterly snapshot."""
    base = pd.read_csv(C.ROOT / "data/employee_turnover_clean.csv")
    base = base[base.status_group.isin(["Stayed", "Voluntary"])].rename(columns={"tenure_start": "tenure"})
    parts = [base[NUM + CAT].assign(y=base.voluntary)]
    for f in sorted(C.SNAPSHOTS.glob("*.csv")):
        s = pd.read_csv(f)
        if "left_voluntary" in s:
            s = s[s.exit_type.isin(["Stayed", "Voluntary"])]
            parts.append(s[NUM + CAT].assign(y=s.left_voluntary))
    return pd.concat(parts, ignore_index=True)


def snapshot(quarter_start: pd.Timestamp) -> None:
    """Train on all labelled history, score everyone active at the quarter start."""
    emp = pd.read_csv(C.EMPLOYEES, parse_dates=["hire_dt", "depart_dt", "as_of"])
    train = training_data()
    model = _pipe().fit(train[NUM + CAT], train.y)
    snap = features_at(emp, quarter_start)
    snap["risk"] = model.predict_proba(snap[NUM + CAT])[:, 1].round(4)
    snap["model_trained_on"] = len(train)
    C.SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    snap.to_csv(C.SNAPSHOTS / f"{quarter_start.year}-Q{quarter_start.quarter}.csv", index=False)


def evaluate(quarter_start: pd.Timestamp) -> dict | None:
    """Compare the quarter-start risk scores with who actually left voluntarily during the quarter."""
    f = C.SNAPSHOTS / f"{quarter_start.year}-Q{quarter_start.quarter}.csv"
    if not f.exists():
        return None
    end = quarter_start + pd.offsets.QuarterEnd(0)
    emp = pd.read_csv(C.EMPLOYEES, parse_dates=["depart_dt"]).set_index("emp_id")
    s = pd.read_csv(f)
    left = emp.loc[s.emp_id, "depart_dt"].between(quarter_start, end).values
    s["exit_type"] = np.where(left, emp.loc[s.emp_id, "status_group"].values, "Stayed")
    s["left_voluntary"] = (s.exit_type == "Voluntary").astype(int)
    s.to_csv(f, index=False)
    e = s[s.exit_type.isin(["Stayed", "Voluntary"])]
    top = e.risk >= e.risk.quantile(.8)
    row = {"quarter": f"{quarter_start.year}-Q{quarter_start.quarter}", "employees_scored": len(e),
           "voluntary_exits": int(e.left_voluntary.sum()), "roc_auc": round(roc_auc_score(e.left_voluntary, e.risk), 3),
           "top20_capture": round(e.loc[top, "left_voluntary"].sum() / e.left_voluntary.sum(), 3),
           "trained_on_rows": int(s.model_trained_on.iloc[0])}
    mon = pd.read_csv(C.MODEL_MONITOR) if C.MODEL_MONITOR.exists() else pd.DataFrame()
    if len(mon):
        mon = mon[mon.quarter != row["quarter"]]
    pd.concat([mon, pd.DataFrame([row])], ignore_index=True).to_csv(C.MODEL_MONITOR, index=False)
    return row


def refresh_risk_scores() -> None:
    """Latest quarter-start scores for employees still active, with tiers."""
    latest = sorted(C.SNAPSHOTS.glob("*.csv"))[-1]
    s = pd.read_csv(latest)
    emp = pd.read_csv(C.EMPLOYEES).set_index("emp_id")
    s = s[emp.loc[s.emp_id, "depart_dt"].isna().values].copy()
    hi, med = s.risk.quantile([.9, .7])
    s["risk_tier"] = np.select([s.risk >= hi, s.risk >= med], ["High", "Medium"], "Low")
    s["scored_at"] = latest.stem
    s[["emp_id", "dept", "state", "salary_band", "satisfaction", "risk", "risk_tier", "scored_at"]] \
        .sort_values("risk", ascending=False).to_csv(C.RISK_SCORES, index=False)
