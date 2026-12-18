"""Monthly turnover KPIs, company-wide and per department, computed from the warehouse."""
import pandas as pd

from pipeline import config as C


def monthly(emp: pd.DataFrame, last_month: str, by: str | None = None) -> pd.DataFrame:
    months = pd.period_range("2025-01", last_month, freq="M")
    groups = [("All", emp)] if by is None else list(emp.groupby(by))
    rows = []
    for g, e in groups:
        for m in months:
            start, end = m.start_time, m.end_time.normalize()
            hc = ((e.hire_dt < start) & (e.depart_dt.isna() | (e.depart_dt >= start))).sum()
            out = e[e.depart_dt.between(start, end)]
            rows.append({"month": str(m), "group": g, "headcount_start": int(hc),
                         "hires": int(e.hire_dt.between(start, end).sum()), "departures": len(out),
                         **{t.lower(): int((out.status_group == t).sum()) for t in ["Voluntary", "Involuntary", "Retirement"]}})
    k = pd.DataFrame(rows)
    k["voluntary_rate"] = k.voluntary / k.headcount_start
    k["total_rate"] = k.departures / k.headcount_start
    g = k.groupby("group")
    k["voluntary_12m"] = g.voluntary.transform(lambda s: s.rolling(12, min_periods=12).sum()) / \
        g.headcount_start.transform(lambda s: s.rolling(12, min_periods=12).mean())
    k["voluntary_rate_trailing_avg"] = g.voluntary_rate.transform(lambda s: s.shift(1).rolling(12, min_periods=6).mean())
    k["voluntary_rate_last_year"] = g.voluntary_rate.shift(12)
    return k.round(5)


def quarterly_state(emp: pd.DataFrame, last_month: str) -> pd.DataFrame:
    """Voluntary turnover per state and quarter (the brief's state-by-state view), complete quarters only."""
    last_q = pd.Period(last_month, "M").asfreq("Q")
    if pd.Period(last_month, "M") != last_q.asfreq("M", "end"):
        last_q -= 1
    rows = []
    for q in pd.period_range("2025Q1", last_q, freq="Q"):
        start, end = q.start_time, q.end_time.normalize()
        act = emp[(emp.hire_dt < start) & (emp.depart_dt.isna() | (emp.depart_dt >= start))]
        vol = act.depart_dt.between(start, end) & (act.status_group == "Voluntary")
        for st, g in act.assign(vol=vol).groupby("state"):
            rows.append({"quarter": str(q), "state": st, "headcount_start": len(g), "voluntary": int(g.vol.sum())})
    k = pd.DataFrame(rows)
    k["voluntary_rate"] = k.voluntary / k.headcount_start
    k["same_quarter_last_year"] = k.groupby("state").voluntary_rate.shift(4)
    k["trailing_4q_avg"] = k.groupby("state").voluntary_rate.transform(lambda s: s.shift(1).rolling(4, min_periods=4).mean())
    return k.round(5)


def compute(last_month: str) -> None:
    emp = pd.read_csv(C.EMPLOYEES, parse_dates=["hire_dt", "depart_dt"])
    monthly(emp, last_month).drop(columns="group").to_csv(C.KPI_MONTHLY, index=False)
    monthly(emp, last_month, "dept").rename(columns={"group": "dept"}).to_csv(C.KPI_DEPT, index=False)
    quarterly_state(emp, last_month).to_csv(C.KPI_STATE, index=False)
