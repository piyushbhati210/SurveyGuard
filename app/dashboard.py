"""
SurveyGuard - Field Research Monitoring Dashboard (Streamlit)

Run from the SurveyGuard folder:
    streamlit run app/dashboard.py
"""
import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import config as C  # noqa: E402
import clean_validate as CV  # noqa: E402

st.set_page_config(page_title="SurveyGuard", page_icon="🛡️", layout="wide")

# ---- palette (validated reference palette) ----
BLUE, ORANGE = "#257de0", "#f47230"
STATUS = {"Valid": "#0aac23", "Needs Review": "#fbb315", "Rejected": "#dc3c3d"}
RISK = {"Low": "#0aac23", "Medium": "#fbb315", "High": "#dc3c3d"}
SEVERITY = {"Warning": "#fbb315", "Critical": "#dc3c3d"}
COVERAGE = {"On track": "#0aac23", "Behind target": "#fbb315", "Critical - low coverage": "#dc3c3d"}
SEQ = ["#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#0e3d7e"]
STATUS_ORDER = ["Valid", "Needs Review", "Rejected"]


def style(fig, h=360):
    fig.update_layout(template="plotly_white", height=h, margin=dict(l=10, r=10, t=50, b=10),
                      font=dict(color="#191919", size=12), title_font=dict(size=15),
                      legend=dict(orientation="h", yanchor="top", y=-0.18, x=0, title=None),
                      hoverlabel=dict(bgcolor="white"))
    fig.update_xaxes(showgrid=False, linecolor="#d9d9d9")
    fig.update_yaxes(gridcolor="#efefef", zeroline=False)
    return fig


@st.cache_data
def load():
    p = C.PROCESSED
    if not (p / "survey_validated.csv").exists():
        return None
    v = pd.read_csv(p / "survey_validated.csv", parse_dates=["interview_start"])
    iv = pd.read_csv(C.REF / "interviewers.csv")
    summary = json.loads((p / "summary.json").read_text())
    impact = pd.read_csv(p / "raw_vs_clean_impact.csv")
    rules = pd.read_csv(p / "validation_rules.csv")
    raw = pd.read_csv(C.RAW_FILE, dtype=str)
    return v, iv, summary, impact, rules, raw


data = load()
if data is None:
    st.error("Processed data not found. Run `python run_all.py` first.")
    st.stop()
validated, interviewers, summary, impact, rules, raw = data

# ---------------------------------------------------------------- sidebar
st.sidebar.title("🛡️ SurveyGuard")
st.sidebar.caption("Survey Data Quality & Field Research Monitoring")
UNKNOWN = "(Missing / unrecognised)"
validated["district_f"] = validated["district"].where(validated["district"].isin(list(C.DISTRICTS)), UNKNOWN)
states = sorted({v[0] for v in C.DISTRICTS.values()})
sel_states = st.sidebar.multiselect("State", states, default=states)
dist_opts = [d for d, v in C.DISTRICTS.items() if v[0] in sel_states] + [UNKNOWN]
sel_dist = st.sidebar.multiselect("District", dist_opts, default=dist_opts)
dmin, dmax = pd.Timestamp(C.SURVEY_START).date(), pd.Timestamp(C.SURVEY_END).date()
sel_dates = st.sidebar.date_input("Interview date range", (dmin, dmax), min_value=dmin, max_value=dmax)
area = st.sidebar.radio("Area", ["All", "Urban", "Rural"], horizontal=True)
st.sidebar.divider()
st.sidebar.markdown("**Survey:** Household Consumer Sentiment, Nov 2026  \n"
                    "**Coverage:** 5 states · 20 districts · 40 interviewers  \n"
                    "_Synthetic demo data_")

f = validated
if len(sel_states) < len(states):
    f = f[f["state"].isin(sel_states)]
