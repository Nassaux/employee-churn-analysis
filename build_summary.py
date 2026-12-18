"""Builds the one-page executive summary (PDF) and its two charts from the cleaned data."""
import numpy as np, pandas as pd, matplotlib.pyplot as plt, matplotlib.ticker as mtick
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.styles import ParagraphStyle

GREY, BLUE, ORANGE, AQUA, INK, INK2 = "#9a9a9a", "#257de0", "#f47230", "#00b894", "#191919", "#666666"

# ---- same cleaning as the notebook (step 3)
df = pd.read_csv("data/employee_turnover_data_15k.csv").drop_duplicates()
df["Department"] = df.Department.str.strip().str.title().replace({"Hr": "HR"})
df["State"] = df.State.str.strip().str.upper()
df["hire"] = pd.to_datetime(df.Hire_Date, format="%m/%d/%Y")
df["dep"] = pd.to_datetime(df.Departure_Date, format="%m/%d/%Y")
df = df[~(df.dep < df.hire)]
df["vol"] = (df.Exit_Type == "Voluntary").astype(int)
df["q"] = df.dep.dt.quarter

starts = pd.to_datetime(["2025-01-01", "2025-04-01", "2025-07-01", "2025-10-01"])
Q = pd.DataFrame([{**{"q": f"Q{i}"}, "hc": ((df.hire < s) & (df.dep.isna() | (df.dep >= s))).sum(),
                   **{t: ((df.q == i) & (df.Exit_Type == t)).sum() for t in ["Voluntary", "Involuntary", "Retirement"]}}
                  for i, s in enumerate(starts, 1)]).set_index("q")
for t in ["Voluntary", "Involuntary", "Retirement"]:
    Q[t + "_r"] = Q[t] / Q.hc
Q["tot"] = Q[[t + "_r" for t in ["Voluntary", "Involuntary", "Retirement"]]].sum(axis=1)
year_rate = df.dep.notna().sum() / (df.hire < "2025-01-01").sum()
vol_share = df.vol.sum() / df.dep.notna().sum()
q13 = Q.tot[:3].mean()
sat = pd.cut(df.Job_Satisfaction_Score, [0, 2, 2.5, 3, 3.5, 4, 5], labels=["≤2", "2–2.5", "2.5–3", "3–3.5", "3.5–4", ">4"])
sat_rate = df.groupby(sat, observed=True).vol.mean()
print(f"year {year_rate:.3f} Q4 {Q.tot.Q4:.3f} Q1-3 {q13:.3f} vol share {vol_share:.3f}", sat_rate.round(3).to_dict())

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#cccccc", "xtick.color": INK2, "ytick.color": INK2,
                     "axes.labelcolor": INK2, "axes.titleweight": "bold", "axes.titlesize": 10, "axes.titlelocation": "left"})

fig, ax = plt.subplots(figsize=(3.6, 2.5))
bottom = np.zeros(4)
for t, c in [("Voluntary", ORANGE), ("Involuntary", BLUE), ("Retirement", AQUA)]:
    ax.bar(Q.index, Q[t + "_r"], bottom=bottom, color=c, width=.6, label=t, edgecolor="white", linewidth=1.2)
    bottom += Q[t + "_r"].values
for i, v in enumerate(bottom):
    ax.text(i, v + .0015, f"{v:.1%}", ha="center", fontsize=8.5, fontweight="bold", color=INK)
ax.set_ylim(0, .088); ax.yaxis.set_major_formatter(mtick.PercentFormatter(1, decimals=0))
ax.yaxis.set_major_locator(mtick.MultipleLocator(.02)); ax.grid(axis="y", color="#eeeeee"); ax.set_axisbelow(True)
ax.legend(frameon=False, fontsize=7.5, ncol=3, loc="upper left", handlelength=1, columnspacing=.8)
ax.set_title("Turnover peaked in Q4 (rate per quarter)")
plt.tight_layout(); fig.savefig("images/summary_quarterly_turnover.png", dpi=220); plt.close()

fig, ax = plt.subplots(figsize=(3.6, 2.5))
ax.bar(sat_rate.index.astype(str), sat_rate.values, color=ORANGE, width=.62)
for i, v in enumerate(sat_rate.values):
    ax.text(i, v + .008, f"{v:.0%}", ha="center", fontsize=8.5, fontweight="bold", color=INK)
ax.set_ylim(0, .5); ax.yaxis.set_major_formatter(mtick.PercentFormatter(1, decimals=0))
ax.grid(axis="y", color="#eeeeee"); ax.set_axisbelow(True)
ax.set_xlabel("Job satisfaction score (1–5)", fontsize=8); ax.tick_params(axis="x", labelsize=8)
ax.set_title("Voluntary turnover falls as satisfaction rises")
plt.tight_layout(); fig.savefig("images/summary_turnover_by_satisfaction.png", dpi=220); plt.close()

