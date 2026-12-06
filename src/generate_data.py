"""
Generate a realistic SYNTHETIC field-survey dataset for SurveyGuard.

Scenario: a Household Consumer Sentiment Survey run face-to-face across
20 districts in 5 states (Nov 2026) by 40 field interviewers.

Real field data problems are injected on purpose so the pipeline has
something to catch: missing values, duplicates, out-of-range values,
inconsistent spellings, rushed interviews, straight-lining, GPS mismatch,
odd-hour interviews, missing consent, invalid phone numbers, and a few
interviewers whose work looks fabricated.
"""
import numpy as np
import pandas as pd

from config import DISTRICTS, RAW, REF, RAW_FILE, RATING_COLS

SEED = 42
rng = np.random.default_rng(SEED)

# Some districts lag behind target (low coverage) - realistic for hilly / remote areas
COVERAGE_FACTOR = {"Darjeeling": 0.45, "Murshidabad": 0.55, "Gaya": 0.62, "Jodhpur": 0.72,
                   "Bhagalpur": 0.85}
# Interviewers whose work shows problem patterns
FABRICATOR = "INT07"      # rushed, straight-lined, unrealistically high volume
GPS_ISSUE = "INT18"       # interviews logged far from assigned district, odd hours
SLOPPY = "INT29"          # duplicates, missing fields, bad phone numbers
MILD = "INT33"            # some short interviews

STATE_SENTIMENT = {"Maharashtra": 3.4, "Uttar Pradesh": 3.1, "Bihar": 2.8,
                   "Rajasthan": 3.2, "West Bengal": 3.0}
STATE_CODE = {"Maharashtra": "MH", "Uttar Pradesh": "UP", "Bihar": "BR",
              "Rajasthan": "RJ", "West Bengal": "WB"}

EDU = ["No formal schooling", "Primary", "Secondary", "Higher Secondary", "Graduate", "Post Graduate"]
EDU_P = [0.10, 0.18, 0.24, 0.20, 0.21, 0.07]
OCC = ["Farmer", "Daily wage labour", "Salaried", "Self-employed / Business", "Homemaker",
       "Student", "Retired", "Unemployed"]
OCC_P = [0.15, 0.14, 0.20, 0.16, 0.17, 0.08, 0.05, 0.05]
INCOME = ["< 10k", "10k-25k", "25k-50k", "50k-1L", "> 1L"]
INCOME_P = [0.28, 0.34, 0.22, 0.11, 0.05]


def build_interviewers() -> pd.DataFrame:
    rows = []
    first = ["Amit", "Sneha", "Rahul", "Pooja", "Vikas", "Neha", "Arjun", "Kavita", "Ravi", "Anjali",
             "Suresh", "Priya", "Manoj", "Divya", "Sanjay", "Ritu", "Deepak", "Meena", "Ajay", "Sunita",
             "Rohit", "Nisha", "Karan", "Swati", "Imran", "Farah", "Gopal", "Lata", "Vivek", "Rekha",
             "Tarun", "Komal", "Harsh", "Jyoti", "Nitin", "Asha", "Sumit", "Payal", "Anil", "Shalini"]
    last = ["Sharma", "Patil", "Yadav", "Das", "Singh", "Verma", "Kumar", "Ghosh", "Mishra", "Joshi"]
    for i, d in enumerate(DISTRICTS):
        for k in range(2):
            n = 2 * i + k + 1
            rows.append({
                "interviewer_id": f"INT{n:02d}",
                "interviewer_name": f"{first[n-1]} {last[(n * 7) % len(last)]}",
                "assigned_district": d,
                "state": DISTRICTS[d][0],
                "experience_months": int(rng.integers(2, 48)),
                "supervisor_id": f"SUP{i // 4 + 1:02d}",
            })
    return pd.DataFrame(rows)


