"""Alert rules, checked after every monthly run. New alerts are appended to warehouse/alerts.csv
and written to warehouse/new_alerts.json, which the GitHub workflow turns into issues."""
import json

import pandas as pd

from pipeline import config as C


def check(month: str, batches: list[dict], model_row: dict | None) -> list[dict]:
    a = []
    add = lambda sev, cat, title, detail: a.append({"month": month, "severity": sev, "category": cat, "title": title, "detail": detail})

    # data quality
    for b in batches:
        if b["status"] == "rejected":
            add("critical", "Data quality", f"Batch {b['batch']} rejected", f"{b['issues']}. File moved to quarantine/; nothing loaded.")
        else:
            share = b["duplicates_removed"] / max(b["rows_received"], 1)
            if share > C.MAX_DUPLICATE_SHARE:
                add("warning", "Data quality", f"{share:.1%} duplicate rows in {b['batch']}",
                    f"{b['duplicates_removed']} of {b['rows_received']} rows were exact duplicates (limit {C.MAX_DUPLICATE_SHARE:.0%}).")
            if b["rows_quarantined"]:
                add("info", "Data quality", f"{b['rows_quarantined']} rows quarantined in {b['batch']}", b["issues"])

    # turnover
    k = pd.read_csv(C.KPI_MONTHLY).set_index("month")
    if month in k.index and pd.notna(k.loc[month, "voluntary_12m"]):
        cur = k.loc[month, "voluntary_12m"]
        if cur > C.TARGET_VOLUNTARY_12M and int(month[-2:]) % 3 == 0:          # reviewed each quarter end
            add("warning", "Turnover", f"12-month voluntary turnover above target: {cur:.1%}",
                f"Rolling 12-month voluntary turnover is above the {C.TARGET_VOLUNTARY_12M:.0%} target.")
    d = pd.read_csv(C.KPI_DEPT)
    for _, r in d[d.month == month].iterrows():
        # seasonal-aware baseline: the higher of the trailing average and the same month last year (Q4 is always high)
        base = max(r.voluntary_rate_trailing_avg, r.voluntary_rate_last_year if pd.notna(r.voluntary_rate_last_year) else 0)
        if r.voluntary >= C.DEPT_SPIKE_MIN_EXITS and pd.notna(base) and base > 0 and r.voluntary_rate > C.DEPT_SPIKE_FACTOR * base:
            add("warning", "Turnover", f"Voluntary exits spike in {r.dept}: {r.voluntary_rate:.1%} this month",
                f"{int(r.voluntary)} voluntary exits, {r.voluntary_rate / base:.1f}× the department's usual rate for this time of year ({base:.1%}).")
    if int(month[-2:]) % 3 == 0:
        q = str(pd.Period(month, "M").asfreq("Q"))
        st = pd.read_csv(C.KPI_STATE)
        for _, r in st[st.quarter == q].iterrows():
            base = max(r.trailing_4q_avg if pd.notna(r.trailing_4q_avg) else 0, r.same_quarter_last_year if pd.notna(r.same_quarter_last_year) else 0)
            if r.voluntary >= C.STATE_SPIKE_MIN_EXITS and base > 0 and r.voluntary_rate > C.STATE_SPIKE_FACTOR * base:
                add("warning", "Turnover", f"Voluntary exits up in {r.state}: {r.voluntary_rate:.1%} in {q}",
                    f"{int(r.voluntary)} voluntary exits, {r.voluntary_rate / base:.1f}× the state's usual quarterly rate ({base:.1%}).")

    # satisfaction (pulse months)
    s = pd.read_csv(C.SATISFACTION)
    prev_m = str(pd.Period(month, "M") - 3)
    if int(month[-2:]) % 3 == 0 and prev_m in set(s.month):
        cur, old = s[s.month == month].set_index("dept").avg_satisfaction, s[s.month == prev_m].set_index("dept").avg_satisfaction
        for dept, drop in (old - cur).dropna().items():
            if drop >= C.SATISFACTION_DROP:
                add("warning", "Satisfaction", f"Satisfaction down {drop:.2f} in {dept}",
                    f"Average pulse score fell from {old[dept]:.2f} to {cur[dept]:.2f}. Low satisfaction is the strongest predictor of voluntary exits.")

    # model
    if model_row:
        if model_row["roc_auc"] < C.MODEL_MIN_AUC:
            add("warning", "Model", f"Risk model weaker in {model_row['quarter']}: ROC-AUC {model_row['roc_auc']}",
                f"Below the {C.MODEL_MIN_AUC} threshold. Review features before using the scores.")
        else:
            add("info", "Model", f"Risk model check {model_row['quarter']}: ROC-AUC {model_row['roc_auc']}",
                f"Top 20% of scores captured {model_row['top20_capture']:.0%} of voluntary leavers. Model retrained with the quarter's outcomes.")

    old = pd.read_csv(C.ALERTS) if C.ALERTS.exists() else pd.DataFrame()
    pd.concat([old, pd.DataFrame(a)], ignore_index=True).to_csv(C.ALERTS, index=False)
    C.NEW_ALERTS.write_text(json.dumps([x for x in a if x["severity"] != "info"], indent=2))
    return a
