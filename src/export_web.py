"""Export processed survey data to a compact JSON file for the React dashboard (web/)."""
import json

import pandas as pd

import config as C
from clean_validate import RULES

OUT = C.ROOT / "web" / "public" / "survey.json"


def main():
    v = pd.read_csv(C.PROCESSED / "survey_validated.csv")
    iv = pd.read_csv(C.REF / "interviewers.csv")
    rule_ids = list(RULES)
    flags = sum(v[f"flag_{r}"].astype(int) * (2 ** i) for i, r in enumerate(rule_ids))
    district = v["district"].where(v["district"].isin(list(C.DISTRICTS)), "Unknown")
    q5 = pd.to_numeric(v["q5_overall_satisfaction"], errors="coerce")
    rows = pd.DataFrame({
        "r": v["response_id"], "i": v["interviewer_id"], "s": v["state"].fillna(""), "d": district,
        "a": v["area_type"].fillna(""), "t": v["interview_date"].fillna(""),
        "m": v["duration_min"].round(1), "g": v["gender"].fillna(""), "ag": v["age_group"],
        "q": q5.where(q5.notna(), None), "st": v["record_status"].map({"Valid": 0, "Needs Review": 1, "Rejected": 2}),
        "dq": v["dq_score"].astype(int), "f": flags,
    })
    rows["m"] = rows["m"].where(rows["m"].notna(), None)
    payload = {
        "meta": {"survey": "Household Consumer Sentiment Survey", "period": [C.SURVEY_START, C.SURVEY_END],
                 "shortMin": C.SHORT_DURATION_MIN, "maxPerDay": C.MAX_INTERVIEWS_PER_DAY},
        "rules": [{"id": r, "dimension": d, "severity": s, "description": desc} for r, (d, s, desc) in RULES.items()],
        "districts": [{"name": d, "state": x[0], "lat": x[1], "lon": x[2], "urban": x[3], "target": x[5]}
                      for d, x in C.DISTRICTS.items()],
        "interviewers": iv[["interviewer_id", "interviewer_name", "assigned_district", "supervisor_id"]]
                        .rename(columns={"interviewer_id": "id", "interviewer_name": "name",
                                         "assigned_district": "district", "supervisor_id": "supervisor"})
                        .to_dict("records"),
        "ageQuotas": C.AGE_QUOTAS, "genderQuotas": C.GENDER_QUOTAS,
        "cols": list(rows.columns),
        "rows": rows.astype(object).where(rows.notna(), None).values.tolist(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"Web data: {len(rows):,} records -> {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