f = f[f["district_f"].isin(sel_dist)]
# Only filter on date when the user narrows it, so undated / out-of-period records stay visible by default
if isinstance(sel_dates, tuple) and len(sel_dates) == 2 and tuple(sel_dates) != (dmin, dmax):
    d0, d1 = pd.Timestamp(sel_dates[0]), pd.Timestamp(sel_dates[1]) + pd.Timedelta(days=1)
    f = f[(f["interview_start"] >= d0) & (f["interview_start"] < d1)]
if area != "All":
    f = f[f["area_type"] == area]
if f.empty:
    st.warning("No records match the filters.")
    st.stop()

sel_targets = {d: v for d, v in C.DISTRICTS.items() if d in sel_dist}

# ---------------------------------------------------------------- header
st.title("SurveyGuard · Field Research Monitoring")
st.caption("Every survey record is checked against 16 data-quality rules before it reaches analysis. "
           "**Valid** → analysis-ready · **Needs Review** → back-check call · **Rejected** → excluded.")

tabs = st.tabs(["📊 Overview", "🗺️ Field Progress", "🧑‍💼 Interviewer Monitoring",
                "🔍 Data Quality", "💡 Impact & Insights", "📤 Validate a New File"])

n = len(f)
cnt = f["record_status"].value_counts()
target_total = sum(v[5] for v in sel_targets.values()) or 1

# ================================================================ OVERVIEW
with tabs[0]:
    k = st.columns(6)
    k[0].metric("Interviews submitted", f"{n:,}")
    k[1].metric("Valid (analysis-ready)", f"{cnt.get('Valid', 0):,}", f"{100*cnt.get('Valid',0)/n:.1f}%",
                delta_color="off")
    k[2].metric("Needs review", f"{cnt.get('Needs Review', 0):,}", f"{100*cnt.get('Needs Review',0)/n:.1f}%",
                delta_color="off")
    k[3].metric("Rejected", f"{cnt.get('Rejected', 0):,}", f"{100*cnt.get('Rejected',0)/n:.1f}%",
                delta_color="off")
    k[4].metric("Target achieved", f"{100*cnt.get('Valid',0)/target_total:.0f}%",
                f"{cnt.get('Valid',0):,} of {target_total:,}", delta_color="off")
    k[5].metric("Avg data-quality score", f"{f['dq_score'].mean():.1f} / 100")

    c1, c2 = st.columns([3, 2])
    in_period = f[f["interview_date"].between(C.SURVEY_START, C.SURVEY_END)]
    daily = (in_period.groupby(["interview_date", "record_status"])
             .size().reset_index(name="interviews"))
    fig = px.bar(daily, x="interview_date", y="interviews", color="record_status",
                 color_discrete_map=STATUS, category_orders={"record_status": STATUS_ORDER},
                 title="Daily interviews by validation status")
    fig.update_traces(marker_line_color="white", marker_line_width=1)
    fig.update_layout(xaxis_title=None, yaxis_title="Interviews")
    c1.plotly_chart(style(fig), width="stretch")

    dims = {}
    for dim in sorted({v[0] for v in CV.RULES.values()}):
        cols = [f"flag_{r}" for r, v in CV.RULES.items() if v[0] == dim]
        dims[dim] = round(100 * (1 - (f[cols].sum(axis=1) > 0).mean()), 1)
    dd = pd.DataFrame({"dimension": list(dims), "pass_pct": list(dims.values())}).sort_values("pass_pct")
    fig = px.bar(dd, x="pass_pct", y="dimension", orientation="h", text="pass_pct",
                 title="Records passing each data-quality dimension (%)", color_discrete_sequence=[BLUE])
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False)
    fig.update_layout(xaxis_title=None, yaxis_title=None, xaxis_range=[min(dd.pass_pct.min() - 5, 85), 100.5])
    c2.plotly_chart(style(fig), width="stretch")

    dp = daily.pivot_table(index="interview_date", columns="record_status", values="interviews",
                           fill_value=0).reindex(columns=STATUS_ORDER, fill_value=0)
    cum = dp["Valid"].cumsum().reset_index(name="cumulative_valid")
    fig = go.Figure()
    fig.add_scatter(x=cum["interview_date"], y=cum["cumulative_valid"], mode="lines+markers",
                    line=dict(color=BLUE, width=2), marker=dict(size=6), name="Cumulative valid")
    fig.add_hline(y=target_total, line_dash="dash", line_color="#666666",
                  annotation_text=f"Target {target_total:,}", annotation_position="top left")
    fig.update_layout(title="Progress towards the valid-interview target", xaxis_title=None,
                      yaxis_title="Valid interviews", showlegend=False, hovermode="x unified")
    st.plotly_chart(style(fig, 320), width="stretch")

