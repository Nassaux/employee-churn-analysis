"""
Simulates the HR system: writes next month's raw export to incoming/YYYY-MM.csv.

In a real setup this file would come from the HR system (an SFTP drop, an API pull, an emailed
export). Here it's synthetic, so the pipeline can run every month. The export contains every
employee record that changed during the month: new hires, departures, promotions and, in
pulse-survey months (Mar, Jun, Sep, Dec), every active employee's new satisfaction score.
Like real exports, it is messy: duplicate rows, inconsistent labels, the odd impossible date.

Built-in storyline (so the monitoring has something to catch):
- June 2026: a Customer Success reorganisation hits satisfaction, then turnover.
- From Q3 2026: a competitor hiring in Texas raises voluntary exits there.
- April 2026: an export glitch duplicates ~9% of rows.
- August 2026: the HR system ships a broken export (renamed column) and resends it.
- Every Q4: the seasonal peak seen in 2025.
"""
from __future__ import annotations

import hashlib
import sys

import numpy as np
import pandas as pd

from pipeline.config import BANDS, DEPARTMENTS, EMPLOYEES, INCOMING, RAW_COLUMNS, ROOT

TITLES = {
    "Sales": ["Sales Development Rep", "Account Executive", "Sales Executive", "Sales Manager"],
    "Customer Success": ["Support Specialist", "CSM", "Customer Success Manager", "Support Manager"],
    "Engineering": ["Junior Engineer", "DevOps Engineer", "Senior Engineer", "Engineering Manager"],
    "Operations": ["Operations Coordinator", "Supply Chain Analyst", "Process Analyst", "Operations Manager"],
    "Marketing": ["Marketing Coordinator", "Content Strategist", "Growth Marketing Manager", "Marketing Manager"],
    "Finance": ["Accountant", "Financial Analyst", "Controller", "Finance Manager"],
    "HR": ["HR Coordinator", "Recruiter", "People Operations Manager", "HR Manager"],
}
DEPT_EFFECT = {"Sales": .40, "Customer Success": .35, "Engineering": -.15, "Operations": .05,
               "Marketing": .10, "Finance": -.25, "HR": 0.0}
HOT_MARKETS = {"CA": .45, "TX": .35, "WA": .40, "NY": .15}
SEASON = {1: 1.0, 2: .9, 3: .95, 4: 1.0, 5: .95, 6: 1.0, 7: .9, 8: .85, 9: .9, 10: 1.45, 11: 1.5, 12: 1.6}
BROKEN_MONTHS = {"2026-08"}   # export with a renamed column
GLITCH_MONTHS = {"2026-04"}   # export with many duplicate rows
FIRST = ["James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda", "David", "Elizabeth", "Daniel",
         "Lisa", "Matthew", "Nancy", "Anthony", "Ashley", "Kevin", "Amanda", "Luis", "Ana", "Carlos", "Sofia", "Wei",
         "Mei", "Raj", "Priya", "Omar", "Fatima", "Diego", "Camila", "Kenji", "Yuki", "Emily", "Joshua", "Sarah"]
LAST = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Lopez",
        "Wilson", "Anderson", "Taylor", "Moore", "Lee", "Perez", "Thompson", "White", "Harris", "Clark", "Lewis",
        "Walker", "Young", "King", "Nguyen", "Hill", "Flores", "Green", "Patel", "Kim", "Chen", "Singh", "Khan"]


def _name(emp_id: str) -> str:
    h = int(hashlib.md5(emp_id.encode()).hexdigest(), 16)
    return f"{FIRST[h % len(FIRST)]} {LAST[(h // 97) % len(LAST)]}"


def _fmt(d) -> str:
    return "" if pd.isna(d) else f"{d.month}/{d.day}/{d.year}"


