"""
Validates a monthly HR export and loads it into the warehouse.

Checks, in order:
1. Batch level: expected columns present, enough rows. Failure → whole file moved to quarantine/.
2. Exact duplicate rows: removed and counted.
3. Labels: department, state, work arrangement, salary band standardised; unknown values flagged.
4. Row level: valid ID, parseable dates, departure not before hire, no future dates, scores in range.
   Invalid rows → quarantine/<batch>_rejected_rows.csv with the reason. If too many are invalid,
   the whole batch is rejected instead.
5. Load: each employee's record is replaced by the newest one (upsert on emp_id).
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import config as C

WAREHOUSE_COLS = ["emp_id", "dept", "job", "state", "remote", "salary_band", "manager", "mgr_tenure_yrs", "hire_dt",
                  "depart_dt", "status_group", "exit_reason", "perf_rating", "satisfaction", "promotions", "yrs_in_role", "as_of"]


def standardise(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    before = df[["Department", "State", "Remote_Status", "Salary_Band"]].copy()
    df["Department"] = df.Department.str.strip().str.title().replace({"Hr": "HR"})
    df["State"] = df.State.str.strip().str.upper()
    df["Remote_Status"] = (df.Remote_Status.str.strip().str.lower().replace({"onsite": "on-site"})
                           .map({"on-site": "On-site", "hybrid": "Hybrid", "remote": "Remote"}).fillna(df.Remote_Status))
    df["Salary_Band"] = df.Salary_Band.str.strip().str.title()
    fixed = int((before.fillna("") != df[before.columns].fillna("")).any(axis=1).sum())
    return df, fixed


def _log(row: dict) -> None:
    log = pd.read_csv(C.LOAD_LOG) if C.LOAD_LOG.exists() else pd.DataFrame()
    pd.concat([log, pd.DataFrame([row])], ignore_index=True).to_csv(C.LOAD_LOG, index=False)


def ingest(path: Path) -> dict:
    batch = path.stem
    month = batch[:7]
    month_end = pd.Timestamp(month + "-01") + pd.offsets.MonthEnd(0)
    C.QUARANTINE.mkdir(exist_ok=True)
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    res = {"batch": batch, "month": month, "rows_received": len(raw), "duplicates_removed": 0, "labels_fixed": 0,
           "rows_quarantined": 0, "rows_loaded": 0, "new_employees": 0, "departures": 0, "status": "loaded", "issues": ""}

    # 1. batch-level checks
    missing = [c for c in C.RAW_COLUMNS if c not in raw.columns]
    if missing or len(raw) < C.MIN_ROWS:
        res["status"] = "rejected"
        res["issues"] = f"missing columns: {', '.join(missing)}" if missing else f"only {len(raw)} rows"
        shutil.move(str(path), C.QUARANTINE / path.name)
        _log(res)
        return res

    # 2. duplicates
    df = raw.drop_duplicates()
    res["duplicates_removed"] = len(raw) - len(df)

    # 3. labels
    df, res["labels_fixed"] = standardise(df)

    # 4. row-level validation
    df["hire_dt"] = pd.to_datetime(df.Hire_Date, format="%m/%d/%Y", errors="coerce")
    df["depart_dt"] = pd.to_datetime(df.Departure_Date.replace("", None), format="%m/%d/%Y", errors="coerce")
    for c in ["Performance_Rating", "Job_Satisfaction_Score", "Years_in_Current_Role", "Number_of_Promotions", "Manager_Tenure_Years"]:
        df[c] = pd.to_numeric(df[c].replace("", None), errors="coerce")
    checks = {
        "invalid employee ID": ~df.Employee_ID.str.fullmatch(r"EMP\d{5}"),
        "unknown department": ~df.Department.isin(C.DEPARTMENTS),
        "unknown state": ~df.State.isin(C.STATES),
        "unknown work arrangement": ~df.Remote_Status.isin(C.REMOTE),
        "unknown salary band": ~df.Salary_Band.isin(C.BANDS),
        "missing or invalid hire date": df.hire_dt.isna(),
        "departure before hire": df.depart_dt.notna() & (df.depart_dt < df.hire_dt),
        "date after the batch month": (df.hire_dt > month_end) | (df.depart_dt > month_end),
        "satisfaction out of range": df.Job_Satisfaction_Score.notna() & ~df.Job_Satisfaction_Score.between(1, 5),
    }
    reason = pd.Series("", index=df.index)
    for name, mask in checks.items():
        reason = reason.mask(mask.fillna(True) & (reason == ""), name)
    bad = reason != ""
    if bad.mean() > C.MAX_REJECTED_ROW_SHARE:
        res["status"] = "rejected"
        res["issues"] = f"{bad.mean():.0%} of rows invalid (limit {C.MAX_REJECTED_ROW_SHARE:.0%})"
        shutil.move(str(path), C.QUARANTINE / path.name)
        _log(res)
        return res
    if bad.any():
        df.loc[bad, C.RAW_COLUMNS].assign(rejection_reason=reason[bad]).to_csv(C.QUARANTINE / f"{batch}_rejected_rows.csv", index=False)
        res["rows_quarantined"] = int(bad.sum())
        res["issues"] = "; ".join(f"{n} × {k}" for k, n in reason[bad].value_counts().items())
    df = df[~bad].drop_duplicates("Employee_ID", keep="last")

    # 5. upsert
    new = pd.DataFrame({
        "emp_id": df.Employee_ID, "dept": df.Department, "job": df.Job_Title, "state": df.State, "remote": df.Remote_Status,
        "salary_band": df.Salary_Band, "manager": df.Manager_Name, "mgr_tenure_yrs": df.Manager_Tenure_Years,
        "hire_dt": df.hire_dt, "depart_dt": df.depart_dt, "status_group": df.Exit_Type.replace("", None).fillna("Stayed"),
        "exit_reason": df.Reason_for_Departure.replace("", None), "perf_rating": df.Performance_Rating.round(1),
        "satisfaction": df.Job_Satisfaction_Score, "promotions": df.Number_of_Promotions, "yrs_in_role": df.Years_in_Current_Role,
        "as_of": month_end})
    emp = pd.read_csv(C.EMPLOYEES, parse_dates=["hire_dt", "depart_dt", "as_of"])
    res["new_employees"] = int((~new.emp_id.isin(emp.emp_id)).sum())
    res["departures"] = int(new.depart_dt.between(pd.Timestamp(month + "-01"), month_end).sum())
    emp = pd.concat([emp[~emp.emp_id.isin(new.emp_id)], new], ignore_index=True).sort_values("emp_id")
    emp[WAREHOUSE_COLS].to_csv(C.EMPLOYEES, index=False, date_format="%Y-%m-%d")
    res["rows_loaded"] = len(new)
    _log(res)
    record_satisfaction(emp, month)
    return res


def record_satisfaction(emp: pd.DataFrame, month: str) -> None:
    """Average satisfaction of active employees at month end, company-wide and per department."""
    end = pd.Timestamp(month + "-01") + pd.offsets.MonthEnd(0)
    act = emp[(emp.hire_dt <= end) & (emp.depart_dt.isna() | (emp.depart_dt > end))]
    rows = [{"month": month, "dept": "All", "avg_satisfaction": round(act.satisfaction.mean(), 3), "employees": len(act)}]
    rows += [{"month": month, "dept": d, "avg_satisfaction": round(g.satisfaction.mean(), 3), "employees": len(g)}
             for d, g in act.groupby("dept")]
    sat = pd.read_csv(C.SATISFACTION) if C.SATISFACTION.exists() else pd.DataFrame()
    if len(sat):
        sat = sat[sat.month != month]
    pd.concat([sat, pd.DataFrame(rows)], ignore_index=True).to_csv(C.SATISFACTION, index=False)