# ================================================================ FIELD PROGRESS
with tabs[1]:
    cov = CV.district_coverage(f)
    cov = cov[cov["district"].isin(sel_targets)]
    c1, c2 = st.columns([3, 2])
    cs = cov.sort_values("coverage_pct")
    fig = px.bar(cs, x="coverage_pct", y="district", orientation="h", color="coverage_status",
                 color_discrete_map=COVERAGE, text="coverage_pct",
                 hover_data={"valid": True, "completes_target": True, "submitted": True, "coverage_status": False},
                 title="District coverage: valid interviews as % of target")
    fig.add_vline(x=100, line_dash="dash", line_color="#666666")
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside", cliponaxis=False)
    fig.update_layout(xaxis_title="% of target", yaxis_title=None)
    c1.plotly_chart(style(fig, 560), width="stretch")

    fig = px.scatter_geo(cov, lat="latitude", lon="longitude", size="submitted", color="coverage_pct",
                         color_continuous_scale=SEQ, hover_name="district",
                         hover_data={"coverage_pct": ":.0f", "valid": True, "latitude": False, "longitude": False},
                         title="Where interviews are coming from", size_max=28)
    fig.update_geos(fitbounds="locations", showcountries=True, countrycolor="#bbbbbb",
                    showland=True, landcolor="#f7f7f7", showsubunits=True, subunitcolor="#dddddd")
    fig.update_traces(marker_line_color="white", marker_line_width=1)
    fig.update_layout(coloraxis_colorbar=dict(title="Cov %"))
    c2.plotly_chart(style(fig, 560), width="stretch")

    st.subheader("Sample quota tracking (valid interviews vs target mix)")
    st.caption("Market research samples must match the population mix. Cells below 70% mean the "
               "field team must specifically find more respondents of that group.")
    q = CV.quota_tracking(f)
    q = q[q["district"].isin(sel_targets)]
    q["group"] = q["quota_dimension"] + ": " + q["quota_group"]
    heat = q.pivot_table(index="district", columns="group", values="achievement_pct")
    order = [f"Gender: {g}" for g in C.GENDER_QUOTAS] + [f"Age group: {g}" for g in C.AGE_QUOTAS] + \
            ["Area: Urban", "Area: Rural"]
    heat = heat[[c for c in order if c in heat.columns]]
    fig = px.imshow(heat.clip(upper=150), text_auto=".0f", aspect="auto", zmin=0, zmax=150,
                    color_continuous_scale=[[0, "#dc3c3d"], [0.47, "#fbb315"], [0.63, "#efefef"], [1, BLUE]],
                    labels=dict(color="% of quota"))
    fig.update_xaxes(side="bottom", title=None)
    fig.update_yaxes(title=None)
    st.plotly_chart(style(fig, 620), width="stretch")

    show = cov[["state", "district", "completes_target", "submitted", "valid", "needs_review", "rejected",
                "coverage_pct", "remaining_to_target", "coverage_status"]]
    st.dataframe(show, width="stretch", hide_index=True)

