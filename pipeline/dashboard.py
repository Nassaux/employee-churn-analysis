"""Builds the live dashboard (docs/index.html): one static page, data embedded, filtering in the browser.
Same look as my SDR KPI Dashboard (Power BI-style frame, gauges, sidebar slicers).

    python -m pipeline.dashboard            # docs/index.html, Plotly from CDN
    python -m pipeline.dashboard --local    # inline Plotly (offline viewing / screenshots)
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from pipeline import config as C

PLOTLY_CDN = '<script src="https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/plotly.min.js"></script>'
EPOCH = pd.Timestamp("2010-01-01")
TYPES = ["Stayed", "Voluntary", "Involuntary", "Retirement"]


def _records(df: pd.DataFrame) -> list:
    return json.loads(df.to_json(orient="records"))


def build(local: bool = False):
    emp = pd.read_csv(C.EMPLOYEES, parse_dates=["hire_dt", "depart_dt"])
    log = pd.read_csv(C.LOAD_LOG)
    last_month = log[log.status == "loaded"].month.max()
    reasons = sorted(emp.exit_reason.dropna().unique())
    data = {
        "hire": ((emp.hire_dt - EPOCH).dt.days).tolist(),
        "dep": [None if pd.isna(d) else int(d) for d in (emp.depart_dt - EPOCH).dt.days],
        "type": emp.status_group.map({t: i for i, t in enumerate(TYPES)}).tolist(),
        "dept": emp.dept.map({d: i for i, d in enumerate(C.DEPARTMENTS)}).tolist(),
        "state": emp.state.map({s: i for i, s in enumerate(C.STATES)}).tolist(),
        "band": emp.salary_band.map({b: i for i, b in enumerate(C.BANDS)}).tolist(),
        "remote": emp.remote.map({r: i for i, r in enumerate(C.REMOTE)}).tolist(),
        "reason": [None if pd.isna(r) else reasons.index(r) for r in emp.exit_reason],
    }
    risk = pd.read_csv(C.RISK_SCORES)
    meta = {
        "depts": C.DEPARTMENTS, "states": C.STATES, "bands": C.BANDS, "remote": C.REMOTE, "types": TYPES, "reasons": reasons,
        "epoch": str(EPOCH.date()), "lastMonth": last_month, "target": C.TARGET_VOLUNTARY_12M, "minAuc": C.MODEL_MIN_AUC,
        "updated": pd.Timestamp.now().strftime("%d %b %Y"),
    }
    tables = {
        "sat": _records(pd.read_csv(C.SATISFACTION)),
        "monitor": _records(pd.read_csv(C.MODEL_MONITOR)) if C.MODEL_MONITOR.exists() else [],
        "riskTier": _records(risk.groupby(["dept", "risk_tier"]).size().rename("n").reset_index()),
        "riskSat": _records(risk.groupby("risk_tier").agg(sat=("satisfaction", "mean"), n=("emp_id", "size")).reset_index()),
        "riskScoredAt": risk.scored_at.iloc[0] if len(risk) else "",
        "log": _records(log.fillna("")),
        "alerts": _records(pd.read_csv(C.ALERTS).fillna("").iloc[::-1]) if C.ALERTS.exists() else [],
    }
    if local:
        import plotly
        from pathlib import Path
        tag = f"<script>{(Path(plotly.__file__).parent / 'package_data' / 'plotly.min.js').read_text()}</script>"
    else:
        tag = PLOTLY_CDN
    html = (TEMPLATE.replace("__PLOTLY__", tag).replace("__DATA__", json.dumps(data, separators=(",", ":")))
            .replace("__META__", json.dumps(meta)).replace("__TABLES__", json.dumps(tables, separators=(",", ":")))
            .replace("__LASTLABEL__", pd.Period(last_month, "M").strftime("%b %Y")).replace("__UPDATED__", meta["updated"]))
    C.DOCS.mkdir(exist_ok=True)
    out = C.DOCS / ("index.local.html" if local else "index.html")
    out.write_text(html, encoding="utf-8")
    return out


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Employee Turnover Monitor</title>
__PLOTLY__
<style>
  :root { --frame:#a3cffa; --navy:#12239e; --blue:#118dff; --orange:#e66c37; --ink:#252423; --ink2:#605e5c; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--frame); font-family:"Segoe UI","Segoe UI Web",-apple-system,Roboto,Helvetica,Arial,sans-serif; color:var(--ink); }
  .canvas { display:grid; grid-template-columns:220px 1fr; gap:14px; padding:14px; min-width:1180px; max-width:1500px; margin:0 auto; }
  .panel { background:#fff; }
  .side { padding:14px 14px 18px; align-self:start; position:sticky; top:14px; }
  .side h1 { color:var(--navy); font-size:18px; margin:2px 0 14px; font-weight:700; }
  .tabs { display:flex; flex-direction:column; gap:4px; margin-bottom:16px; }
  .tab { border:0; background:#eef5fd; color:var(--navy); text-align:left; padding:7px 10px; font:600 13px inherit; font-family:inherit; cursor:pointer; border-left:3px solid transparent; }
  .tab.active { background:#dbeafc; border-left-color:var(--navy); }
  .slicer { margin-bottom:12px; }
  .slicer label { display:block; font-size:13px; margin-bottom:4px; }
  .slicer select { width:100%; font:13px inherit; font-family:inherit; padding:5px 6px; border:1px solid #c8c6c4; background:#fff; color:var(--ink); }
  .reset { width:100%; margin-top:4px; padding:7px; border:1px solid var(--navy); background:#fff; color:var(--navy); font:600 12px inherit; font-family:inherit; cursor:pointer; }
  .note { font-size:11px; color:var(--ink2); margin-top:14px; line-height:1.4; }
  .status { margin-top:14px; padding:8px 10px; background:#eef5fd; font-size:12px; line-height:1.45; }
  .status b { color:var(--navy); }
  .dot { display:inline-block; width:8px; height:8px; border-radius:50%; background:#2e9e5b; margin-right:5px; }
  .main { display:grid; gap:14px; }
  .kpis { display:grid; grid-template-columns:repeat(4,1fr); gap:14px; }
  .tile { height:170px; position:relative; }
  .tile h3, .chart h3 { margin:0; padding:8px 10px 0; font-size:15px; font-weight:400; }
  .card { display:flex; flex-direction:column; align-items:center; justify-content:center; height:170px; }
  .card .v { font-size:44px; font-weight:300; letter-spacing:1px; }
  .card .l { font-size:14px; color:var(--ink2); margin-top:4px; text-align:center; padding:0 8px; }
  .card .s { font-size:12px; color:var(--ink2); margin-top:2px; }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
  .chart { min-height:300px; }
  .wide { grid-column:1 / -1; }
  .plot { width:100%; height:270px; }
  .page { display:none; }
  .page.active { display:grid; gap:14px; }
  table { width:100%; border-collapse:collapse; font-size:12.5px; }
  th { text-align:left; font-weight:600; border-bottom:1px solid #c8c6c4; padding:6px 10px; position:sticky; top:0; background:#fff; }
  td { padding:5px 10px; border-bottom:1px solid #f0f0f0; vertical-align:top; }
  td:first-child { white-space:nowrap; }
  td.num, th.num { text-align:right; }
  .tablewrap { padding:6px 0 10px; max-height:300px; overflow:auto; }
  .sev { display:inline-block; padding:1px 7px; font-size:11px; font-weight:600; color:#fff; }
  .sev.critical { background:#a4262c; } .sev.warning { background:var(--orange); } .sev.info { background:var(--blue); }
  .ok { color:#2e7d4f; font-weight:600; } .ko { color:#a4262c; font-weight:600; }

  .sig { max-width:1500px; min-width:1180px; margin:0 auto; padding:14px 14px 0; }
  .sig .bar { display:flex; align-items:center; justify-content:space-between; background:var(--navy); color:#fff; padding:9px 16px; }
  .sig .who { font-size:15px; } .sig .who b { font-weight:700; letter-spacing:.2px; } .sig .who span { opacity:.8; margin-left:8px; }
  .sig .badge { font-size:12px; background:rgba(255,255,255,.14); padding:4px 10px; border-radius:12px; }
  .sig .badge .live { display:inline-block; width:8px; height:8px; border-radius:50%; background:#4cd087; margin-right:6px; }
  .foot { max-width:1500px; min-width:1180px; margin:0 auto; padding:0 14px 16px; font-size:11.5px; color:var(--navy); display:flex; justify-content:space-between; }
  .foot a { color:var(--navy); }
</style>
</head>
<body>
<header class="sig"><div class="bar"><div class="who"><b>Employee Turnover Monitor</b><span>Antoine Nassaux · Business Analyst</span></div><div class="badge"><span class="live"></span>Live · data through __LASTLABEL__ · refreshed monthly</div></div></header>
<div class="canvas">
  <aside class="panel side">
    <h1 id="pageTitle">Turnover Overview</h1>
    <div class="tabs">
      <button class="tab active" data-page="overview">Turnover Overview</button>
      <button class="tab" data-page="where">Departments &amp; States</button>
      <button class="tab" data-page="risk">Risk Model</button>
      <button class="tab" data-page="health">Data Health &amp; Alerts</button>
    </div>
    <div class="slicer"><label>department</label><select id="f_dept"></select></div>
    <div class="slicer"><label>state</label><select id="f_state"></select></div>
    <div class="slicer"><label>salary_band</label><select id="f_band"></select></div>
    <div class="slicer"><label>work arrangement</label><select id="f_remote"></select></div>
    <div class="slicer"><label>period</label><select id="f_period"></select></div>
    <button class="reset" id="reset">Reset filters</button>
    <div class="status" id="status"></div>
    <div class="note">Synthetic HR data. Refreshed monthly by a GitHub Actions pipeline: new HR export → data checks → warehouse → KPIs, model check and alerts → this page. Filters apply to turnover charts.</div>
  </aside>

  <main class="main">
    <section class="kpis">
      <div class="panel tile"><h3>Voluntary Turnover, Last 12 Months</h3><div id="g_vol" class="plot" style="height:140px"></div></div>
      <div class="panel card"><div class="v" id="k_hc"></div><div class="l">Headcount</div><div class="s" id="k_hc_s"></div></div>
      <div class="panel card"><div class="v" id="k_sat"></div><div class="l">Avg. Job Satisfaction (1–5)</div><div class="s" id="k_sat_s"></div></div>
      <div class="panel card" id="k4"><div class="v" id="k4v"></div><div class="l" id="k4l"></div><div class="s" id="k4s"></div></div>
    </section>

    <section class="page active" id="page_overview">
      <div class="grid">
        <div class="panel chart wide"><h3>Monthly Turnover Rate by Exit Type</h3><div id="o_monthly" class="plot"></div></div>
        <div class="panel chart"><h3>Exits by Type (selected period)</h3><div id="o_donut" class="plot"></div></div>
        <div class="panel chart"><h3>Voluntary Turnover by Department (selected period)</h3><div id="o_dept" class="plot"></div></div>
        <div class="panel chart wide"><h3>Headcount and Monthly Hires vs Departures <span style="font-size:11px;color:#605e5c">· the 2025 baseline file records no hires after June 2025</span></h3><div id="o_flow" class="plot"></div></div>
      </div>
    </section>

    <section class="page" id="page_where">
      <div class="grid">
        <div class="panel chart wide"><h3>Voluntary Turnover by State (selected period)</h3><div id="w_state" class="plot"></div></div>
        <div class="panel chart"><h3>Job Satisfaction by Department (pulse surveys)</h3><div id="w_sat" class="plot"></div></div>
        <div class="panel chart"><h3>Monthly Voluntary Turnover by Department</h3><div id="w_heat" class="plot"></div></div>
        <div class="panel chart wide"><h3>Why People Left Voluntarily (selected period)</h3><div id="w_reason" class="plot"></div></div>
      </div>
    </section>

    <section class="page" id="page_risk">
      <div class="grid">
        <div class="panel chart"><h3>Model Check Each Quarter</h3><div id="r_monitor" class="plot"></div></div>
        <div class="panel chart"><h3>Current Employees by Risk Tier</h3><div id="r_donut" class="plot"></div></div>
        <div class="panel chart"><h3>High-Risk Employees by Department</h3><div id="r_dept" class="plot"></div></div>
        <div class="panel chart"><h3>Avg. Satisfaction by Risk Tier</h3><div id="r_sat" class="plot"></div></div>
      </div>
    </section>

    <section class="page" id="page_health">
      <div class="grid">
        <div class="panel chart wide"><h3>Data Checks per Monthly Batch</h3><div id="h_rows" class="plot"></div></div>
        <div class="panel chart wide"><h3>Alerts</h3><div class="tablewrap" id="h_alerts"></div></div>
        <div class="panel chart wide"><h3>Load Log</h3><div class="tablewrap" id="h_log"></div></div>
      </div>
    </section>
  </main>
</div>
<footer class="foot"><div>Synthetic HR data · pipeline: monthly HR export → data checks → warehouse → KPIs, model check, alerts → this page · built __UPDATED__</div><div><a href="https://github.com/Nassaux/employee-churn-analysis">Code on GitHub</a> · <a href="https://github.com/Nassaux">More projects</a> · <a href="https://www.linkedin.com/in/nassaux">LinkedIn</a></div></footer>


<script>
const D = __DATA__, M = __META__, T = __TABLES__;
const C = { blue:"#118dff", navy:"#12239e", orange:"#e66c37", purple:"#6b007b", pink:"#e044a7", violet:"#744ec2", grey:"#c8c6c4", ink2:"#605e5c", red:"#a4262c" };
const PAGE_TITLES = { overview:"Turnover Overview", where:"Departments & States", risk:"Risk Model", health:"Data Health & Alerts" };
const EPOCH = new Date(M.epoch + "T00:00:00Z");
const dayOf = s => Math.round((new Date(s + "T00:00:00Z") - EPOCH) / 864e5);
const N = D.hire.length;

// month list 2025-01 .. last loaded month, with day offsets
const MONTHS = [];
for (let y = 2025, m = 1; ; ) { const k = `${y}-${String(m).padStart(2,"0")}`; const n = m === 12 ? `${y+1}-01` : `${y}-${String(m+1).padStart(2,"0")}`;
  MONTHS.push({ key:k, start:dayOf(k + "-01"), end:dayOf(n + "-01") }); if (k === M.lastMonth) break; m++; if (m > 12) { m = 1; y++; } }
const qOf = k => k.slice(0,4) + " Q" + (Math.floor((+k.slice(5,7) - 1) / 3) + 1);
const PERIODS = [["All", "All months"]].concat([...new Set(MONTHS.map(m => m.key.slice(0,4)))].map(y => [y, y]))
  .concat([...new Set(MONTHS.map(m => qOf(m.key)))].map(q => [q, q + (q === qOf(M.lastMonth) && +M.lastMonth.slice(5) % 3 ? " (to date)" : "")]));

const SL = { dept:M.depts, state:M.states, band:M.bands, remote:M.remote };
Object.entries(SL).forEach(([k, vals]) => { const s = document.getElementById("f_" + k);
  s.innerHTML = '<option value="">All</option>' + vals.map((v, i) => `<option value="${i}">${v}</option>`).join(""); s.addEventListener("change", render); });
const fp = document.getElementById("f_period");
fp.innerHTML = PERIODS.map(p => `<option value="${p[0]}">${p[1]}</option>`).join(""); fp.addEventListener("change", render);
document.getElementById("reset").addEventListener("click", () => { Object.keys(SL).forEach(k => document.getElementById("f_" + k).value = ""); fp.value = "All"; render(); });

let page = "overview";
document.querySelectorAll(".tab").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach(x => x.classList.toggle("active", x === b));
  page = b.dataset.page; document.querySelectorAll(".page").forEach(p => p.classList.toggle("active", p.id === "page_" + page));
  document.getElementById("pageTitle").textContent = PAGE_TITLES[page]; render();
}));

// ---- helpers -----------------------------------------------------------------
const FONT = { family:'"Segoe UI",-apple-system,Roboto,Helvetica,Arial,sans-serif', size:12, color:"#605e5c" };
const CFG = { displayModeBar:false, responsive:true };
const GRID = { gridcolor:"#e1dfdd", griddash:"dot" };
function base(extra) {
  return Object.assign({ margin:{l:60,r:20,t:14,b:46}, font:FONT, paper_bgcolor:"#fff", plot_bgcolor:"#fff", showlegend:false,
    xaxis:{ automargin:true, showgrid:false, linecolor:"#fff", tickfont:{size:12} },
    yaxis:Object.assign({ automargin:true, zeroline:false, tickfont:{size:12} }, GRID), bargap:0.28 }, extra || {});
}
const plot = (id, data, layout) => Plotly.react(id, data, base(layout), CFG);
const pct = (v, d=1) => isFinite(v) ? (100*v).toFixed(d) + "%" : "–";
const sum = a => a.reduce((s, v) => s + v, 0);
const title = (t) => ({ text:t, font:{size:11} });
const monthLabel = k => new Date(k + "-01T00:00:00Z").toLocaleString("en", { month:"short", year:"2-digit", timeZone:"UTC" });

function selected() {
  const f = {}; Object.keys(SL).forEach(k => { const v = document.getElementById("f_" + k).value; f[k] = v === "" ? null : +v; });
  const idx = []; for (let i = 0; i < N; i++) if (Object.keys(f).every(k => f[k] === null || D[k][i] === f[k])) idx.push(i);
  return idx;
}
function periodMonths() {
  const p = fp.value; if (p === "All") return MONTHS;
  return MONTHS.filter(m => p.length === 4 ? m.key.startsWith(p) : qOf(m.key) === p);
}
// headcount at start and exits in [start, end) for a set of employees
function flows(idx, start, end) {
  let hc = 0, hires = 0; const ex = [0, 0, 0, 0];
  for (const i of idx) { const h = D.hire[i], d = D.dep[i];
    if (h < start && (d === null || d >= start)) hc++;
    if (h >= start && h < end) hires++;
    if (d !== null && d >= start && d < end) ex[D.type[i]]++; }
  return { hc, hires, vol:ex[1], inv:ex[2], ret:ex[3], exits:ex[1] + ex[2] + ex[3] };
}
// annualised rate over a span of months = exits / average start-of-month headcount × 12 / months
function spanRate(idx, months, key="vol") {
  const fl = months.map(m => flows(idx, m.start, m.end));
  return sum(fl.map(f => f[key])) / (sum(fl.map(f => f.hc)) / fl.length) * 12 / fl.length;
}
function gaugeLowerBetter(id, value, target) {
  const max = Math.max(target * 1.6, value * 1.1);
  Plotly.react(id, [{ type:"indicator", mode:"gauge+number", value,
    number:{ font:{size:30, color:"#605e5c"}, valueformat:".1%" },
    gauge:{ shape:"angular", axis:{ range:[0, max], tickvals:[0, max], ticktext:["0%", pct(max, 0)], tickfont:{size:12}, ticks:"" },
      bar:{ color: value > target ? C.orange : C.blue, thickness:1 }, bgcolor:"#f3f2f1", borderwidth:0,
      threshold:{ line:{color:C.navy, width:3}, thickness:1, value: target } } }],
    { margin:{l:44,r:44,t:20,b:6}, font:FONT, paper_bgcolor:"#fff",
      annotations:[{ text:"target " + pct(target, 0), x:0.98, y:1.08, xref:"paper", yref:"paper", showarrow:false, font:{size:12, color:"#605e5c"} }] }, CFG);
}

// ---- status box -----------------------------------------------------------------
(function status() {
  const last = T.log[T.log.length - 1], alertsLast = T.alerts.filter(a => a.month === M.lastMonth && a.severity !== "info").length;
  document.getElementById("status").innerHTML = `<span class="dot"></span><b>Data through ${monthLabel(M.lastMonth)}</b><br>`
    + `Last batch: ${last.batch} · ${last.status}<br>${alertsLast} alert${alertsLast === 1 ? "" : "s"} this month · built ${M.updated}`;
})();

// ---- render ------------------------------------------------------------------------
function render() {
  const idx = selected(), last12 = MONTHS.slice(-12), lastM = MONTHS[MONTHS.length - 1];
  gaugeLowerBetter("g_vol", spanRate(idx, last12), M.target);
  const now = flows(idx, lastM.end, lastM.end + 1).hc, yearAgo = flows(idx, MONTHS[Math.max(0, MONTHS.length - 12)].start, MONTHS[Math.max(0, MONTHS.length - 12)].start + 1).hc;
  document.getElementById("k_hc").textContent = now.toLocaleString("en");
  document.getElementById("k_hc_s").textContent = `${now >= yearAgo ? "+" : ""}${(now - yearAgo).toLocaleString("en")} vs ${monthLabel(MONTHS[Math.max(0, MONTHS.length - 12)].key)}`;
  const satAll = T.sat.filter(s => s.dept === "All"), sNow = satAll[satAll.length - 1], sPrev = satAll[Math.max(0, satAll.length - 4)];
  document.getElementById("k_sat").textContent = sNow.avg_satisfaction.toFixed(2);
  document.getElementById("k_sat_s").textContent = `${sNow.avg_satisfaction >= sPrev.avg_satisfaction ? "+" : ""}${(sNow.avg_satisfaction - sPrev.avg_satisfaction).toFixed(2)} vs ${monthLabel(sPrev.month)} (all staff)`;
  const pm = periodMonths();
  const k4 = {
    overview: [pct(spanRate(idx, pm), 1), "Voluntary Turnover, selected period (annualised)", `${sum(pm.map(m => flows(idx, m.start, m.end).vol)).toLocaleString("en")} voluntary exits`],
    where: [pct(spanRate(idx, pm), 1), "Voluntary Turnover, selected period (annualised)", fp.selectedOptions[0].text],
    risk: [T.monitor.length ? T.monitor[T.monitor.length - 1].roc_auc.toFixed(2) : "–", "Latest Model ROC-AUC", T.monitor.length ? T.monitor[T.monitor.length - 1].quarter + " · threshold " + M.minAuc : ""],
    health: [String(T.alerts.filter(a => a.severity !== "info").length), "Alerts Raised", "warnings and critical, all time"],
  }[page];
  ["v", "l", "s"].forEach((x, i) => document.getElementById("k4" + x).textContent = k4[i]);
  ({ overview:renderOverview, where:renderWhere, risk:renderRisk, health:renderHealth })[page](idx, pm);
}

function renderOverview(idx, pm) {
  const fl = MONTHS.map(m => flows(idx, m.start, m.end)), x = MONTHS.map(m => monthLabel(m.key));
  const series = [["Voluntary", "vol", C.blue], ["Involuntary", "inv", C.navy], ["Retirement", "ret", C.grey]];
  plot("o_monthly", series.map(([n, k, c]) => ({ type:"bar", name:n, x, y:fl.map(f => f.hc ? f[k] / f.hc : 0), marker:{color:c},
    hovertemplate:n + ": %{y:.2%}<extra>%{x}</extra>" })).concat([{ type:"scatter", mode:"text", x, y:fl.map(f => f.hc ? f.exits / f.hc : 0),
    text:fl.map(f => f.hc ? pct(f.exits / f.hc, 1) : ""), textposition:"top center", textfont:{size:10, color:C.ink2}, hoverinfo:"skip", showlegend:false }]),
    { barmode:"stack", showlegend:true, legend:{orientation:"h", y:1.15, x:0, font:{size:11}}, yaxis:Object.assign({ tickformat:".1%", title:title("Exits ÷ headcount at month start") }, GRID), margin:{l:60,r:20,t:30,b:40} });

  const pf = pm.map(m => flows(idx, m.start, m.end));
  const ex = [sum(pf.map(f => f.vol)), sum(pf.map(f => f.inv)), sum(pf.map(f => f.ret))];
  plot("o_donut", [{ type:"pie", hole:0.55, labels:["Voluntary", "Involuntary", "Retirement"], values:ex, sort:false, direction:"clockwise",
    marker:{ colors:[C.blue, C.navy, C.grey] }, textinfo:"value+percent", textposition:"outside", textfont:{size:12} }],
    { showlegend:true, legend:{ x:1, y:0.5, font:{size:12}, title:{text:"exit type"} }, margin:{l:20,r:20,t:34,b:34} });

  const all = spanRate(idx, pm);
  const dr = M.depts.map((d, di) => { const sub = idx.filter(i => D.dept[i] === di); return [d, sub.length ? spanRate(sub, pm) : NaN]; })
    .filter(r => isFinite(r[1])).sort((a, b) => a[1] - b[1]);
  plot("o_dept", [{ type:"bar", orientation:"h", y:dr.map(r => r[0]), x:dr.map(r => r[1]), marker:{color:dr.map(r => r[1] > all * 1.15 ? C.orange : C.blue)},
    text:dr.map(r => pct(r[1])), textposition:"outside", cliponaxis:false }],
    { xaxis:Object.assign({ tickformat:".0%", title:title("Voluntary exits ÷ avg. headcount, annualised") }, GRID), yaxis:{gridcolor:"#fff", automargin:true},
      shapes:[{ type:"line", x0:all, x1:all, y0:-0.5, y1:dr.length - 0.5, line:{color:C.navy, dash:"dash", width:2} }],
      annotations:[{ x:all, y:dr.length - 0.5, text:"all " + pct(all), showarrow:false, yanchor:"bottom", font:{size:11, color:C.navy} }], margin:{l:120,r:40,t:20,b:46} });

  const hcLine = MONTHS.map(m => flows(idx, m.end, m.end + 1).hc);
  plot("o_flow", [
    { type:"bar", name:"Hires", x, y:fl.map(f => f.hires), marker:{color:C.blue}, yaxis:"y" },
    { type:"bar", name:"Departures", x, y:fl.map(f => f.exits), marker:{color:C.navy}, yaxis:"y" },
    { type:"scatter", mode:"lines+markers", name:"Headcount (month end)", x, y:hcLine, line:{color:C.ink2, width:3}, marker:{size:5}, yaxis:"y2" }],
    { barmode:"group", showlegend:true, legend:{orientation:"h", y:1.15, x:0, font:{size:11}},
      xaxis:{ showgrid:false, type:"category" },
      yaxis:Object.assign({ title:title("Hires / departures per month") }, GRID),
      yaxis2:{ overlaying:"y", side:"right", showgrid:false, title:title("Headcount"), tickformat:",d", automargin:true }, margin:{l:60,r:60,t:30,b:40} });
}

function renderWhere(idx, pm) {
  const all = spanRate(idx, pm);
  const sr = M.states.map((s, si) => { const sub = idx.filter(i => D.state[i] === si);
    const fl = pm.map(m => flows(sub, m.start, m.end)); return [s, sum(fl.map(f => f.vol)) / (sum(fl.map(f => f.hc)) / fl.length) * 12 / fl.length, sum(fl.map(f => f.vol)), fl[0] ? fl[0].hc : 0]; })
    .filter(r => isFinite(r[1])).sort((a, b) => b[1] - a[1]);
  plot("w_state", [{ type:"bar", x:sr.map(r => r[0]), y:sr.map(r => r[1]), marker:{color:sr.map(r => r[1] > all * 1.25 ? C.orange : C.blue)},
    text:sr.map(r => pct(r[1])), textposition:"outside", cliponaxis:false, customdata:sr.map(r => [r[2], r[3]]),
    hovertemplate:"%{x}: %{y:.1%}<br>%{customdata[0]} voluntary exits<br>headcount %{customdata[1]}<extra></extra>" }],
    { yaxis:Object.assign({ tickformat:".0%", title:title("Voluntary exits ÷ avg. headcount, annualised") }, GRID),
      shapes:[{ type:"line", x0:-0.5, x1:sr.length - 0.5, y0:all, y1:all, line:{color:C.navy, dash:"dash", width:2} }],
      annotations:[{ x:sr.length - 0.5, y:all, text:"all " + pct(all), showarrow:false, xanchor:"right", yanchor:"bottom", font:{size:11, color:C.navy} }] });

  const sm = [...new Set(T.sat.map(s => s.month))].sort();
  const pal = { "Customer Success":C.orange, "Sales":C.navy, "Engineering":C.blue, "Operations":C.violet, "Marketing":C.pink, "Finance":C.purple, "HR":C.grey };
  plot("w_sat", M.depts.map(d => ({ type:"scatter", mode:"lines+markers", name:d, x:sm.map(monthLabel),
    y:sm.map(m => (T.sat.find(s => s.month === m && s.dept === d) || {}).avg_satisfaction), line:{color:pal[d], width:d === "Customer Success" ? 3 : 1.6}, marker:{size:4} })),
    { showlegend:true, legend:{font:{size:10}, x:1.02, y:1}, yaxis:Object.assign({ title:title("Avg. satisfaction"), range:[2.5, 3.9] }, GRID), margin:{l:60,r:10,t:14,b:40} });

  const z = M.depts.map((d, di) => { const sub = idx.filter(i => D.dept[i] === di); return MONTHS.map(m => { const f = flows(sub, m.start, m.end); return f.hc ? f.vol / f.hc : null; }); });
  plot("w_heat", [{ type:"heatmap", z, x:MONTHS.map(m => monthLabel(m.key)), y:M.depts, colorscale:[[0, "#eef5fd"], [0.5, C.blue], [1, C.navy]],
    hovertemplate:"%{y} · %{x}: %{z:.2%}<extra></extra>", colorbar:{ tickformat:".1%", thickness:10, len:0.9 }, xgap:1, ygap:1 }],
    { yaxis:{ automargin:true, showgrid:false }, xaxis:{ showgrid:false, tickangle:-45, tickfont:{size:10} }, margin:{l:120,r:10,t:10,b:60} });

  const s0 = pm[0].start, s1 = pm[pm.length - 1].end, rc = M.reasons.map(() => 0);
  for (const i of idx) { const d = D.dep[i]; if (D.type[i] === 1 && d !== null && d >= s0 && d < s1 && D.reason[i] !== null) rc[D.reason[i]]++; }
  const controllable = new Set(["Low pay", "Lack of growth", "Work-life balance", "Management issues", "Company culture"]);
  const rr = M.reasons.map((r, i) => [r, rc[i]]).filter(r => r[1] > 0).sort((a, b) => a[1] - b[1]), tot = sum(rr.map(r => r[1]));
  plot("w_reason", [{ type:"bar", orientation:"h", y:rr.map(r => r[0]), x:rr.map(r => r[1]), marker:{color:rr.map(r => controllable.has(r[0]) ? C.blue : C.grey)},
    text:rr.map(r => `${r[1]} (${pct(r[1] / tot, 0)})`), textposition:"outside", cliponaxis:false }],
    { xaxis:Object.assign({ title:title("Voluntary exits · blue = reasons the company can influence") }, GRID), yaxis:{gridcolor:"#fff", automargin:true}, margin:{l:140,r:60,t:10,b:46} });
}

function renderRisk() {
  const mo = T.monitor;
  plot("r_monitor", [
    { type:"bar", name:"Top 20% of scores: share of leavers caught", x:mo.map(m => m.quarter), y:mo.map(m => m.top20_capture), marker:{color:"#9cc9f5"},
      text:mo.map(m => pct(m.top20_capture, 0)), textposition:"inside", insidetextfont:{color:C.navy} },
    { type:"scatter", mode:"lines+markers+text", name:"ROC-AUC", x:mo.map(m => m.quarter), y:mo.map(m => m.roc_auc), line:{color:C.navy, width:3}, marker:{size:8},
      text:mo.map(m => m.roc_auc.toFixed(2)), textposition:"top center" },
    { type:"scatter", mode:"lines", name:"Minimum ROC-AUC", x:mo.map(m => m.quarter), y:mo.map(() => M.minAuc), line:{color:C.orange, dash:"dash", width:2} }],
    { showlegend:true, legend:{orientation:"h", y:1.2, x:0, font:{size:10}}, yaxis:Object.assign({ range:[0, 1], tickformat:".0%" }, GRID), margin:{l:50,r:20,t:40,b:40} });
  const tiers = ["High", "Medium", "Low"], tc = { High:C.orange, Medium:C.navy, Low:C.blue };
  const tn = tiers.map(t => sum(T.riskTier.filter(r => r.risk_tier === t).map(r => r.n)));
  plot("r_donut", [{ type:"pie", hole:0.55, labels:tiers, values:tn, sort:false, direction:"clockwise", marker:{colors:tiers.map(t => tc[t])},
    textinfo:"value+percent", textposition:"outside" }], { showlegend:true, legend:{x:1, y:0.5, title:{text:"risk tier (scored " + T.riskScoredAt + ")"}}, margin:{l:20,r:20,t:34,b:34} });
  const hd = M.depts.map(d => { const h = (T.riskTier.find(r => r.dept === d && r.risk_tier === "High") || {n:0}).n;
    const t = sum(T.riskTier.filter(r => r.dept === d).map(r => r.n)); return [d, h, h / t]; }).sort((a, b) => a[1] - b[1]);
  plot("r_dept", [{ type:"bar", orientation:"h", y:hd.map(r => r[0]), x:hd.map(r => r[1]), marker:{color:C.blue},
    text:hd.map(r => `${r[1]} (${pct(r[2], 0)} of dept)`), textposition:"outside", cliponaxis:false }],
    { xaxis:Object.assign({ title:title("Employees in the high-risk tier") }, GRID), yaxis:{gridcolor:"#fff", automargin:true}, margin:{l:120,r:90,t:10,b:46} });
  const rs = tiers.map(t => T.riskSat.find(r => r.risk_tier === t));
  plot("r_sat", [{ type:"bar", x:tiers, y:rs.map(r => r.sat), marker:{color:tiers.map(t => tc[t])}, text:rs.map(r => r.sat.toFixed(2)), textposition:"outside", cliponaxis:false }],
    { yaxis:Object.assign({ range:[0, 5], title:title("Avg. job satisfaction (1–5)") }, GRID) });
}

function renderHealth() {
  const L = T.log.filter(l => l.batch !== "2025-baseline"), xb = L.map(l => l.batch);
  plot("h_rows", [
    { type:"bar", name:"Duplicate rows removed", x:xb, y:L.map(l => l.duplicates_removed), marker:{color:C.navy} },
    { type:"bar", name:"Labels standardised", x:xb, y:L.map(l => l.labels_fixed), marker:{color:C.blue} },
    { type:"bar", name:"Rows quarantined", x:xb, y:L.map(l => l.rows_quarantined), marker:{color:C.orange} },
    { type:"scatter", mode:"markers+text", name:"Batch rejected", x:L.filter(l => l.status === "rejected").map(l => l.batch),
      y:L.filter(l => l.status === "rejected").map(() => 0), marker:{color:C.red, size:14, symbol:"x"}, text:["rejected"], textposition:"top center", textfont:{color:C.red} }],
    { barmode:"group", showlegend:true, legend:{orientation:"h", y:1.15, x:0, font:{size:11}}, xaxis:{ type:"category", showgrid:false, tickangle:-30 },
      yaxis:Object.assign({ title:title("Rows fixed or held back") }, GRID), margin:{l:60,r:20,t:30,b:70} });
  document.getElementById("h_alerts").innerHTML = "<table><tr><th>month</th><th>severity</th><th>category</th><th>alert</th><th>detail</th></tr>" +
    T.alerts.map(a => `<tr><td>${a.month}</td><td><span class="sev ${a.severity}">${a.severity}</span></td><td>${a.category}</td><td>${a.title}</td><td>${a.detail}</td></tr>`).join("") + "</table>";
  document.getElementById("h_log").innerHTML = "<table><tr><th>batch</th><th class='num'>received</th><th class='num'>duplicates</th><th class='num'>labels fixed</th><th class='num'>quarantined</th><th class='num'>loaded</th><th class='num'>new hires</th><th class='num'>departures</th><th>status</th><th>issues</th></tr>" +
    [...T.log].reverse().map(l => `<tr><td>${l.batch}</td><td class="num">${(+l.rows_received).toLocaleString("en")}</td><td class="num">${l.duplicates_removed}</td><td class="num">${l.labels_fixed}</td><td class="num">${l.rows_quarantined}</td><td class="num">${(+l.rows_loaded).toLocaleString("en")}</td><td class="num">${l.new_employees}</td><td class="num">${l.departures}</td><td class="${l.status === "loaded" ? "ok" : "ko"}">${l.status}</td><td>${l.issues}</td></tr>`).join("") + "</table>";
}

render();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    print(build(local="--local" in sys.argv))
