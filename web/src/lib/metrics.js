// All dashboard numbers are computed here from the record-level data, so every
// chart responds to the filters. Logic mirrors src/clean_validate.py.

export const STATUS = ["Valid", "Needs Review", "Rejected"];
const bit = (ruleIndex) => 1 << ruleIndex;
export const has = (rec, ruleIndex) => (rec.f & bit(ruleIndex)) !== 0;

// rule indexes (R01 = 0 ... R16 = 15)
export const R = { R06: 5, R07: 6, R08: 7, R11: 10, R13: 12, R14: 13, R15: 14 };

export function decode(raw) {
  const { cols, rows } = raw;
  const idx = Object.fromEntries(cols.map((c, i) => [c, i]));
  return rows.map((r) => ({
    id: r[idx.r], i: r[idx.i], s: r[idx.s], d: r[idx.d], a: r[idx.a], t: r[idx.t], m: r[idx.m],
    g: r[idx.g], ag: r[idx.ag], q: r[idx.q], st: r[idx.st], dq: r[idx.dq], f: r[idx.f],
  }));
}

const pct = (a, b) => (b ? (100 * a) / b : 0);
const mean = (xs) => (xs.length ? xs.reduce((s, x) => s + x, 0) / xs.length : null);
const median = (xs) => {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b);
  const h = Math.floor(s.length / 2);
  return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2;
};

export function kpis(recs, target) {
  const c = [0, 0, 0];
  recs.forEach((r) => c[r.st]++);
  return {
    total: recs.length, valid: c[0], review: c[1], rejected: c[2],
    validPct: pct(c[0], recs.length), targetPct: pct(c[0], target),
    dq: mean(recs.map((r) => r.dq)) ?? 0,
  };
}

export function daily(recs, period, target) {
  const map = new Map();
  recs.forEach((r) => {
    if (!r.t || r.t < period[0] || r.t > period[1]) return;
    const row = map.get(r.t) || { date: r.t, Valid: 0, "Needs Review": 0, Rejected: 0 };
    row[STATUS[r.st]]++;
    map.set(r.t, row);
  });
  let cum = 0;
  return [...map.values()].sort((a, b) => a.date.localeCompare(b.date)).map((row) => {
    cum += row.Valid;
    return { ...row, day: row.date.slice(8), cumulative: cum, target };
  });
}

export function dimensions(recs, rules) {
  const dims = [...new Set(rules.map((r) => r.dimension))];
  return dims.map((dim) => {
    const mask = rules.reduce((m, r, i) => (r.dimension === dim ? m | bit(i) : m), 0);
    const failed = recs.filter((r) => r.f & mask).length;
    return { dimension: dim, pass: 100 - pct(failed, recs.length) };
  }).sort((a, b) => a.pass - b.pass);
}

export function ruleHits(recs, rules) {
  return rules.map((rule, i) => ({ ...rule, count: recs.filter((r) => has(r, i)).length }))
    .filter((r) => r.count > 0).sort((a, b) => b.count - a.count);
}

export function coverage(recs, districts) {
  return districts.map((d) => {
    const rs = recs.filter((r) => r.d === d.name);
    const valid = rs.filter((r) => r.st === 0).length;
    const cov = pct(valid, d.target);
    return {
      ...d, submitted: rs.length, valid, review: rs.filter((r) => r.st === 1).length,
      rejected: rs.filter((r) => r.st === 2).length, coverage: cov,
      submittedPct: pct(rs.length, d.target), remaining: Math.max(0, d.target - valid),
      status: cov >= 85 ? "On track" : cov >= 60 ? "Behind target" : "Critical",
    };
  }).sort((a, b) => a.coverage - b.coverage);
}

export function quotas(recs, districts, ageQuotas, genderQuotas) {
  const groups = [
    ...Object.entries(genderQuotas).map(([g, s]) => ({ key: g, label: g, test: (r) => r.g === g, share: () => s })),
    ...Object.entries(ageQuotas).map(([g, s]) => ({ key: g, label: g, test: (r) => r.ag === g, share: () => s })),
    { key: "Urban", label: "Urban", test: (r) => r.a === "Urban", share: (d) => d.urban },
    { key: "Rural", label: "Rural", test: (r) => r.a === "Rural", share: (d) => 1 - d.urban },
  ];
  const rows = districts.map((d) => {
    const valid = recs.filter((r) => r.d === d.name && r.st === 0);
    const cells = groups.map((g) => {
      const target = Math.round(d.target * g.share(d));
      const achieved = valid.filter(g.test).length;
      return { key: g.key, target, achieved, pct: pct(achieved, target) };
    });
    return { district: d.name, state: d.state, cells };
  });
  return { groups: groups.map((g) => g.label), rows };
}

export function scorecard(recs, interviewers, maxPerDay) {
  const by = new Map();
  recs.forEach((r) => {
    if (!by.has(r.i)) by.set(r.i, []);
    by.get(r.i).push(r);
  });
  return interviewers.filter((iv) => by.has(iv.id)).map((iv) => {
    const rs = by.get(iv.id);
    const n = rs.length;
    const rate = (k) => pct(rs.filter((r) => has(r, k)).length, n);
    const perDay = new Map();
    rs.forEach((r) => r.t && perDay.set(r.t, (perDay.get(r.t) || 0) + 1));
    const maxDay = Math.max(0, ...perDay.values());
    const short = rate(R.R11), straight = rate(R.R13), gps = rate(R.R14), odd = rate(R.R15);
    const rejected = pct(rs.filter((r) => r.st === 2).length, n);
    const valid = pct(rs.filter((r) => r.st === 0).length, n);
    const risk = 0.25 * short + 0.2 * straight + 0.2 * gps + 0.1 * odd + 0.25 * rejected + (maxDay > maxPerDay ? 5 : 0);
    const level = risk > 12 ? "High" : risk > 6 ? "Medium" : "Low";
    return {
      ...iv, submitted: n, valid, rejected, short, straight, gps, odd, maxDay, risk, level,
      duration: median(rs.map((r) => r.m).filter((m) => m != null)),
      action: { High: "Stop & audit 100%", Medium: "Back-check 20%, retrain", Low: "Routine 5% check" }[level],
    };
  }).sort((a, b) => b.risk - a.risk);
}

export function satisfactionByState(recs) {
  const states = [...new Set(recs.map((r) => r.s).filter(Boolean))].sort();
  return states.map((s) => {
    const rs = recs.filter((r) => r.s === s);
    const all = mean(rs.map((r) => r.q).filter((q) => q != null && q >= 1 && q <= 5));
    const clean = mean(rs.filter((r) => r.st === 0).map((r) => r.q).filter((q) => q != null));
    return { state: s, "All records": all, "Valid only": clean, gap: all != null && clean != null ? all - clean : 0 };
  });
}

export const fmt = (n, d = 0) => (n == null ? "–" : Number(n).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }));