# ================================================================ INTERVIEWERS
with tabs[2]:
    sc = CV.interviewer_scorecard(f, interviewers)
    hi = sc[sc["risk_level"] == "High"]
    k = st.columns(4)
    k[0].metric("Active interviewers", f"{len(sc)}")
    k[1].metric("🔴 High risk", f"{len(hi)}")
    k[2].metric("🟡 Medium risk", f"{(sc.risk_level == 'Medium').sum()}")
    k[3].metric("Median interview length", f"{f['duration_min'].median():.1f} min")
    if len(hi):
        st.error("**Action needed:** " + "; ".join(
            f"**{r.interviewer_id}** ({r.interviewer_name}, {r.assigned_district}) - risk {r.risk_score}"
            for r in hi.itertuples()) + ". Recommended: stop fieldwork and audit 100% of interviews.")

    c1, c2 = st.columns(2)
    top = sc.head(15).sort_values("risk_score")
    fig = px.bar(top, x="risk_score", y="interviewer_id", orientation="h", color="risk_level",
                 color_discrete_map=RISK, category_orders={"risk_level": ["High", "Medium", "Low"]},
                 hover_data=["interviewer_name", "assigned_district", "submitted"],
                 title="Interviewer risk score (top 15)")
    fig.update_layout(xaxis_title="Risk score (0-100)", yaxis_title=None,
                      yaxis={"categoryorder": "array", "categoryarray": top["interviewer_id"].tolist()})
    c1.plotly_chart(style(fig, 460), width="stretch")

    fig = px.scatter(sc, x="short_interview_rate", y="straightlining_rate", size="submitted",
                     color="risk_level", color_discrete_map=RISK, hover_name="interviewer_id",
                     category_orders={"risk_level": ["High", "Medium", "Low"]},
                     hover_data=["assigned_district", "gps_mismatch_rate", "median_duration_min"],
                     title="Rushed interviews vs straight-lining (bubble = volume)")
    fig.update_traces(marker_line_color="white", marker_line_width=2)
    fig.update_layout(xaxis_title="% interviews under 5 min", yaxis_title="% straight-lined answers")
    for r in hi.itertuples():
        fig.add_annotation(x=r.short_interview_rate, y=r.straightlining_rate, text=r.interviewer_id,
                           showarrow=False, yshift=18, font=dict(size=11))
    c2.plotly_chart(style(fig, 460), width="stretch")

    st.subheader("Interviewer scorecard")
    cols = ["interviewer_id", "interviewer_name", "assigned_district", "supervisor_id", "submitted", "valid_rate",
            "median_duration_min", "short_interview_rate", "straightlining_rate", "gps_mismatch_rate",
            "odd_hour_rate", "duplicate_rate", "max_interviews_one_day", "risk_score", "risk_level",
            "recommended_action"]
    st.dataframe(sc[cols], width="stretch", hide_index=True,
                 column_config={"risk_score": st.column_config.ProgressColumn("risk_score", min_value=0,
                                                                              max_value=50, format="%.1f")})

    st.subheader("Drill down")
    who = st.selectbox("Interviewer", sc["interviewer_id"].tolist())
    w = f[f["interviewer_id"] == who]
    c1, c2 = st.columns(2)
    per_day = w[w["interview_date"].between(C.SURVEY_START, C.SURVEY_END)].groupby("interview_date").size().reset_index(name="interviews")
    fig = px.bar(per_day, x="interview_date", y="interviews", title=f"{who}: interviews per day",
                 color_discrete_sequence=[BLUE])
    fig.add_hline(y=C.MAX_INTERVIEWS_PER_DAY, line_dash="dash", line_color="#dc3c3d",
                  annotation_text="Realistic max / day")
    fig.update_layout(xaxis_title=None, yaxis_title="Interviews")
    c1.plotly_chart(style(fig, 320), width="stretch")
    fig = px.histogram(w, x="duration_min", nbins=30, title=f"{who}: interview duration (min)",
                       color_discrete_sequence=[BLUE])
    fig.add_vline(x=C.SHORT_DURATION_MIN, line_dash="dash", line_color="#dc3c3d",
                  annotation_text="5 min minimum")
    fig.update_traces(marker_line_color="white", marker_line_width=1)
    fig.update_layout(xaxis_title="Minutes", yaxis_title="Interviews")
    c2.plotly_chart(style(fig, 320), width="stretch")