def simulate(month: str) -> list:
    start = pd.Timestamp(month + "-01")
    end = start + pd.offsets.MonthEnd(0)
    rng = np.random.default_rng(int(start.strftime("%Y%m")))
    emp = pd.read_csv(EMPLOYEES, parse_dates=["hire_dt", "depart_dt", "as_of"])
    names = pd.read_csv(ROOT / "data/employee_turnover_data_15k.csv", usecols=["Employee_ID", "Name"]).drop_duplicates("Employee_ID")
    name_map = dict(zip(names.Employee_ID, names.Name))

    act = emp[emp.depart_dt.isna() & (emp.hire_dt < start)].copy()
    act["tenure"] = (start - act.hire_dt).dt.days / 365.25
    act["yrs_in_role"] = act.yrs_in_role + (start - act.as_of).dt.days.clip(lower=0) / 365.25
    changed = pd.Series(False, index=act.index)

    # ---- quarterly pulse survey: everyone's satisfaction is re-measured
    if start.month in (3, 6, 9, 12):
        s = act.satisfaction.fillna(3.4)
        shift = np.zeros(len(act))
        if month == "2026-06":
            shift += np.where(act.dept == "Customer Success", -.95, 0)         # reorg
        if month == "2026-09":
            shift += np.where(act.dept == "Customer Success", .2, 0)           # partial recovery
        act["satisfaction"] = np.clip(s + .12 * (3.45 - s) + rng.normal(0, .35, len(act)) + shift, 1, 5).round(1)
        changed[:] = True

    # ---- exits (monthly probabilities from annual hazards, with seasonality)
    stagnant = (act.yrs_in_role > 3) & (act.perf_rating.fillna(3.4) >= 3.9)
    tx_boost = np.where((act.state == "TX") & (start >= pd.Timestamp("2026-07-01")), .85, 0)
    reorg = np.where((act.dept == "Customer Success") & (start >= pd.Timestamp("2026-06-01")) & (start < pd.Timestamp("2026-10-01")), .35, 0)
    lv = (-2.85 - 1.05 * (act.satisfaction.fillna(3.4) - 3.3) + .55 * stagnant + .45 * (act.tenure < 2)
          + .35 * (act.salary_band == "Entry") + .30 * (act.remote == "On-site") + act.dept.map(DEPT_EFFECT)
          + act.state.map(HOT_MARKETS).fillna(0) + tx_boost + reorg - .25 * (act.promotions > 2) + rng.normal(0, .6, len(act)))
    li = -3.6 - 1.25 * (act.perf_rating.fillna(3.45) - 3.45) + rng.normal(0, .4, len(act))
    lr = np.where(act.tenure > 10, -2.4, -6.0) + .15 * (act.tenure - 10).clip(lower=0)
    to_month = lambda logit, f: 1 - (1 - 1 / (1 + np.exp(-logit))) ** (f / 12)
    p = np.column_stack([to_month(lv, SEASON[start.month]), to_month(li, SEASON[start.month] * 1.1), to_month(lr, 1)])
    u = rng.random(len(act))
    etype = np.select([u < p[:, 0], u < p[:, 0] + p[:, 1], u < p[:, :3].sum(1)], ["Voluntary", "Involuntary", "Retirement"], "")
    leaving = etype != ""
    act.loc[leaving, "depart_dt"] = start + pd.to_timedelta(rng.integers(0, end.day, leaving.sum()), "D")
    act.loc[leaving, "status_group"] = etype[leaving]

    def reason(r, stag):
        if r.status_group == "Retirement":
            return "Retirement"
        if r.status_group == "Involuntary":
            return rng.choice(["Performance", "Restructuring", "Policy violation"], p=[.6, .3, .1])
        o = {"Better opportunity": 1.0, "Relocation": .7, "Career change": .6, "Low pay": .5, "Work-life balance": .5,
             "Lack of growth": .4, "Management issues": .3, "Company culture": .3}
        if stag: o["Lack of growth"] += 2.2
        if r.satisfaction < 2.3: o["Management issues"] += 1.5; o["Company culture"] += .8
        if r.salary_band == "Entry": o["Low pay"] += 1.0
        if r.dept == "Customer Success" and start >= pd.Timestamp("2026-06-01"): o["Company culture"] += 1.2
        if r.state == "TX" and start >= pd.Timestamp("2026-07-01"): o["Better opportunity"] += 1.5
        k, w = list(o), np.array(list(o.values()))
        return rng.choice(k, p=w / w.sum())
    act.loc[leaving, "exit_reason"] = [reason(r, s) for (_, r), s in zip(act[leaving].iterrows(), stagnant[leaving])]
    changed |= leaving

    # ---- promotions
    promo = (~leaving) & (act.perf_rating.fillna(0) >= 3.6) & (act.yrs_in_role > 1) & (rng.random(len(act)) < .012)
    bi = act.loc[promo, "salary_band"].map({b: i for i, b in enumerate(BANDS)}).clip(upper=2) + 1
    act.loc[promo, "salary_band"] = [BANDS[i] for i in bi]
    act.loc[promo, "job"] = [TITLES[d][i] for d, i in zip(act.loc[promo, "dept"], bi)]
    act.loc[promo, "promotions"] += 1
    act.loc[promo, "yrs_in_role"] = 0
    changed |= promo

    # ---- new hires (backfill leavers plus slow growth)
    n_new = int(leaving.sum() * rng.uniform(.9, 1.15)) + 15
    next_id = int(emp.emp_id.str[3:].astype(int).max()) + 1
    mix = emp.dept.value_counts(normalize=True)
    st_mix = emp.state.value_counts(normalize=True)
    new = pd.DataFrame({"emp_id": [f"EMP{next_id + i:05d}" for i in range(n_new)],
                        "dept": rng.choice(mix.index, n_new, p=mix.values),
                        "state": rng.choice(st_mix.index, n_new, p=st_mix.values),
                        "remote": rng.choice(["On-site", "Hybrid", "Remote"], n_new, p=[.38, .37, .25]),
                        "salary_band": rng.choice(BANDS, n_new, p=[.6, .28, .1, .02])})
    new["job"] = [TITLES[d][BANDS.index(b)] for d, b in zip(new.dept, new.salary_band)]
    mgrs = act.groupby(["dept", "state"]).manager.agg(list).to_dict()
    mgr_ten = emp.drop_duplicates("manager").set_index("manager").mgr_tenure_yrs.to_dict()
    new["manager"] = [rng.choice(mgrs.get((d, s), act.loc[act.dept == d, "manager"].tolist())) for d, s in zip(new.dept, new.state)]
    new["mgr_tenure_yrs"] = new.manager.map(mgr_ten)
    new["hire_dt"] = start + pd.to_timedelta(rng.integers(0, end.day, n_new), "D")
    new = new.assign(depart_dt=pd.NaT, status_group="Stayed", exit_reason=None, perf_rating=np.nan,
                     satisfaction=np.clip(rng.normal(3.7, .6, n_new), 1, 5).round(1), promotions=0, yrs_in_role=0.0, tenure=0.0)

    # ---- assemble the raw export
    rows = pd.concat([act[changed], new], ignore_index=True)
    end_dt = rows.depart_dt.fillna(end)
    raw = pd.DataFrame({
        "Employee_ID": rows.emp_id, "Name": [name_map.get(i, _name(i)) for i in rows.emp_id], "Department": rows.dept,
        "Job_Title": rows.job, "State": rows.state, "Hire_Date": rows.hire_dt.map(_fmt), "Departure_Date": rows.depart_dt.map(_fmt),
        "Status": np.where(rows.depart_dt.notna(), "Departed", "Active"),
        "Tenure_Years": ((end_dt - rows.hire_dt).dt.days / 365.25).round(2),
        "Years_in_Current_Role": (rows.yrs_in_role + (end_dt - start).dt.days / 365.25).round(2),
        "Performance_Rating": rows.perf_rating, "Job_Satisfaction_Score": rows.satisfaction,
        "Number_of_Promotions": rows.promotions.astype(int), "Salary_Band": rows.salary_band, "Remote_Status": rows.remote,
        "Manager_Name": rows.manager, "Manager_Tenure_Years": rows.mgr_tenure_yrs.astype(int),
        "Exit_Type": rows.status_group.where(rows.status_group != "Stayed"), "Reason_for_Departure": rows.exit_reason})[RAW_COLUMNS]

    # ---- the usual mess
    def mess(df):
        idx = rng.choice(df.index, int(len(df) * .03), replace=False)
        df.loc[idx, "Department"] = [rng.choice([s.lower(), s.upper(), s + " "]) for s in df.loc[idx, "Department"]]
        idx = rng.choice(df.index, int(len(df) * .02), replace=False)
        df.loc[idx, "Remote_Status"] = [{"On-site": "Onsite", "Hybrid": "hybrid", "Remote": "Remote "}[s] for s in df.loc[idx, "Remote_Status"]]
        left_idx = df.index[df.Departure_Date != ""]
        if len(left_idx) and rng.random() < .6:                                    # departure-before-hire entry errors
            bad = rng.choice(left_idx, min(len(left_idx), int(rng.integers(1, 4))), replace=False)
            for i in bad:
                h = pd.Timestamp(df.at[i, "Hire_Date"])
                df.at[i, "Departure_Date"] = _fmt(h - pd.Timedelta(days=int(rng.integers(20, 300))))
        dup = df.sample(frac=.09 if month in GLITCH_MONTHS else rng.uniform(.01, .04), random_state=int(rng.integers(1e6)))
        return pd.concat([df, dup]).sample(frac=1, random_state=int(rng.integers(1e6))).reset_index(drop=True)

    INCOMING.mkdir(exist_ok=True)
    out = []
    raw = mess(raw)
    if month in BROKEN_MONTHS:                       # HR system update renamed a column; resend follows
        raw.rename(columns={"Department": "Dept"}).to_csv(INCOMING / f"{month}.csv", index=False)
        out.append(INCOMING / f"{month}.csv")
        raw.to_csv(INCOMING / f"{month}_resend.csv", index=False)
        out.append(INCOMING / f"{month}_resend.csv")
    else:
        raw.to_csv(INCOMING / f"{month}.csv", index=False)
        out.append(INCOMING / f"{month}.csv")
    return out


if __name__ == "__main__":
    for p in simulate(sys.argv[1]):
        print(p)
