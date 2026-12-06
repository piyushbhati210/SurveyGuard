"""
SurveyGuard data quality pipeline.

Steps
  1. Profile the raw file (rows, missing values per column).
  2. Standardise text fields (district, gender, consent, area, phone).
  3. Run validation rules grouped by data-quality dimension:
     Completeness, Validity, Uniqueness, Consistency, Timeliness, Integrity (fieldwork).
  4. Give each record a status: Valid / Needs Review / Rejected, plus a 0-100 quality score.
  5. Build business tables: interviewer scorecard, district coverage, quota tracking,
     daily progress, issue log, and a raw-vs-clean impact comparison.

`run_pipeline(raw_df)` is pure (returns DataFrames) so the Streamlit app can reuse it
on any uploaded CSV. Running this file writes everything to data/processed/.
"""
import json
import re

import numpy as np
import pandas as pd

import config as C

# rule_id: (dimension, severity, description)
# Critical -> record excluded from the analysis-ready dataset
# Warning  -> record kept but sent for manual review / back-check call
RULES = {
    "R01": ("Completeness", "Critical", "Mandatory field missing (district or overall satisfaction)"),
    "R02": ("Completeness", "Warning",  "Demographic field missing (age / gender / education)"),
    "R03": ("Validity",     "Critical", "Rating outside the 1-5 scale"),
    "R04": ("Validity",     "Critical", f"Age outside {C.MIN_AGE}-{C.MAX_AGE}"),
    "R05": ("Validity",     "Warning",  "Invalid Indian mobile number"),
    "R06": ("Uniqueness",   "Critical", "Exact duplicate submission (re-upload)"),
    "R07": ("Uniqueness",   "Critical", "Same response ID reused with different answers"),
    "R08": ("Consistency",  "Critical", "Consent not given - cannot be used"),
    "R09": ("Consistency",  "Warning",  "District not recognised after standardisation"),
    "R10": ("Timeliness",   "Critical", "Interview date outside survey period / in future"),
    "R11": ("Integrity",    "Warning",  f"Interview shorter than {C.SHORT_DURATION_MIN} min (rushed)"),
    "R12": ("Integrity",    "Warning",  f"Interview longer than {C.LONG_DURATION_MIN} min"),
    "R13": ("Integrity",    "Warning",  "Straight-lining: same answer for every rating question"),
    "R14": ("Integrity",    "Warning",  f"GPS more than {C.GPS_MAX_KM} km from assigned district"),
    "R15": ("Integrity",    "Warning",  f"Interview outside {C.WORK_HOUR_START}:00-{C.WORK_HOUR_END}:00"),
    "R16": ("Integrity",    "Warning",  f"Interviewer did > {C.MAX_INTERVIEWS_PER_DAY} interviews that day"),
}
PENALTY = {"Critical": 40, "Warning": 15}


# ----------------------------------------------------------------- helpers
def _clean_key(v):
    return re.sub(r"\s+", " ", str(v)).strip().lower() if pd.notna(v) else None


def standardise_district(v):
    k = _clean_key(v)
    if not k:
        return np.nan
    if k in C.DISTRICT_ALIASES:
        return C.DISTRICT_ALIASES[k]
    for d in C.DISTRICTS:
        if d.lower() == k:
            return d
    return str(v).strip().title()        # unknown -> keep, flagged by R09


def map_values(series, mapping):
    return series.map(lambda v: mapping.get(_clean_key(v), np.nan) if pd.notna(v) else np.nan)


def clean_phone(v):
    if pd.isna(v):
        return np.nan, False
    digits = re.sub(r"\D", "", str(v))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    valid = bool(re.fullmatch(r"[6-9]\d{9}", digits)) and len(set(digits)) > 2
    return digits, valid


def mask_phone(p):
    return f"XXXXXX{p[-4:]}" if isinstance(p, str) and len(p) >= 4 else np.nan


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def age_group(a):
    if pd.isna(a) or a < C.MIN_AGE or a > C.MAX_AGE:
        return "Unknown"
    return "18-29" if a < 30 else "30-44" if a < 45 else "45-59" if a < 60 else "60+"