# ================================================================ DATA QUALITY
with tabs[3]:
    hits = pd.DataFrame([{"rule": f"{r} · {v[2]}", "rule_id": r, "dimension": v[0], "severity": v[1],
                          "records": int(f[f'flag_{r}'].sum())} for r, v in CV.RULES.items()])
    hits = hits[hits.records > 0].sort_values("records")
    fig = px.bar(hits, x="records", y="rule", orientation="h", color="severity", color_discrete_map=SEVERITY,
                 text="records", hover_data=["dimension"], title="Records flagged by each validation rule")
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(xaxis_title="Records", yaxis_title=None)
    st.plotly_chart(style(fig, 520), width="stretch")

    c1, c2 = st.columns(2)
    long = f.melt(id_vars=["district"], value_vars=[f"flag_{r}" for r in CV.RULES], var_name="rule",
                  value_name="hit")
    long = long[long.hit == 1]
    long["rule"] = long["rule"].str.replace("flag_", "")
    hm = long.pivot_table(index="district", columns="rule", values="hit", aggfunc="sum", fill_value=0)
    fig = px.imshow(hm, text_auto=True, aspect="auto", color_continuous_scale=SEQ,
                    title="Issue hotspots: district × rule")
    fig.update_xaxes(side="bottom", title=None)
    fig.update_yaxes(title=None)
    c1.plotly_chart(style(fig, 560), width="stretch")

    st_district = (f.groupby(["district", "record_status"]).size().reset_index(name="records"))
    fig = px.bar(st_district, x="records", y="district", color="record_status", orientation="h",
                 color_discrete_map=STATUS, category_orders={"record_status": STATUS_ORDER},
                 title="Record status by district")
    fig.update_traces(marker_line_color="white", marker_line_width=1)
    fig.update_layout(xaxis_title="Records", yaxis_title=None, yaxis={"categoryorder": "total ascending"})
    c2.plotly_chart(style(fig, 560), width="stretch")

    st.subheader("Validation rules")
    st.dataframe(rules, width="stretch", hide_index=True)

    st.subheader("Record explorer")
    pick = st.multiselect("Status", STATUS_ORDER, default=["Needs Review", "Rejected"])
    ex = f[f["record_status"].isin(pick)][["response_id", "interviewer_id", "district", "interview_start",
                                           "duration_min", "respondent_age", "gender", "consent",
                                           "q5_overall_satisfaction", "gps_distance_km", "issue_list",
                                           "record_status", "dq_score"]]
    st.dataframe(ex, width="stretch", hide_index=True, height=360)
    st.download_button("⬇️ Download back-check list (CSV)", ex.to_csv(index=False), "back_check_list.csv",
                       "text/csv")

