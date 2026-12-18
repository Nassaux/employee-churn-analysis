"""
Generates a synthetic HR export (15,000 rows incl. duplicates) with the structure of the client's
HR file, which can't be published. Everything here is fictitious.

Design (so readers know what is built in):
- ~12,000 unique employees, snapshot 31 Dec 2025; departures spread over 2025, with a Q4 peak.
- Voluntary exits are driven by low satisfaction, career stagnation of strong performers,
  short tenure, entry-level pay band, on-site work, some departments, a few "hot" job markets
  and a small set of poorly rated managers, plus a lot of random noise.
- Involuntary exits are driven mainly by low performance; retirements by long tenure.
- Data-quality issues are injected on purpose: exact duplicate rows, inconsistent category labels,
  missing scores, unrounded ratings and a few departure dates earlier than hire dates.
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(2025)
N_UNIQUE, N_DUP = 12_000, 3_000
SNAPSHOT = pd.Timestamp("2025-12-31")
YEAR_START = pd.Timestamp("2025-01-01")

# ---------------------------------------------------------------- reference lists
DEPTS = {  # share, titles by band (Entry, Mid, Senior, Executive)
    "Sales": (.22, ["Sales Development Rep", "Account Executive", "Sales Executive", "Sales Manager"]),
    "Customer Success": (.17, ["Support Specialist", "CSM", "Customer Success Manager", "Support Manager"]),
    "Engineering": (.21, ["Junior Engineer", "DevOps Engineer", "Senior Engineer", "Engineering Manager"]),
    "Operations": (.15, ["Operations Coordinator", "Supply Chain Analyst", "Process Analyst", "Operations Manager"]),
    "Marketing": (.09, ["Marketing Coordinator", "Content Strategist", "Growth Marketing Manager", "Marketing Manager"]),
    "Finance": (.10, ["Accountant", "Financial Analyst", "Controller", "Finance Manager"]),
    "HR": (.06, ["HR Coordinator", "Recruiter", "People Operations Manager", "HR Manager"]),
}
STATES = {"NY": 11, "CA": 10, "TX": 10, "MA": 7, "CO": 6, "GA": 6, "PA": 5, "WA": 6, "IL": 6, "FL": 6,
          "NC": 4, "NJ": 4, "AZ": 4, "OH": 3, "TN": 2, "MD": 2, "VA": 3, "MI": 2, "MO": 2, "WI": 1}
HOT_MARKETS = {"CA": .45, "TX": .35, "WA": .40, "NY": .15}   # extra voluntary-exit pressure
DEPT_EFFECT = {"Sales": .40, "Customer Success": .35, "Engineering": -.15, "Operations": .05,
               "Marketing": .10, "Finance": -.25, "HR": 0.0}
FIRST = ["James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda", "David", "Elizabeth",
         "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Karen", "Charles", "Sarah",
         "Daniel", "Lisa", "Matthew", "Nancy", "Anthony", "Betty", "Mark", "Ashley", "Steven", "Emily", "Paul",
         "Donna", "Andrew", "Michelle", "Joshua", "Carol", "Kevin", "Amanda", "Brian", "Melissa", "Luis", "Ana",
         "Carlos", "Sofia", "Wei", "Mei", "Raj", "Priya", "Omar", "Fatima", "Diego", "Camila", "Kenji", "Yuki"]
LAST = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez",
        "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
        "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson",
        "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores", "Green",
        "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts", "Patel",
        "Kim", "Chen", "Singh", "Khan", "Ali"]

def names(n):
    return [f"{a} {b}" for a, b in zip(rng.choice(FIRST, n), rng.choice(LAST, n))]

def pick(d, n):
    k = list(d)
    w = np.array([d[x] if not isinstance(d[x], tuple) else d[x][0] for x in k], float)
    return rng.choice(k, n, p=w / w.sum())

# ---------------------------------------------------------------- employees
n = N_UNIQUE
df = pd.DataFrame({"Employee_ID": [f"EMP{i:05d}" for i in range(1, n + 1)], "Name": names(n)})
df["Department"] = pick(DEPTS, n)
df["State"] = pick(STATES, n)
df["Remote_Status"] = rng.choice(["On-site", "Hybrid", "Remote"], n, p=[.38, .37, .25])

# Hire dates: company growing, so more recent hires
days = (pd.Timestamp("2025-06-30") - pd.Timestamp("2012-01-01")).days
u = rng.beta(1.6, 1.0, n)
df["Hire_Date"] = pd.Timestamp("2012-01-01") + pd.to_timedelta((u * days).astype(int), "D")
tenure_now = (SNAPSHOT - df.Hire_Date).dt.days / 365.25

# Salary band rises with tenure
band_score = tenure_now / 4 + rng.normal(0, .9, n)
df["Salary_Band"] = pd.cut(band_score, [-np.inf, .9, 2.0, 3.3, np.inf], labels=["Entry", "Mid", "Senior", "Executive"]).astype(str)
band_idx = df.Salary_Band.map({"Entry": 0, "Mid": 1, "Senior": 2, "Executive": 3}).values
df["Job_Title"] = [DEPTS[d][1][b] for d, b in zip(df.Department, band_idx)]

# Performance, promotions, time in role
perf = np.clip(rng.normal(3.45, .7, n), 1, 5)
df["Number_of_Promotions"] = np.minimum(rng.poisson(np.maximum(tenure_now, .1) * .22 * (perf / 3.45) ** 1.5), 6)
avg_role = tenure_now / (df.Number_of_Promotions + 1)
yrs_in_role = np.minimum(tenure_now, avg_role * rng.uniform(.6, 1.4, n))

# Managers: teams of ~8–15 within department and state groups
mgr_rows = []
df["Manager_Name"] = ""
for (dept, st), idx in df.groupby(["Department", "State"]).groups.items():
    k = max(1, int(round(len(idx) / rng.uniform(8, 15))))
    m_names = names(k)
    df.loc[idx, "Manager_Name"] = rng.choice(m_names, len(idx))
mgrs = df.Manager_Name.unique()
mgr_effect = dict(zip(mgrs, rng.normal(0, .25, len(mgrs))))
bad = rng.choice(mgrs, int(len(mgrs) * .04), replace=False)          # ~4% poorly rated managers
for m in bad:
    mgr_effect[m] -= 1.3
mgr_tenure = dict(zip(mgrs, rng.integers(1, 21, len(mgrs))))
df["Manager_Tenure_Years"] = df.Manager_Name.map(mgr_tenure)

# Satisfaction (1–5)
stagnant = (yrs_in_role > 3) & (perf >= 3.9)
sat = (3.45 + df.Manager_Name.map(mgr_effect).values
       - .55 * stagnant
       + .20 * (df.Remote_Status != "On-site").values
       - .25 * (df.Department.isin(["Sales", "Customer Success"])).values
       + .10 * (band_idx >= 2)
       + rng.normal(0, .75, n))
sat = np.clip(sat, 1, 5)

# ---------------------------------------------------------------- 2025 exits (competing risks)
eligible = (df.Hire_Date < SNAPSHOT).values
t0 = np.maximum((YEAR_START - df.Hire_Date).dt.days / 365.25, 0)          # tenure at start of 2025
logit_vol = (-2.85 - 1.05 * (sat - 3.3) + .55 * stagnant + .45 * (t0 < 2) + .35 * (band_idx == 0)
             + .30 * (df.Remote_Status == "On-site").values
             + df.Department.map(DEPT_EFFECT).values + df.State.map(HOT_MARKETS).fillna(0).values
             - .25 * (df.Number_of_Promotions > 2).values + rng.normal(0, .6, n))
logit_inv = -3.6 - 1.25 * (perf - 3.45) + .25 * (t0 < 1) + rng.normal(0, .4, n)
logit_ret = np.where(tenure_now > 10, -2.4, -6.0) + .15 * (tenure_now - 10).clip(0)
p = np.column_stack([1 / (1 + np.exp(-x)) for x in (logit_vol, logit_inv, logit_ret)])
u = rng.random(n)
exit_type = np.full(n, None, object)
exit_type[u < p[:, 0]] = "Voluntary"
m2 = (exit_type == None) & (u < p[:, 0] + p[:, 1])
exit_type[m2] = "Involuntary"
m3 = (exit_type == None) & (u < p[:, 0] + p[:, 1] + p[:, 2])
exit_type[m3] = "Retirement"
exit_type[~eligible] = None

# Departure dates: quarter weights (Q4 peak for voluntary: post-bonus moves, year-end restructuring)
q_w = {"Voluntary": [.22, .22, .21, .35], "Involuntary": [.20, .22, .20, .38], "Retirement": [.30, .20, .20, .30]}
q_start = pd.to_datetime(["2025-01-01", "2025-04-01", "2025-07-01", "2025-10-01"])
dep = pd.Series(pd.NaT, index=df.index)
for i in np.where(exit_type != None)[0]:
    q = rng.choice(4, p=q_w[exit_type[i]])
    d = q_start[q] + pd.Timedelta(days=int(rng.integers(0, 90)))
    if d <= df.Hire_Date[i]:
        d = df.Hire_Date[i] + pd.Timedelta(days=int(rng.integers(30, 120)))
        if d > SNAPSHOT:
            exit_type[i] = None
            continue
    dep[i] = d
df["Departure_Date"] = dep
df["Exit_Type"] = exit_type
df["Status"] = np.where(df.Exit_Type.notna(), "Departed", "Active")

end = df.Departure_Date.fillna(SNAPSHOT)
df["Tenure_Years"] = ((end - df.Hire_Date).dt.days / 365.25).round(2)
df["Years_in_Current_Role"] = np.minimum(yrs_in_role, df.Tenure_Years).round(2)
df["Performance_Rating"] = perf.round(1)
df["Job_Satisfaction_Score"] = sat.round(1)

# Exit reasons, consistent with exit type and situation
def reason(i):
    t = df.Exit_Type[i]
    if t == "Retirement":
        return "Retirement"
    if t == "Involuntary":
        return rng.choice(["Performance", "Restructuring", "Policy violation"], p=[.6, .3, .1])
    opts = {"Better opportunity": 1.0, "Relocation": .7, "Career change": .6, "Low pay": .5,
            "Work-life balance": .5, "Lack of growth": .4, "Management issues": .3, "Company culture": .3}
    if stagnant[i]: opts["Lack of growth"] += 2.2
    if df.Manager_Name[i] in bad: opts["Management issues"] += 2.5
    if sat[i] < 2.5: opts["Company culture"] += .8; opts["Work-life balance"] += .6
    if band_idx[i] == 0: opts["Low pay"] += 1.0
    k, w = list(opts), np.array(list(opts.values()))
    return rng.choice(k, p=w / w.sum())
df["Reason_for_Departure"] = [reason(i) if pd.notna(df.Exit_Type[i]) else None for i in range(n)]

# ---------------------------------------------------------------- data-quality issues
def corrupt(col, frac, fn):
    idx = rng.choice(df.index, int(len(df) * frac), replace=False)
    df.loc[idx, col] = df.loc[idx, col].map(fn)

corrupt("Department", .03, lambda s: rng.choice([s.lower(), s.upper(), s + " "]))
corrupt("Remote_Status", .02, lambda s: {"On-site": rng.choice(["Onsite", "on-site"]), "Hybrid": "hybrid", "Remote": "Remote "}[s])
corrupt("State", .01, lambda s: s.lower())
df.loc[rng.choice(df.index, int(n * .015), replace=False), "Job_Satisfaction_Score"] = np.nan   # survey non-response
new = df.index[df.Hire_Date > pd.Timestamp("2025-03-31")]
df.loc[new[rng.random(len(new)) < .6], "Performance_Rating"] = np.nan                         # not yet reviewed
unr = rng.choice(df.index, int(n * .12), replace=False)
df.loc[unr, "Performance_Rating"] = (df.loc[unr, "Performance_Rating"] + rng.uniform(-.05, .05, len(unr))).clip(1, 5)
left_idx = df.index[df.Departure_Date.notna()]
swap = rng.choice(left_idx, 12, replace=False)                                                    # entry errors
df.loc[swap, "Departure_Date"] = df.loc[swap, "Hire_Date"] - pd.to_timedelta(rng.integers(20, 400, 12), "D")

# Exact duplicate rows (e.g. a bad HRIS export merge), then shuffle
df = pd.concat([df, df.sample(N_DUP, random_state=7)]).sample(frac=1, random_state=11).reset_index(drop=True)

cols = ["Employee_ID", "Name", "Department", "Job_Title", "State", "Hire_Date", "Departure_Date", "Status",
        "Tenure_Years", "Years_in_Current_Role", "Performance_Rating", "Job_Satisfaction_Score",
        "Number_of_Promotions", "Salary_Band", "Remote_Status", "Manager_Name", "Manager_Tenure_Years",
        "Exit_Type", "Reason_for_Departure"]
df = df[cols]
for c in ["Hire_Date", "Departure_Date"]:
    df[c] = df[c].apply(lambda d: f"{d.month}/{d.day}/{d.year}" if pd.notna(d) else "")
df.to_csv("employee_turnover_data_15k.csv", index=False)
print(df.shape, "duplicates:", df.duplicated().sum())
