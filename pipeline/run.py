"""
Pipeline entry point.

    python -m pipeline.run bootstrap            # build the warehouse from the 2025 baseline
    python -m pipeline.run month 2026-07        # process one month (simulating its HR export)
    python -m pipeline.run latest               # process last calendar month if not loaded yet (used by GitHub Actions)
"""
import sys
from datetime import date

import pandas as pd

from pipeline import alerts, config as C, kpis, model
from pipeline.ingest import WAREHOUSE_COLS, _log, ingest, record_satisfaction
from pipeline.simulate_month import simulate


def bootstrap() -> None:
    C.WAREHOUSE.mkdir(exist_ok=True)
    for f in [C.LOAD_LOG, C.SATISFACTION, C.ALERTS, C.MODEL_MONITOR]:
        f.unlink(missing_ok=True)
    for f in C.SNAPSHOTS.glob("*.csv") if C.SNAPSHOTS.exists() else []:
        f.unlink()
    base = pd.read_csv(C.ROOT / "data/employee_turnover_clean.csv", parse_dates=["hire_dt", "depart_dt"])
    base["as_of"] = pd.Timestamp("2025-12-31")
    base["yrs_in_role"] = base.yrs_in_role       # recorded at year end
    base[WAREHOUSE_COLS].to_csv(C.EMPLOYEES, index=False, date_format="%Y-%m-%d")
    _log({"batch": "2025-baseline", "month": "2025-12", "rows_received": 15000, "duplicates_removed": 3000, "labels_fixed": 0,
          "rows_quarantined": 12, "rows_loaded": len(base), "new_employees": len(base), "departures": int(base.depart_dt.notna().sum()),
          "status": "loaded", "issues": "initial load, cleaned in the notebook"})
    record_satisfaction(pd.read_csv(C.EMPLOYEES, parse_dates=["hire_dt", "depart_dt"]), "2025-12")
    kpis.compute("2025-12")
    model.snapshot(pd.Timestamp("2026-01-01"))
    model.refresh_risk_scores()
    print("warehouse built from 2025 baseline")


def run_month(month: str, do_simulate: bool = True) -> dict:
    files = simulate(month) if do_simulate else sorted(C.INCOMING.glob(f"{month}*.csv"))
    batches = [ingest(f) for f in files]
    kpis.compute(month)
    m = pd.Period(month, "M")
    model_row = None
    if m.month % 3 == 0:                                  # quarter complete
        q_start = m.asfreq("Q").start_time
        model_row = model.evaluate(q_start)
        model.snapshot((m + 1).start_time)                # retrain + score for the next quarter
    model.refresh_risk_scores()
    new = alerts.check(month, batches, model_row)
    from pipeline.dashboard import build
    build()
    for b in batches:
        print(f"{b['batch']}: {b['status']} · {b['rows_received']} rows · {b['duplicates_removed']} duplicates · "
              f"{b['rows_quarantined']} quarantined · {b['new_employees']} new · {b['departures']} departures")
    for a in new:
        print(f"  [{a['severity']}] {a['title']}")
    return {"batches": batches, "alerts": new}


def latest() -> None:
    month = str(pd.Period(date.today(), "M") - 1)
    loaded = set(pd.read_csv(C.LOAD_LOG).query("status == 'loaded'").month)
    if month in loaded:
        print(f"{month} already loaded; nothing to do")
        C.NEW_ALERTS.write_text("[]")
        return
    run_month(month)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "bootstrap":
        bootstrap()
    elif cmd == "month":
        run_month(sys.argv[2])
    elif cmd == "latest":
        latest()