# ================================================================ IMPACT
with tabs[4]:
    st.subheader("Does bad data change the survey result?")
    st.caption("Compare the headline satisfaction score from data **as received** versus the **cleaned** data.")
    r0, r1 = impact.iloc[0], impact.iloc[1]
    k = st.columns(3)
    k[0].metric("Avg satisfaction - raw data", f"{r0.avg_overall_satisfaction:.2f}")
    k[1].metric("Avg satisfaction - cleaned data", f"{r1.avg_overall_satisfaction:.2f}",
                f"{r1.avg_overall_satisfaction - r0.avg_overall_satisfaction:+.2f}", delta_color="off")
    k[2].metric("Impossible values in raw data", f"{r0.pct_impossible_values:.2f}%")

    v = validated.copy()
    v["q5_in_range"] = v["q5_overall_satisfaction"].where(v["q5_overall_satisfaction"].between(1, 5))
    comp = pd.concat([
        v.groupby("district")["q5_in_range"].mean().rename("All records"),
        v[v.record_status == "Valid"].groupby("district")["q5_overall_satisfaction"].mean().rename("Valid only"),
    ], axis=1).dropna().reset_index()
    comp["gap"] = comp["All records"] - comp["Valid only"]
    comp = comp.sort_values("gap", ascending=False).head(8)
    cm = comp.melt(id_vars=["district", "gap"], var_name="dataset", value_name="avg_satisfaction")
    fig = px.bar(cm, x="district", y="avg_satisfaction", color="dataset", barmode="group",
                 color_discrete_map={"All records": ORANGE, "Valid only": BLUE},
                 title="Average overall satisfaction (1-5): all records vs valid only - districts with the biggest gap")
    fig.update_layout(xaxis_title=None, yaxis_title="Avg satisfaction", yaxis_range=[1, 5], bargap=0.3,
                      bargroupgap=0.08)
    st.plotly_chart(style(fig, 400), width="stretch")

    qall = CV.quota_tracking(validated)
    q60 = qall.loc[qall.quota_group == "60+", "achievement_pct"].mean()
    n60 = int((qall.loc[qall.quota_group == "60+", "achievement_pct"] < 70).sum())
    th = validated[validated.district == "Thane"]
    i7 = validated[validated.interviewer_id == "INT07"]
    st.markdown(f"""
#### Key insights for the field manager
1. **Thane looks complete but isn't.** It submitted **{len(th)}** interviews (above the 300 target) but only
   **{(th.record_status == 'Valid').sum()}** are valid. Interviewer **INT07** submitted {len(i7)} interviews,
   {100*i7.flag_R11.mean():.0f}% under 5 minutes and {100*i7.flag_R13.mean():.0f}% straight-lined. Raw data
   **overstates Maharashtra's satisfaction** because of this.
2. **Patna has a location problem.** Interviewer **INT18** logged {100*validated[validated.interviewer_id=='INT18'].flag_R14.mean():.0f}%
   of interviews more than 30 km from Patna, many before 8 am or after 9 pm. These need GPS-verified back-checks.
3. **Remote districts are behind.** Darjeeling, Murshidabad and Gaya are under 60% of target - field
   staff should be moved there before the survey closes.
4. **Older respondents are under-sampled.** 60+ respondents reached only **{q60:.0f}%** of their quota on
   average ({n60} of 20 districts below 70%), so results lean towards younger opinions unless weighted.
5. **{summary['rule_hits']['R08']} interviews had no consent** and were excluded - a data-governance requirement.
""")

# ================================================================ UPLOAD
with tabs[5]:
    st.subheader("Validate any survey CSV with the same rules")
    st.caption("Upload a file with the same columns as `data/raw/survey_responses_raw.csv` "
               "(e.g. a new day's export from the field app). Nothing is stored.")
    up = st.file_uploader("Survey CSV", type="csv")
    if up is not None:
        try:
            new = pd.read_csv(up, dtype=str)
            missing = [c for c in raw.columns if c not in new.columns]
            if missing:
                st.error(f"Missing columns: {', '.join(missing)}")
            else:
                res = CV.run_pipeline(new, interviewers)
                s = res["summary"]
                k = st.columns(4)
                k[0].metric("Records", f"{s['total_records']:,}")
                k[1].metric("Valid", f"{s['valid']:,}", f"{s['valid_pct']}%", delta_color="off")
                k[2].metric("Needs review", f"{s['needs_review']:,}")
                k[3].metric("Rejected", f"{s['rejected']:,}")
                st.dataframe(res["rules"], width="stretch", hide_index=True)
                out = res["validated"][CV.OUTPUT_COLS + ["issue_list", "record_status", "dq_score"]]
                st.download_button("⬇️ Download validated file", out.to_csv(index=False),
                                   "validated_survey.csv", "text/csv")
        except Exception as e:  # show a friendly message instead of a stack trace
            st.error(f"Could not process this file: {e}")
    else:
        st.info("Tip: download the sample raw file below, edit a few values, and upload it to see the checks work.")
        st.download_button("⬇️ Sample raw file", raw.head(300).to_csv(index=False), "sample_raw_survey.csv",
                           "text/csv")