def make_record(district, interviewer, day, seq):
    state, lat, lon, urban_share, lang, _ = DISTRICTS[district]
    area = "Urban" if rng.random() < urban_share else "Rural"
    age = int(np.clip(rng.gamma(2.0, 10.0) + 18, 18, 85))
    gender = rng.choice(["Male", "Female", "Other"], p=[0.505, 0.49, 0.005])
    duration = float(np.clip(rng.lognormal(np.log(14), 0.35), 6, 50))
    hour = int(rng.integers(9, 19))
    start = pd.Timestamp(day) + pd.to_timedelta(hour * 60 + int(rng.integers(0, 60)), unit="m")
    g_lat = lat + rng.normal(0, 0.07)
    g_lon = lon + rng.normal(0, 0.07)

    base = STATE_SENTIMENT[state] + (0.15 if area == "Urban" else -0.1)
    person = rng.normal(0, 0.6)
    ratings = [int(np.clip(round(base + person + rng.normal(0, 0.8)), 1, 5)) for _ in RATING_COLS]
    nps = int(np.clip(round((np.mean(ratings) - 1) * 2.5 + rng.normal(0, 1.5)), 0, 10))
    phone = f"{rng.choice([6, 7, 8, 9])}{rng.integers(0, 10**9):09d}"

    rec = {
        "response_id": f"SG-{STATE_CODE[state]}-{seq:05d}",
        "interviewer_id": interviewer,
        "state": state,
        "district": district,
        "area_type": area,
        "interview_start": start,
        "duration_min": round(duration, 1),
        "gps_lat": round(g_lat, 5),
        "gps_lon": round(g_lon, 5),
        "respondent_age": age,
        "gender": gender,
        "education": rng.choice(EDU, p=EDU_P),
        "occupation": rng.choice(OCC, p=OCC_P),
        "monthly_income_band": rng.choice(INCOME, p=INCOME_P),
        "interview_language": lang if rng.random() < 0.85 else "Hindi" if lang != "Hindi" else "English",
        "respondent_phone": phone,
        "consent": "Yes",
        "nps_recommend_0_10": nps,
    }
    rec.update(dict(zip(RATING_COLS, ratings)))

    # ---- interviewer-specific problem patterns ----
    if interviewer == FABRICATOR:
        if rng.random() < 0.6:
            rec["duration_min"] = round(float(rng.uniform(1.5, 4.8)), 1)
        if rng.random() < 0.65:
            v = int(rng.choice([4, 5], p=[0.25, 0.75]))
            rec.update({c: v for c in RATING_COLS})
            rec["nps_recommend_0_10"] = 9 if v == 4 else 10
    elif interviewer == GPS_ISSUE:
        if rng.random() < 0.35:   # logged from home town, far from assigned district
            rec["gps_lat"], rec["gps_lon"] = round(22.57 + rng.normal(0, 0.03), 5), round(88.36 + rng.normal(0, 0.03), 5)
        if rng.random() < 0.3:
            odd = int(rng.choice([5, 6, 22, 23]))
            rec["interview_start"] = pd.Timestamp(day) + pd.to_timedelta(odd * 60 + int(rng.integers(0, 60)), unit="m")
    elif interviewer == MILD and rng.random() < 0.18:
        rec["duration_min"] = round(float(rng.uniform(3, 4.9)), 1)
    return rec