# ---- PDF
body = ParagraphStyle("b", fontName="Helvetica", fontSize=11, leading=13.6, textColor=colors.HexColor(INK))
small = ParagraphStyle("s", parent=body, fontSize=8, leading=10, textColor=colors.HexColor(INK2))
h1 = ParagraphStyle("h1", parent=body, fontName="Helvetica-Bold", fontSize=17, leading=21)
h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=11.5, leading=14, spaceBefore=5, spaceAfter=2,
                    textColor=colors.HexColor(BLUE))
bul = ParagraphStyle("bul", parent=body, leftIndent=11, bulletIndent=0, spaceAfter=2)
kv = ParagraphStyle("kv", parent=body, fontName="Helvetica-Bold", fontSize=16, leading=19, alignment=1)
kl = ParagraphStyle("kl", parent=small, alignment=1, leading=9.5)

doc = SimpleDocTemplate("Q4_Turnover_Executive_Summary.pdf", pagesize=A4, leftMargin=15*mm, rightMargin=15*mm,
                        topMargin=11*mm, bottomMargin=9*mm, title="Q4 2025 Employee Turnover: Executive Summary", author="Antoine Nassaux")
W = A4[0] - 30*mm
s = [Paragraph("Q4 2025 Employee Turnover: Executive Summary", h1),
     Paragraph(f"{len(df):,} employees after cleaning (15,000 raw records) · 20 US states · full year 2025 · synthetic dataset · "
               "full step-by-step analysis in the accompanying notebook", small), Spacer(1, 6)]

kpis = [(f"{year_rate:.0%}", "of staff left in 2025"),
        (f"{Q.tot.Q4:.1%}", f"Q4 turnover vs {q13:.1%}<br/>average in Q1–Q3"),
        (f"{vol_share:.0%}", "of exits were voluntary"),
        ("48%", "of future leavers reached by<br/>the top 20% of risk scores")]
kt = Table([[Paragraph(v, kv) for v, _ in kpis], [Paragraph(l, kl) for _, l in kpis]], colWidths=[W/4]*4)
kt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f3f6fb")),
                        ("LINEAFTER", (0, 0), (-2, -1), 2, colors.white),
                        ("TOPPADDING", (0, 0), (-1, 0), 6), ("BOTTOMPADDING", (0, 1), (-1, 1), 6),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
s += [kt, Spacer(1, 5)]
cw = W/2 - 2*mm
ct = Table([[Image("images/summary_quarterly_turnover.png", cw, cw * 2.5/3.6), Image("images/summary_turnover_by_satisfaction.png", cw, cw * 2.5/3.6)]],
           colWidths=[W/2]*2)
ct.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
s.append(ct)

s.append(Paragraph("Key insights", h2))
for t in [
    "<b>Q4 was the worst quarter.</b> Voluntary exits rose to 5.0% of staff (3.2% average before) and dismissals doubled. "
    "Year-end bonus timing and restructuring are possible triggers to check with HR.",
    "<b>Job satisfaction is the dominant driver.</b> Voluntary turnover falls from 42% for scores of 2 or less to 3% above 4.",
    "<b>The company is losing good people.</b> Voluntary leavers perform as well as stayers; strong performers stuck "
    "3+ years in one role leave at 20% (vs 13%).",
    "<b>Hotspots:</b> Sales (17%) and Customer Success (16%), entry-level roles, on-site staff, the first two years of tenure, "
    "and California and Texas, which led Q4 (7.3% and 6.9% vs 5.0%), 40–45% above what their team mix predicts.",
    "<b>4 managers stand out</b> after statistical correction: 55% voluntary turnover, team satisfaction around 2.0.",
    "<b>55% of voluntary exits cite reasons the company can influence</b> (pay, growth, work-life balance, management, culture), "
    "worth roughly $19M a year under stated cost assumptions.",
]:
    s.append(Paragraph(t, bul, bulletText="•"))

s.append(Paragraph("Recommendations for future hiring", h2))
for i, t in enumerate([
    "<b>Plan for the Q4 peak:</b> open pipelines for Sales and Customer Success roles in Q3; time retention bonuses after year-end.",
    "<b>Invest in the first two years:</b> realistic job previews, structured 90-day onboarding, 6- and 12-month check-ins.",
    "<b>Review entry-level offers</b> in Sales and Customer Success, and benchmark pay in California, Texas and Washington.",
    "<b>Build visible career paths:</b> a promotion review for strong performers after 3 years in role.",
    "<b>Track satisfaction quarterly</b> and use the risk score to prioritise stay interviews, never to judge individuals.",
    "<b>Coach the flagged managers</b> and fix the HR export (20% duplicates, 27 spellings of 7 departments).",
], 1):
    s.append(Paragraph(t, bul, bulletText=f"{i}."))
s += [Spacer(1, 3), Paragraph(
    "Method: duplicate removal and cleaning; quarterly rates on start-of-quarter headcount; Wilson intervals, chi-square, Mann-Whitney "
    "and binomial tests with Benjamini-Hochberg correction; logistic regression, decision tree and random forest in scikit-learn pipelines "
    "with GridSearchCV (selected: logistic regression, test ROC-AUC 0.75). Limits: synthetic data, one year, cost figures based on assumptions.", small)]
doc.build(s)
