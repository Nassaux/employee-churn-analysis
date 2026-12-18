"""Turns the latest run's warnings and critical alerts into GitHub issues (run by the monthly workflow)."""
import json
import subprocess

from pipeline import config as C

LABELS = {"critical": "d73a4a", "warning": "e66c37", "Data quality": "12239e", "Turnover": "118dff", "Satisfaction": "744ec2", "Model": "6b007b"}

alerts = json.loads(C.NEW_ALERTS.read_text()) if C.NEW_ALERTS.exists() else []
if alerts:
    for name, color in LABELS.items():
        subprocess.run(["gh", "label", "create", name, "--color", color, "--force"], check=False, capture_output=True)
for a in alerts:
    body = (f"**{a['severity'].title()} · {a['category']} · {a['month']}**\n\n{a['detail']}\n\n"
            f"Raised automatically by the monthly pipeline. See the [dashboard](https://nassaux.github.io/employee-churn-analysis/) "
            f"and `warehouse/alerts.csv`.")
    subprocess.run(["gh", "issue", "create", "--title", a["title"], "--body", body,
                    "--label", a["severity"], "--label", a["category"]], check=True)
print(f"{len(alerts)} issue(s) opened")