def inject_noise(df: pd.DataFrame) -> pd.DataFrame:
    n = len(df)
    sloppy = df["interviewer_id"].eq(SLOPPY).to_numpy()

    def pick(p, boost=None):
        prob = np.full(n, p)
        if boost is not None:
            prob = np.where(boost, p * 5, p)
        return rng.random(n) < prob

    df = df.astype({"respondent_age": "object", "q5_overall_satisfaction": "object",
                    "district": "object", "gender": "object", "consent": "object",
                    "area_type": "object", "respondent_phone": "object"})
    for c in RATING_COLS:
        df[c] = df[c].astype("object")

    # Missing values
    df.loc[pick(0.02, sloppy), "respondent_age"] = np.nan
    df.loc[pick(0.01, sloppy), "gender"] = np.nan
    df.loc[pick(0.006, sloppy), "district"] = np.nan
    df.loc[pick(0.01, sloppy), "q5_overall_satisfaction"] = np.nan
    df.loc[pick(0.008), "education"] = np.nan

    # Out of range values (typing errors on 1-5 scale / age)
    for c in RATING_COLS:
        m = pick(0.0035)
        df.loc[m, c] = rng.choice([0, 6, 7, 8, 9, 10], size=m.sum())
    m = pick(0.008)
    df.loc[m, "respondent_age"] = rng.choice([4, 12, 15, 150, 999, 0], size=m.sum())

    # Inconsistent text formats
    m = pick(0.25)
    styles = [str.lower, str.upper, lambda s: f"  {s} ", lambda s: s]
    df.loc[m, "district"] = [styles[rng.integers(0, 4)](d) if isinstance(d, str) else d for d in df.loc[m, "district"]]
    legacy = {"Pune": "Poona", "Nashik": "Nasik", "Varanasi": "Benaras", "Kolkata": "Calcutta",
              "Kanpur Nagar": "Kanpur", "Bardhaman": "Burdwan", "Thane": "Thana", "Jaipur": "Jaipur City"}
    m = pick(0.04) & df["district"].isin(list(legacy)).to_numpy()
    df.loc[m, "district"] = df.loc[m, "district"].map(legacy)
    m = pick(0.3)
    gmap = {"Male": ["M", "male", "MALE", "m"], "Female": ["F", "female", "FEMALE", "f"], "Other": ["other", "O"]}
    df.loc[m, "gender"] = [rng.choice(gmap[g]) if isinstance(g, str) else g for g in df.loc[m, "gender"]]
    m = pick(0.2)
    df.loc[m, "consent"] = rng.choice(["Y", "yes", "YES", "1"], size=m.sum())
    m = pick(0.15)
    df.loc[m, "area_type"] = [a.lower() if rng.random() < 0.5 else a[0] for a in df.loc[m, "area_type"]]

    # Unknown / junk district names and abandoned-timer durations
    m = pick(0.002)
    df.loc[m, "district"] = rng.choice(["Test", "XYZ", "Mumbai Suburban", "NA"], size=m.sum())
    m = pick(0.004)
    df.loc[m, "duration_min"] = rng.uniform(65, 180, size=m.sum()).round(1)

    # Consent refused but interview still uploaded
    m = pick(0.025)
    df.loc[m, "consent"] = rng.choice(["No", "N", "no"], size=m.sum())

    # Phone numbers: formatting variants + invalid numbers
    m = pick(0.3)
    df.loc[m, "respondent_phone"] = ["+91 " + p if rng.random() < 0.5 else "0" + p for p in df.loc[m, "respondent_phone"]]
    m = pick(0.02, sloppy)
    df.loc[m, "respondent_phone"] = rng.choice(["12345", "0000000000", "9999999999", "55512345678", "abc"], size=m.sum())

    # Future dated records (device clock error)
    m = pick(0.003)
    df.loc[m, "interview_start"] = pd.Timestamp("2026-12-20 11:00")

    # Duplicates: exact re-uploads (sync errors) + reused IDs with different content
    dup_exact = df.sample(frac=0.015, random_state=SEED)
    sloppy_rows = df[df["interviewer_id"] == SLOPPY].sample(frac=0.12, random_state=SEED)
    reused = df.sample(frac=0.005, random_state=SEED + 1).copy()
    reused["respondent_age"] = rng.integers(18, 80, size=len(reused))
    reused["q5_overall_satisfaction"] = rng.integers(1, 6, size=len(reused))
    df = pd.concat([df, dup_exact, sloppy_rows, reused], ignore_index=True)
    return df


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    REF.mkdir(parents=True, exist_ok=True)

    interviewers = build_interviewers()
    days = pd.date_range("2026-11-02", "2026-11-28", freq="D")
    records, seq = [], 1
    for district, (state, *_rest, target) in DISTRICTS.items():
        n = int(target * COVERAGE_FACTOR.get(district, rng.uniform(0.95, 1.18)))
        ids = interviewers.loc[interviewers.assigned_district == district, "interviewer_id"].tolist()
        weights = np.array([2.4 if i == FABRICATOR else 1.0 for i in ids])
        weights = weights / weights.sum()
        for _ in range(n):
            interviewer = rng.choice(ids, p=weights)
            if interviewer == FABRICATOR:      # crams interviews into a few days
                day = days[int(rng.choice([3, 4, 10, 11, 17, 18, 24]))]
            else:
                day = days[int(rng.integers(0, len(days)))]
            records.append(make_record(district, interviewer, day, seq))
            seq += 1

    df = pd.DataFrame(records)
    df = inject_noise(df)
    df = df.sort_values("interview_start", kind="stable").reset_index(drop=True)
    df["interview_start"] = pd.to_datetime(df["interview_start"]).dt.strftime("%Y-%m-%d %H:%M")

    df.to_csv(RAW_FILE, index=False)
    interviewers.to_csv(REF / "interviewers.csv", index=False)
    targets = pd.DataFrame([{"district": d, "state": v[0], "latitude": v[1], "longitude": v[2],
                             "urban_share_target": v[3], "completes_target": v[5]}
                            for d, v in DISTRICTS.items()])
    targets.to_csv(REF / "district_targets.csv", index=False)
    print(f"Raw survey file: {len(df):,} rows -> {RAW_FILE}")


if __name__ == "__main__":
    main()