# ----------------------------------------------------------------- profiling
def profile(raw: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "column": raw.columns,
        "dtype": raw.dtypes.astype(str).values,
        "missing": raw.isna().sum().values,
        "missing_pct": (raw.isna().mean() * 100).round(2).values,
        "unique_values": raw.nunique().values,
        "example": [raw[c].dropna().iloc[0] if raw[c].notna().any() else None for c in raw.columns],
    })


# ----------------------------------------------------------------- core
def standardise(raw: pd.DataFrame, interviewers: pd.DataFrame | None) -> pd.DataFrame:
    df = raw.copy()
    df["row_no"] = np.arange(1, len(df) + 1)
    df["district_raw"] = df["district"]
    df["district"] = df["district"].map(standardise_district)
    # Fill missing district from the interviewer's assignment only for state/GPS checks (kept flagged by R01)
    if interviewers is not None:
        assign = interviewers.set_index("interviewer_id")["assigned_district"]
        df["assigned_district"] = df["interviewer_id"].map(assign)
    else:
        df["assigned_district"] = df["district"]
    df["gender"] = map_values(df["gender"], C.GENDER_MAP)
    df["consent"] = map_values(df["consent"], C.CONSENT_MAP)
    df["area_type"] = map_values(df["area_type"], C.AREA_MAP)
    df["state"] = df["state"].astype(str).str.strip().str.title().replace({"Nan": np.nan})

    phones = df["respondent_phone"].map(clean_phone)
    df["phone_valid"] = phones.map(lambda t: t[1])
    df["respondent_phone"] = phones.map(lambda t: mask_phone(t[0]))   # privacy: never keep full numbers

    for c in C.RATING_COLS + ["respondent_age", "duration_min", "gps_lat", "gps_lon", "nps_recommend_0_10"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["interview_start"] = pd.to_datetime(df["interview_start"], errors="coerce")
    df["interview_date"] = df["interview_start"].dt.strftime("%Y-%m-%d")
    df["interview_hour"] = df["interview_start"].dt.hour
    df["age_group"] = df["respondent_age"].map(age_group)
    return df


def apply_rules(df: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=df.index)
    f["R01"] = df["district"].isna() | df["q5_overall_satisfaction"].isna()
    f["R02"] = df[["respondent_age", "gender", "education"]].isna().any(axis=1)
    ratings = df[C.RATING_COLS]
    f["R03"] = ((ratings < C.RATING_MIN) | (ratings > C.RATING_MAX)).any(axis=1)
    f["R04"] = df["respondent_age"].notna() & ~df["respondent_age"].between(C.MIN_AGE, C.MAX_AGE)
    f["R05"] = ~df["phone_valid"].astype(bool)

    business_cols = [c for c in df.columns if c not in ("row_no",)]
    f["R06"] = df.duplicated(subset=[c for c in business_cols if c != "district_raw"], keep="first")
    dup_id = df["response_id"].duplicated(keep=False) & ~f["R06"]
    first_of_id = ~df["response_id"].duplicated(keep="first")
    f["R07"] = dup_id & ~first_of_id            # keep first version, reject later conflicting ones

    f["R08"] = df["consent"].ne("Yes")
    f["R09"] = df["district"].notna() & ~df["district"].isin(list(C.DISTRICTS))
    start, end = pd.Timestamp(C.SURVEY_START), pd.Timestamp(C.SURVEY_END) + pd.to_timedelta(1, unit="D")
    f["R10"] = df["interview_start"].isna() | (df["interview_start"] < start) | (df["interview_start"] >= end)

    f["R11"] = df["duration_min"] < C.SHORT_DURATION_MIN
    f["R12"] = df["duration_min"] > C.LONG_DURATION_MIN
    valid_scale = ratings.apply(lambda s: s.between(C.RATING_MIN, C.RATING_MAX)).all(axis=1)
    f["R13"] = valid_scale & (ratings.nunique(axis=1) == 1)

    ref = df["district"].where(df["district"].isin(list(C.DISTRICTS)), df["assigned_district"])
    lat0 = ref.map(lambda d: C.DISTRICTS.get(d, (None, np.nan))[1])
    lon0 = ref.map(lambda d: C.DISTRICTS.get(d, (None, np.nan, np.nan))[2])
    df["gps_distance_km"] = haversine_km(df["gps_lat"], df["gps_lon"], lat0, lon0).round(1)
    f["R14"] = df["gps_distance_km"] > C.GPS_MAX_KM
    f["R15"] = (df["interview_hour"] < C.WORK_HOUR_START) | (df["interview_hour"] >= C.WORK_HOUR_END)

    per_day = df[~f["R06"]].groupby(["interviewer_id", "interview_date"])["response_id"].transform("count")
    f["R16"] = (per_day.reindex(df.index).fillna(0) > C.MAX_INTERVIEWS_PER_DAY)
    return f.fillna(False).astype(bool)


def score_records(df: pd.DataFrame, flags: pd.DataFrame) -> pd.DataFrame:
    crit = [r for r, v in RULES.items() if v[1] == "Critical"]
    warn = [r for r, v in RULES.items() if v[1] == "Warning"]
    out = df.copy()
    for r in RULES:
        out[f"flag_{r}"] = flags[r].astype(int)
    out["critical_issues"] = flags[crit].sum(axis=1)
    out["warning_issues"] = flags[warn].sum(axis=1)
    out["issue_list"] = flags.apply(lambda row: ", ".join(r for r in RULES if row[r]), axis=1)
    out["record_status"] = np.select(
        [out["critical_issues"] > 0, out["warning_issues"] > 0], ["Rejected", "Needs Review"], "Valid")
    out["dq_score"] = (100 - out["critical_issues"] * PENALTY["Critical"]
                       - out["warning_issues"] * PENALTY["Warning"]).clip(lower=0)
    return out


def issue_log(scored: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for r, (dim, sev, desc) in RULES.items():
        hit = scored[scored[f"flag_{r}"] == 1]
        rows.append(pd.DataFrame({
            "row_no": hit["row_no"], "response_id": hit["response_id"],
            "interviewer_id": hit["interviewer_id"], "district": hit["district"],
            "interview_date": hit["interview_date"],
            "rule_id": r, "dimension": dim, "severity": sev, "rule_description": desc}))
    return pd.concat(rows, ignore_index=True)


def _status_counts(scored: pd.DataFrame, key: str) -> pd.DataFrame:
    ct = pd.crosstab(scored[key], scored["record_status"])
    for c in ["Valid", "Needs Review", "Rejected"]:
        if c not in ct:
            ct[c] = 0
    return ct.rename(columns={"Valid": "valid", "Needs Review": "needs_review", "Rejected": "rejected"})[
        ["valid", "needs_review", "rejected"]]


def interviewer_scorecard(scored: pd.DataFrame, interviewers: pd.DataFrame | None) -> pd.DataFrame:
    g = scored.groupby("interviewer_id")
    st = _status_counts(scored, "interviewer_id")
    dup = (scored["flag_R06"] + scored["flag_R07"]) > 0
    sc = pd.DataFrame({
        "submitted": g.size(),
        "valid": st["valid"],
        "needs_review": st["needs_review"],
        "rejected": st["rejected"],
        "median_duration_min": g["duration_min"].median().round(1),
        "short_interview_rate": g["flag_R11"].mean(),
        "straightlining_rate": g["flag_R13"].mean(),
        "gps_mismatch_rate": g["flag_R14"].mean(),
        "odd_hour_rate": g["flag_R15"].mean(),
        "duplicate_rate": dup.groupby(scored["interviewer_id"]).mean(),
        "max_interviews_one_day": scored.groupby(["interviewer_id", "interview_date"]).size()
                                        .groupby(level=0).max(),
        "avg_dq_score": g["dq_score"].mean().round(1),
    }).reset_index()
    sc["valid_rate"] = sc["valid"] / sc["submitted"]
    sc["rejection_rate"] = sc["rejected"] / sc["submitted"]
    # Weighted risk score (0-100): integrity signals that point to fabricated / poor fieldwork
    sc["risk_score"] = (100 * (0.25 * sc.short_interview_rate + 0.20 * sc.straightlining_rate
                               + 0.20 * sc.gps_mismatch_rate + 0.10 * sc.odd_hour_rate
                               + 0.25 * sc.rejection_rate)
                        + np.where(sc.max_interviews_one_day > C.MAX_INTERVIEWS_PER_DAY, 5, 0)).round(1)
    sc["risk_level"] = pd.cut(sc["risk_score"], [-1, 6, 12, 1000], labels=["Low", "Medium", "High"]).astype(str)
    sc["recommended_action"] = sc["risk_level"].map({
        "Low": "Routine 5% back-check",
        "Medium": "Back-check 20% of interviews + refresher training",
        "High": "Stop fieldwork, audit 100% of interviews, supervisor visit"})
    for c in [c for c in sc.columns if c.endswith("_rate")]:
        sc[c] = (sc[c] * 100).round(1)
    if interviewers is not None:
        sc = interviewers.merge(sc, on="interviewer_id", how="right")
    return sc.sort_values("risk_score", ascending=False)


def district_coverage(scored: pd.DataFrame) -> pd.DataFrame:
    s = scored[scored["district"].isin(list(C.DISTRICTS))]
    g = s.groupby("district")
    st = _status_counts(s, "district")
    cov = pd.DataFrame({
        "submitted": g.size(),
        "valid": st["valid"],
        "needs_review": st["needs_review"],
        "rejected": st["rejected"],
        "avg_dq_score": g["dq_score"].mean().round(1),
        "urban_share_achieved": s["area_type"].eq("Urban").groupby(s["district"]).mean().round(3),
    }).rename_axis("district").reset_index()
    ref = pd.DataFrame([{"district": d, "state": v[0], "latitude": v[1], "longitude": v[2],
                         "urban_share_target": v[3], "completes_target": v[5]} for d, v in C.DISTRICTS.items()])
    cov = ref.merge(cov, on="district", how="left").fillna({"submitted": 0, "valid": 0, "needs_review": 0, "rejected": 0})
    cov["usable"] = cov["valid"] + cov["needs_review"]
    cov["coverage_pct"] = (100 * cov["valid"] / cov["completes_target"]).round(1)
    cov["remaining_to_target"] = (cov["completes_target"] - cov["valid"]).clip(lower=0).astype(int)
    cov["coverage_status"] = pd.cut(cov["coverage_pct"], [-1, 60, 85, 10_000],
                                    labels=["Critical - low coverage", "Behind target", "On track"]).astype(str)
    return cov.sort_values("coverage_pct")


def quota_tracking(scored: pd.DataFrame) -> pd.DataFrame:
    valid = scored[scored["record_status"] == "Valid"]
    rows = []
    for d, v in C.DISTRICTS.items():
        target_total = v[5]
        dv = valid[valid["district"] == d]
        for dim, quotas, col in [("Gender", C.GENDER_QUOTAS, "gender"), ("Age group", C.AGE_QUOTAS, "age_group"),
                                 ("Area", {"Urban": v[3], "Rural": 1 - v[3]}, "area_type")]:
            for grp, share in quotas.items():
                tgt = round(target_total * share)
                ach = int((dv[col] == grp).sum())
                rows.append({"district": d, "state": v[0], "quota_dimension": dim, "quota_group": grp,
                             "target": tgt, "achieved": ach,
                             "achievement_pct": round(100 * ach / tgt, 1) if tgt else None})
    q = pd.DataFrame(rows)
    q["quota_status"] = pd.cut(q["achievement_pct"], [-1, 70, 95, 10_000],
                               labels=["Behind", "Close", "Met"]).astype(str)
    return q


def daily_progress(scored: pd.DataFrame) -> pd.DataFrame:
    s = scored[scored["interview_start"].notna()]
    d = s.pivot_table(index="interview_date", columns="record_status", values="response_id",
                      aggfunc="count", fill_value=0).reset_index()
    for c in ["Valid", "Needs Review", "Rejected"]:
        if c not in d:
            d[c] = 0
    d["submitted"] = d[["Valid", "Needs Review", "Rejected"]].sum(axis=1)
    d["cumulative_valid"] = d["Valid"].cumsum()
    return d.rename(columns={"Valid": "valid", "Needs Review": "needs_review", "Rejected": "rejected"})


def impact_summary(raw: pd.DataFrame, scored: pd.DataFrame) -> pd.DataFrame:
    """How much would bad data have changed the headline survey results?"""
    raw_r = pd.to_numeric(raw["q5_overall_satisfaction"], errors="coerce")
    clean = scored.loc[scored["record_status"] == "Valid"]
    rows = []
    for label, r in [("Raw data (as received)", raw_r),
                     ("Analysis-ready (Valid only)", clean["q5_overall_satisfaction"])]:
        r = r.dropna()
        rows.append({"dataset": label, "records": int(len(r)),
                     "avg_overall_satisfaction": round(r.mean(), 3),
                     "pct_satisfied_4_5": round(100 * r.isin([4, 5]).mean(), 1),
                     "pct_impossible_values": round(100 * (~r.between(1, 5)).mean(), 2)})
    return pd.DataFrame(rows)


def run_pipeline(raw: pd.DataFrame, interviewers: pd.DataFrame | None = None) -> dict:
    prof = profile(raw)
    df = standardise(raw, interviewers)
    flags = apply_rules(df)
    scored = score_records(df, flags)
    total = len(scored)
    status = scored["record_status"].value_counts()
    dims = {}
    for dim in sorted({v[0] for v in RULES.values()}):
        cols = [f"flag_{r}" for r, v in RULES.items() if v[0] == dim]
        dims[dim] = round(100 * (1 - (scored[cols].sum(axis=1) > 0).mean()), 2)
    summary = {
        "total_records": int(total),
        "valid": int(status.get("Valid", 0)),
        "needs_review": int(status.get("Needs Review", 0)),
        "rejected": int(status.get("Rejected", 0)),
        "valid_pct": round(100 * status.get("Valid", 0) / total, 1),
        "avg_dq_score": round(scored["dq_score"].mean(), 1),
        "dimension_pass_pct": dims,
        "rule_hits": {r: int(flags[r].sum()) for r in RULES},
    }
    rules = pd.DataFrame([{"rule_id": r, "dimension": v[0], "severity": v[1], "description": v[2],
                           "records_flagged": int(flags[r].sum()),
                           "pct_of_records": round(100 * flags[r].mean(), 2)} for r, v in RULES.items()])
    return {
        "profile": prof, "validated": scored, "analysis_ready": scored[scored["record_status"] == "Valid"],
        "review_queue": scored[scored["record_status"] == "Needs Review"], "rules": rules,
        "issue_log": issue_log(scored), "interviewers": interviewer_scorecard(scored, interviewers),
        "districts": district_coverage(scored), "quota": quota_tracking(scored),
        "daily": daily_progress(scored), "impact": impact_summary(raw, scored), "summary": summary,
    }


OUTPUT_COLS = ["row_no", "response_id", "interviewer_id", "state", "district", "district_raw", "area_type",
               "interview_start", "interview_date", "interview_hour", "duration_min", "gps_lat", "gps_lon",
               "gps_distance_km", "respondent_age", "age_group", "gender", "education", "occupation",
               "monthly_income_band", "interview_language", "respondent_phone", "consent",
               *C.RATING_COLS, "nps_recommend_0_10"]


def main():
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(C.RAW_FILE, dtype=str)
    interviewers = pd.read_csv(C.REF / "interviewers.csv")
    out = run_pipeline(raw, interviewers)

    keep = OUTPUT_COLS + [f"flag_{r}" for r in RULES] + ["critical_issues", "warning_issues",
                                                          "issue_list", "record_status", "dq_score"]
    out["validated"][keep].to_csv(C.PROCESSED / "survey_validated.csv", index=False)
    out["analysis_ready"][OUTPUT_COLS + ["dq_score"]].to_csv(C.PROCESSED / "survey_analysis_ready.csv", index=False)
    out["review_queue"][OUTPUT_COLS + ["issue_list", "dq_score"]].to_csv(C.PROCESSED / "review_queue.csv", index=False)
    for name in ["profile", "rules", "issue_log", "interviewers", "districts", "quota", "daily", "impact"]:
        fname = {"profile": "data_profile", "rules": "validation_rules", "interviewers": "interviewer_scorecard",
                 "districts": "district_coverage", "quota": "quota_tracking", "daily": "daily_progress",
                 "impact": "raw_vs_clean_impact"}.get(name, name)
        out[name].to_csv(C.PROCESSED / f"{fname}.csv", index=False)
    with open(C.PROCESSED / "summary.json", "w") as fh:
        json.dump(out["summary"], fh, indent=2)
    write_report(out)

    s = out["summary"]
    print(f"Records: {s['total_records']:,} | Valid {s['valid']:,} ({s['valid_pct']}%) | "
          f"Needs review {s['needs_review']:,} | Rejected {s['rejected']:,} | Avg DQ score {s['avg_dq_score']}")
    print(out["rules"][["rule_id", "severity", "records_flagged", "description"]].to_string(index=False))
    print("\nTop risk interviewers:")
    print(out["interviewers"].head(5)[["interviewer_id", "assigned_district", "submitted", "risk_score",
                                       "risk_level"]].to_string(index=False))
    print("\nImpact of cleaning:\n", out["impact"].to_string(index=False))


def write_report(out: dict):
    s, imp = out["summary"], out["impact"]
    iv, cov = out["interviewers"], out["districts"]
    high = iv[iv.risk_level == "High"]
    low_cov = cov[cov.coverage_status != "On track"]
    raw_avg, clean_avg = imp.iloc[0]["avg_overall_satisfaction"], imp.iloc[1]["avg_overall_satisfaction"]
    lines = [
        "# SurveyGuard - Data Quality Report",
        "",
        "_Household Consumer Sentiment Survey, Nov 2026 (synthetic demo data)_",
        "",
        "## Headline numbers",
        f"- Records received: **{s['total_records']:,}**",
        f"- Valid (analysis-ready): **{s['valid']:,} ({s['valid_pct']}%)**",
        f"- Needs manual review / back-check: **{s['needs_review']:,}**",
        f"- Rejected: **{s['rejected']:,}**",
        f"- Average data quality score: **{s['avg_dq_score']} / 100**",
        "",
        "## Data quality by dimension (% of records passing)",
        *[f"- {k}: {v}%" for k, v in s["dimension_pass_pct"].items()],
        "",
        "## Key findings",
        f"1. **{len(high)} interviewer(s) are high risk**: "
        + ", ".join(f"{r.interviewer_id} ({r.assigned_district}, risk {r.risk_score})" for r in high.itertuples())
        + ". Their interviews show rushed durations, straight-lining, GPS mismatch or duplicates.",
        f"2. **{len(low_cov)} district(s) are behind target**: "
        + ", ".join(f"{r.district} ({r.coverage_pct}%)" for r in low_cov.head(6).itertuples()) + ".",
        f"3. **Bad data changes the answer**: average overall satisfaction is {raw_avg} in raw data "
        f"vs {clean_avg} after cleaning (difference {raw_avg - clean_avg:+.2f} on a 5-point scale).",
        "",
        "## Recommended actions",
        "- Pause and audit high-risk interviewers; re-interview a sample of their respondents.",
        "- Re-allocate field staff to low-coverage districts before the survey closes.",
        "- Call back respondents in the review queue (rushed / straight-lined / GPS issues).",
        "- Add form-level validation (1-5 scale lock, age range, mandatory consent) to prevent errors at source.",
        "",
        "## Rule summary",
        "| Rule | Dimension | Severity | Records | Description |",
        "|---|---|---|---|---|",
        *[f"| {r.rule_id} | {r.dimension} | {r.severity} | {r.records_flagged} | {r.description} |"
          for r in out["rules"].itertuples()],
    ]
    (C.REPORTS / "data_quality_report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
