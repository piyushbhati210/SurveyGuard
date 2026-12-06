import React, { useEffect, useMemo, useState } from "react";
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer,
  Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis, Legend, LabelList,
} from "recharts";
import {
  STATUS, decode, kpis, daily, dimensions, ruleHits, coverage, quotas, scorecard,
  satisfactionByState, fmt,
} from "./lib/metrics.js";

const C = {
  Valid: "var(--valid)", "Needs Review": "var(--review)", Rejected: "var(--rejected)",
  High: "var(--rejected)", Medium: "var(--review)", Low: "var(--valid)",
  Critical: "var(--rejected)", Warning: "var(--review)", "On track": "var(--valid)", "Behind target": "var(--review)",
};
const axis = { stroke: "var(--muted)", fontSize: 12 };
const tip = {
  contentStyle: { background: "var(--bg)", border: "1px solid var(--rule)", color: "var(--ink)", fontSize: 13 },
  labelStyle: { color: "var(--ink)", fontWeight: 600 }, itemStyle: { color: "var(--ink)" },
};
const Dot = ({ c }) => <span className="dot" style={{ background: c }} aria-hidden="true" />;

export default function App() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [state, setState] = useState("All");
  const [district, setDistrict] = useState("All");
  const [area, setArea] = useState("All");

  useEffect(() => {
    fetch("./survey.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((raw) => setData({ ...raw, recs: decode(raw) }))
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <p className="boot">Could not load survey data ({error}). Run <code>python run_all.py</code> first.</p>;
  if (!data) return <p className="boot">SurveyGuard field report: loading survey data…</p>;
  return <Report data={data} f={{ state, setState, district, setDistrict, area, setArea }} />;
}

function Report({ data, f }) {
  const { recs, districts, interviewers, rules, meta, ageQuotas, genderQuotas } = data;
  const states = [...new Set(districts.map((d) => d.state))];
  const distOpts = districts.filter((d) => f.state === "All" || d.state === f.state);

  const v = useMemo(() => {
    const sel = recs.filter((r) =>
      (f.state === "All" || r.s === f.state) &&
      (f.district === "All" || r.d === f.district) &&
      (f.area === "All" || r.a === f.area));
    const ds = districts.filter((d) => (f.state === "All" || d.state === f.state) && (f.district === "All" || d.name === f.district));
    const target = ds.reduce((s, d) => s + d.target, 0);
    return {
      sel, ds, target, k: kpis(sel, target), days: daily(sel, meta.period, target),
      dims: dimensions(sel, rules), hits: ruleHits(sel, rules), cov: coverage(sel, ds),
      quota: quotas(sel, ds, ageQuotas, genderQuotas), sc: scorecard(sel, interviewers, meta.maxPerDay),
      sat: satisfactionByState(sel),
    };
  }, [recs, f.state, f.district, f.area]);

  const { k, cov, sc } = v;
  // Headline = the district where submissions most overstate usable coverage
  const worst = [...cov].sort((a, b) => (b.submittedPct - b.coverage) - (a.submittedPct - a.coverage))[0];
  const headline = worst && worst.submittedPct >= 90 && worst.submittedPct - worst.coverage > 25
    ? `${worst.name} looks complete at ${fmt(worst.submittedPct)}% of target, but only ${fmt(worst.coverage)}% of its interviews are usable`
    : `${fmt(k.validPct)}% of interviews are analysis-ready; ${fmt(k.review)} need a back-check call`;
  const high = sc.filter((s) => s.level === "High");
  const lowCov = cov.filter((c) => c.status === "Critical");
  const reset = () => { f.setState("All"); f.setDistrict("All"); f.setArea("All"); };

  return (
    <div className="wrap">
      <header>
        <div className="mast">
          <span className="tab">SurveyGuard</span>
          <span>Field data-quality report · {data.meta.survey} · 1–30 Nov 2026</span>
        </div>
        <h1>{headline}</h1>
        <p className="dek">
          Every interview is checked against {rules.length} rules before it reaches analysis. Valid records are
          analysis-ready, warnings go to a back-check call, critical failures are excluded.
        </p>
        <div className="filters" role="group" aria-label="Filters">
          <label>State
            <select id="f-state" value={f.state} onChange={(e) => { f.setState(e.target.value); f.setDistrict("All"); }}>
              <option>All</option>{states.map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
          <label>District
            <select id="f-district" value={f.district} onChange={(e) => f.setDistrict(e.target.value)}>
              <option>All</option>{distOpts.map((d) => <option key={d.name}>{d.name}</option>)}
            </select>
          </label>
          <label>Area
            <span className="seg">
              {["All", "Urban", "Rural"].map((a) => (
                <button key={a} type="button" aria-pressed={f.area === a} onClick={() => f.setArea(a)}>{a}</button>
              ))}
            </span>
          </label>
          <button className="reset" type="button" onClick={reset}>Reset filters</button>
        </div>
      </header>

      <section className="lead" aria-label="Coverage and key figures">
        <div className="panel">
          <h3>Submitted vs usable interviews, by district</h3>
          <p className="note">Grey = submitted, coloured = valid. Dashed line = target (100%).</p>
          <div className="rows">
            {cov.map((c) => (
              <div className="row" key={c.name} title={`${c.name}: ${c.submitted} submitted, ${c.valid} valid of ${c.target}`}>
                <span className="nm">{c.name}</span>
                <span className="track">
                  <span className="sub-bar" style={{ width: `${Math.min(c.submittedPct, 130) / 1.3}%` }} />
                  <span className="val-bar" style={{ width: `${Math.min(c.coverage, 130) / 1.3}%`, background: C[c.status] || C.Rejected }} />
                  <span className="tgt" style={{ left: `${100 / 1.3}%` }} />
                </span>
                <span className="v">{fmt(c.valid)} · {fmt(c.coverage)}%</span>
              </div>
            ))}
          </div>
          <div className="legend">
            <span><i className="sw" style={{ background: "var(--valid)" }} />On track ≥ 85%</span>
            <span><i className="sw" style={{ background: "var(--review)" }} />Behind 60–85%</span>
            <span><i className="sw" style={{ background: "var(--rejected)" }} />Critical &lt; 60%</span>
            <span><i className="sw" style={{ background: "var(--ghost)" }} />Submitted</span>
          </div>
        </div>

        <div>
          <div className="figs">
            <Fig n={fmt(k.total)} l="Interviews submitted" />
            <Fig n={`${fmt(k.targetPct)}%`} l={`Target reached (${fmt(k.valid)} of ${fmt(v.target)} valid)`} />
            <Fig n={fmt(k.valid)} l={<><Dot c={C.Valid} />Valid · {fmt(k.validPct, 1)}%</>} />
            <Fig n={fmt(k.review)} l={<><Dot c={C["Needs Review"]} />Needs review</>} />
            <Fig n={fmt(k.rejected)} l={<><Dot c={C.Rejected} />Rejected</>} />
            <Fig n={fmt(k.dq, 1)} l="Avg data-quality score / 100" />
          </div>
          <h3 style={{ margin: "18px 0 0", fontSize: 16 }}>Valid interviews towards target</h3>
          <div className="chart" style={{ height: 240 }}>
            <ResponsiveContainer>
              <LineChart data={v.days} margin={{ top: 16, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="var(--grid)" vertical={false} />
                <XAxis dataKey="day" tick={axis} stroke="var(--rule)" interval={4} />
                <YAxis tick={axis} stroke="var(--rule)" width={44} domain={[0, (max) => Math.max(max, v.target)]} />
                <Tooltip {...tip} labelFormatter={(d) => `${d} Nov`} formatter={(x) => fmt(x)} />
                <ReferenceLine y={v.target} stroke="var(--ink)" strokeDasharray="4 4"
                  label={{ value: `Target ${fmt(v.target)}`, position: "insideTopLeft", fill: "var(--muted)", fontSize: 12 }} />
                <Line type="monotone" dataKey="cumulative" name="Cumulative valid" stroke="var(--slate)" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>

      <section className="band">
        <h2>{high.length ? `${high.length} interviewer${high.length > 1 ? "s" : ""} need${high.length > 1 ? "" : "s"} an audit` : "No high-risk interviewers in this selection"}</h2>
        <p className="sub">Risk score = rushed interviews (25%) + straight-lining (20%) + GPS mismatch (20%) + odd hours (10%)
          + rejection rate (25%), +5 for more than {meta.maxPerDay} interviews in a day. Above 12 is high risk.</p>
        <div className="two wide-right">
          <div>
            <h3 style={{ margin: 0, fontSize: 16 }}>Rushed interviews vs straight-lined answers</h3>
            <div className="chart" style={{ height: 340 }}>
              <ResponsiveContainer>
                <ScatterChart margin={{ top: 16, right: 16, left: 0, bottom: 20 }}>
                  <CartesianGrid stroke="var(--grid)" />
                  <XAxis type="number" dataKey="short" name="Under 5 min" unit="%" domain={[0, (m) => Math.ceil(m / 10) * 10 + 5]} tick={axis} stroke="var(--rule)"
                    label={{ value: "% interviews under 5 min", position: "bottom", fill: "var(--muted)", fontSize: 12 }} />
                  <YAxis type="number" dataKey="straight" name="Straight-lined" unit="%" domain={[0, (m) => Math.ceil(m / 10) * 10 + 5]} tick={axis} stroke="var(--rule)" width={44} />
                  <ZAxis type="number" dataKey="submitted" range={[60, 400]} name="Interviews" />
                  <Tooltip {...tip} cursor={{ strokeDasharray: "3 3" }}
                    content={({ payload }) => payload?.[0] ? <ScTip s={payload[0].payload} /> : null} />
                  {["Low", "Medium", "High"].map((lvl) => (
                    <Scatter key={lvl} name={`${lvl} risk`} data={sc.filter((s) => s.level === lvl)} fill={C[lvl]}
                      stroke="var(--bg)" strokeWidth={2}>
                      {lvl === "High" && <LabelList dataKey="id" position="top" fill="var(--ink)" fontSize={12} />}
                    </Scatter>
                  ))}
                  <Legend verticalAlign="top" align="left" wrapperStyle={{ fontSize: 13, paddingBottom: 8 }} />
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </div>
          <div className="scroll">
            <table className="stack risk">
              <thead><tr><th>Interviewer</th><th>District</th><th className="num">Interviews</th>
                <th className="num">&lt; 5 min</th><th className="num">GPS off</th><th className="num">Risk</th><th>Action</th></tr></thead>
              <tbody>
                {sc.slice(0, 10).map((s) => (
                  <tr key={s.id}>
                    <td data-l="Interviewer"><b>{s.id}</b><small>{s.name}</small></td>
                    <td data-l="District">{s.district}</td>
                    <td data-l="Interviews" className="num">{s.submitted}</td>
                    <td data-l="< 5 min" className="num">{fmt(s.short)}%</td>
                    <td data-l="GPS off" className="num">{fmt(s.gps)}%</td>
                    <td data-l="Risk" className="num"><span className="pill"><Dot c={C[s.level]} />{fmt(s.risk, 1)} {s.level}</span></td>
                    <td data-l="Action">{s.action}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="band">
        <h2>What goes wrong in the field data</h2>
        <p className="sub">Records flagged by each rule. Red rules reject a record, amber rules send it for review.</p>
        <div className="two">
          <div className="hbars">
            {v.hits.map((h) => (
              <div className="hbar" key={h.id} title={`${h.id} · ${h.dimension}`}>
                <span>{h.id} · {h.description}</span>
                <span className="bar" style={{ width: `${(100 * h.count) / v.hits[0].count}%`, background: C[h.severity] }} />
                <span className="n">{fmt(h.count)}</span>
              </div>
            ))}
          </div>
          <div>
            <h3 style={{ margin: "0 0 4px", fontSize: 16 }}>Daily interviews by status</h3>
            <div className="chart">
              <ResponsiveContainer>
                <BarChart data={v.days} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap={2}>
                  <CartesianGrid stroke="var(--grid)" vertical={false} />
                  <XAxis dataKey="day" tick={axis} stroke="var(--rule)" interval={3} />
                  <YAxis tick={axis} stroke="var(--rule)" width={40} />
                  <Tooltip {...tip} labelFormatter={(d) => `${d} Nov`} cursor={{ fill: "var(--grid)" }} />
                  <Legend wrapperStyle={{ fontSize: 13 }} />
                  {STATUS.map((s, i) => (
                    <Bar key={s} dataKey={s} stackId="a" fill={C[s]} stroke="var(--bg)" strokeWidth={1}
                      radius={i === 2 ? [3, 3, 0, 0] : 0} />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            </div>
            <h3 style={{ margin: "14px 0 8px", fontSize: 16 }}>Records passing each quality dimension</h3>
            <div className="hbars">
              {v.dims.map((d) => (
                <div className="hbar" key={d.dimension}>
                  <span>{d.dimension}</span>
                  <span className="bar" style={{ width: `${Math.max(0, (d.pass - 80) * 5)}%`, background: "var(--slate)" }} />
                  <span className="n">{fmt(d.pass, 1)}%</span>
                </div>
              ))}
            </div>
            <p className="note" style={{ fontSize: 13, color: "var(--muted)" }}>Bar scale starts at 80%.</p>
          </div>
        </div>
      </section>

      <Quota quota={v.quota} />

      <section className="band">
        <h2>Bad data changes the headline result</h2>
        <p className="sub">Average overall satisfaction (1–5) from every in-range record vs valid records only.
          Where the bars differ, uncleaned data would have misreported the state.</p>
        <div className="chart" style={{ height: 320 }}>
          <ResponsiveContainer>
            <BarChart data={v.sat} margin={{ top: 20, right: 8, left: 0, bottom: 0 }} barGap={2}>
              <CartesianGrid stroke="var(--grid)" vertical={false} />
              <XAxis dataKey="state" tick={axis} stroke="var(--rule)" />
              <YAxis tick={axis} stroke="var(--rule)" width={36} domain={[1, 5]} />
              <Tooltip {...tip} formatter={(x) => fmt(x, 2)} cursor={{ fill: "var(--grid)" }} />
              <Legend wrapperStyle={{ fontSize: 13 }} />
              <Bar dataKey="All records" fill="var(--ghost)" radius={[3, 3, 0, 0]}>
                <LabelList dataKey="All records" position="top" formatter={(x) => fmt(x, 2)} fill="var(--muted)" fontSize={12} />
              </Bar>
              <Bar dataKey="Valid only" fill="var(--slate)" radius={[3, 3, 0, 0]}>
                <LabelList dataKey="Valid only" position="top" formatter={(x) => fmt(x, 2)} fill="var(--ink)" fontSize={12} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="band">
        <h2>What to do this week</h2>
        <ol className="actions">
          {high.map((s) => (
            <li key={s.id}><b>Audit {s.id} ({s.name}, {s.district}).</b> {signals(s)}.
              Stop fieldwork and re-contact a sample of respondents.</li>
          ))}
          {lowCov.length > 0 && <li><b>Move field staff to {lowCov.map((c) => c.name).join(", ")}.</b> Together they need
            {" "}{fmt(lowCov.reduce((s, c) => s + c.remaining, 0))} more valid interviews to reach target.</li>}
          <li><b>Call back the {fmt(k.review)} records in the review queue</b> (rushed, straight-lined, GPS or odd-hour interviews)
            before adding them to the analysis.</li>
          <li><b>Fix errors at the source:</b> lock ratings to 1–5, make consent mandatory and validate age and phone in the mobile form.</li>
        </ol>
      </section>

      <Explorer recs={v.sel} rules={rules} />

      <footer className="foot">
        <details>
          <summary>Use your own survey data</summary>
          <p>This page reads <code>survey.json</code>, produced by the Python pipeline. Put your CSV (same columns as
            {" "}<code>data/raw/survey_responses_raw.csv</code>) in place of the raw file and run:</p>
          <pre>python run_all.py{"\n"}cd web &amp;&amp; npm run dev</pre>
        </details>
        <p>Synthetic demo data: a fictional survey of 5 states, 20 districts and 40 interviewers, with field-data problems
          injected on purpose. Built with Python, Pandas, SQL and React. Project: SurveyGuard.</p>
      </footer>
    </div>
  );
}

function signals(s) {
  const out = [];
  if (s.short >= 5) out.push(`${fmt(s.short)}% of interviews under 5 minutes`);
  if (s.straight >= 10) out.push(`${fmt(s.straight)}% straight-lined`);
  if (s.gps >= 5) out.push(`${fmt(s.gps)}% logged more than 30 km from the district`);
  if (s.odd >= 5) out.push(`${fmt(s.odd)}% at odd hours`);
  if (s.maxDay > 20) out.push(`up to ${s.maxDay} interviews in one day`);
  if (s.rejected >= 15) out.push(`${fmt(s.rejected)}% of interviews rejected`);
  const t = out.join(", ") || `risk score ${fmt(s.risk, 1)}`;
  return t[0].toUpperCase() + t.slice(1);
}

const Fig = ({ n, l }) => <div className="fig-n"><b>{n}</b><span>{l}</span></div>;

function ScTip({ s }) {
  return (
    <div style={{ ...tip.contentStyle, padding: "8px 10px" }}>
      <b>{s.id}</b> · {s.name}<br />{s.district} · {s.submitted} interviews<br />
      Under 5 min: {fmt(s.short)}% · Straight-lined: {fmt(s.straight)}%<br />
      GPS mismatch: {fmt(s.gps)}% · Risk {fmt(s.risk, 1)} ({s.level})
    </div>
  );
}

function heatColor(p) {
  if (p < 70) return "color-mix(in srgb, var(--rejected) 30%, transparent)";
  if (p < 95) return "color-mix(in srgb, var(--review) 30%, transparent)";
  return "color-mix(in srgb, var(--valid) 22%, transparent)";
}

function Quota({ quota }) {
  const sixty = quota.rows.map((r) => r.cells.find((c) => c.key === "60+")).filter(Boolean);
  const avg60 = sixty.length ? sixty.reduce((s, c) => s + c.pct, 0) / sixty.length : 0;
  return (
    <section className="band">
      <h2>Is the sample balanced? Respondents aged 60+ reach only {fmt(avg60)}% of quota</h2>
      <p className="sub">Valid interviews as % of each group's target. Red below 70%, amber below 95%.
        Groups far below quota bias results unless the team collects more or applies weighting.</p>
      <div className="scroll">
        <table className="heat">
          <thead><tr><th>District</th>{quota.groups.map((g) => <th key={g} className="num">{g}</th>)}</tr></thead>
          <tbody>
            {quota.rows.map((r) => (
              <tr key={r.district}>
                <td>{r.district}</td>
                {r.cells.map((c) => (
                  <td key={c.key} style={{ background: heatColor(c.pct) }} title={`${c.achieved} of ${c.target}`}>{fmt(c.pct)}%</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Explorer({ recs, rules }) {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("flagged");
  const [page, setPage] = useState(0);
  const per = 25;
  const rows = useMemo(() => {
    const s = q.trim().toLowerCase();
    return recs.filter((r) =>
      (status === "flagged" ? r.st > 0 : status === "all" ? true : STATUS[r.st] === status) &&
      (!s || `${r.id} ${r.i} ${r.d}`.toLowerCase().includes(s)));
  }, [recs, q, status]);
  useEffect(() => setPage(0), [q, status, recs]);
  const pages = Math.max(1, Math.ceil(rows.length / per));
  const issues = (r) => rules.filter((_, i) => r.f & (1 << i)).map((x) => x.id).join(", ");
  return (
    <section className="band">
      <h2>Record explorer</h2>
      <p className="sub">Search by response ID, interviewer or district. This is the back-check list for supervisors.</p>
      <div className="filters">
        <label>Search<input id="ex-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. INT07 or Thane" /></label>
        <label>Status
          <select id="ex-status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="flagged">Needs review + rejected</option><option value="all">All records</option>
            {STATUS.map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
      </div>
      <div className="scroll">
        <table className="stack">
          <thead><tr><th>Response</th><th>Interviewer</th><th>District</th><th>Date</th><th className="num">Minutes</th>
            <th className="num">Satisfaction</th><th>Rules broken</th><th>Status</th><th className="num">Score</th></tr></thead>
          <tbody>
            {rows.slice(page * per, page * per + per).map((r, i) => (
              <tr key={`${r.id}-${page}-${i}`}>
                <td data-l="Response">{r.id}</td><td data-l="Interviewer">{r.i}</td><td data-l="District">{r.d}</td>
                <td data-l="Date">{r.t || "–"}</td><td data-l="Minutes" className="num">{fmt(r.m, 1)}</td>
                <td data-l="Satisfaction" className="num">{r.q ?? "–"}</td><td data-l="Rules broken">{issues(r) || "–"}</td>
                <td data-l="Status"><span className="pill"><Dot c={C[STATUS[r.st]]} />{STATUS[r.st]}</span></td>
                <td data-l="Score" className="num">{r.dq}</td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={9}>No records match.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="pager">
        <span>{fmt(rows.length)} records · page {page + 1} of {pages}</span>
        <button className="reset" type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
        <button className="reset" type="button" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>Next</button>
      </div>
    </section>
  );
}
