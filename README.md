# 🛡️ SurveyGuard – Survey Data Quality & Field Research Monitoring System

**Python · Pandas · NumPy · SQL (PostgreSQL / SQLite) · React · Recharts · Streamlit · Plotly · Power BI**

Market research companies run thousands of face-to-face interviews a day across hundreds of districts.
If the field data contains duplicates, impossible values, rushed or fabricated interviews, or responses
without consent, the final survey result is wrong, and so is every business decision built on it.

**SurveyGuard checks every survey record against 16 data-quality rules, scores each record and interviewer,
tracks fieldwork progress against targets and sample quotas, and shows managers what needs action in a dashboard.**

> Dataset: synthetic *Household Consumer Sentiment Survey* (Nov 2026): 5 states, 20 districts,
> 40 interviewers, ~5,900 interviews, with realistic field-data problems injected on purpose.

---

## What it found (demo run)

| Metric | Result |
|---|---|
| Records received | 5,937 |
| Valid / analysis-ready | 4,599 (77.5%) |
| Sent for back-check | 798 |
| Rejected | 540 |
| High-risk interviewers caught | 2 (INT07 – rushed + straight-lined + 43 interviews in one day; INT18 – interviews logged ~470 km away, odd hours) |
| Districts critically behind target | Thane (only 29% *valid* despite 115% *submitted*), Darjeeling, Murshidabad, Gaya |
| Bias removed | Raw data overstated Maharashtra's satisfaction (3.61 → 3.44 on a 5-point scale) |
| Sample bias spotted | 60+ age group at only ~42% of quota |

## Architecture

```
Field app / CSV export
        │
        ▼
[1] generate_data.py   – synthetic survey + reference data (interviewers, district targets)
        │
        ▼
[2] clean_validate.py  – profile → standardise → 16 rules → status + DQ score
        │                → interviewer scorecard, district coverage, quota tracking, impact
        ▼
[3] load_db.py + sql/  – SQLite (or PostgreSQL) + 12 business SQL queries
        │
        ▼
[4] Streamlit dashboard (app/dashboard.py)   and   Power BI report (powerbi/)
        │
        ▼
[5] reports/data_quality_report.md – findings & recommended actions for managers
```

## Validation rules (data-quality dimensions)

| Rule | Dimension | Severity | Check |
|---|---|---|---|
| R01 | Completeness | Critical | District / overall rating missing |
| R02 | Completeness | Warning | Age / gender / education missing |
| R03 | Validity | Critical | Rating outside 1–5 |
| R04 | Validity | Critical | Age outside 18–99 |
| R05 | Validity | Warning | Invalid Indian mobile (must be 10 digits starting 6–9) |
| R06 | Uniqueness | Critical | Exact duplicate upload |
| R07 | Uniqueness | Critical | Response ID reused with different answers |
| R08 | Consistency | Critical | No consent → never used |
| R09 | Consistency | Warning | Unknown district after standardisation |
| R10 | Timeliness | Critical | Date outside survey period / future |
| R11 | Integrity | Warning | Interview < 5 min (rushed) |
| R12 | Integrity | Warning | Interview > 60 min |
| R13 | Integrity | Warning | Straight-lining (same answer to all ratings) |
| R14 | Integrity | Warning | GPS > 30 km from assigned district |
| R15 | Integrity | Warning | Interview before 8 am / after 9 pm |
| R16 | Integrity | Warning | Interviewer did > 20 interviews in one day |

**Critical** → *Rejected* (excluded). **Warning** → *Needs Review* (back-check call). None → *Valid*.
Each record gets a **data-quality score** (100 − 40 per critical − 15 per warning).
Each interviewer gets a **risk score** (weighted short-interview, straight-lining, GPS, odd-hour and rejection rates) → Low / Medium / High + a recommended action.

**Standardisation:** `pune / PUNE / " Pune " / Poona` → `Pune`, `Calcutta` → `Kolkata`, `M / male / MALE` → `Male`, `Y / yes / 1` → `Yes`, `+91 98… / 098…` → 10-digit number.
**Privacy:** phone numbers are masked (`XXXXXX1234`) in every output.

## How to run

```powershell
pip install -r requirements.txt
python run_all.py                 # generate → clean & validate → load DB → run SQL
streamlit run app/dashboard.py    # open http://localhost:8501
```

React dashboard (web/): a newspaper-style field report with live filters, built with Vite + React + Recharts:
```powershell
cd web
npm install
npm run dev                       # open http://localhost:5173
npm run build                     # static site in web/dist (host on Netlify / Vercel / GitHub Pages)
```

PostgreSQL (optional, same queries):
```powershell
createdb -U postgres surveyguard
psql -U postgres -d surveyguard -f sql/01_schema_postgres.sql
psql -U postgres -d surveyguard -f sql/02_load_postgres.sql
psql -U postgres -d surveyguard -f sql/03_analysis_queries.sql
```

Power BI: follow [`powerbi/POWERBI_GUIDE.md`](powerbi/POWERBI_GUIDE.md) (data model, 25 DAX measures, 4 pages).

## Dashboard pages
1. **Overview**: KPIs, daily status trend, progress to target, data-quality dimensions
2. **Field Progress**: district coverage vs target, map, quota heat-map (gender × age × urban/rural)
3. **Interviewer Monitoring**: risk ranking, rushed-vs-straight-lining scatter, scorecard, drill-down
4. **Data Quality**: rule hits, district × rule hotspots, record explorer + back-check list download
5. **Impact & Insights**: raw vs cleaned results, key findings for the field manager
6. **Validate a New File**: upload any day's CSV and run the same 16 rules instantly

## Project structure
```
SurveyGuard/
├── app/dashboard.py            Streamlit dashboard
├── web/                        React dashboard (Vite + Recharts), reads web/public/survey.json
├── src/export_web.py           exports data for the React dashboard
├── src/config.py               districts, thresholds, mappings
├── src/generate_data.py        synthetic data generator
├── src/clean_validate.py       cleaning + validation pipeline
├── src/load_db.py              SQLite loader + SQL runner
├── sql/                        PostgreSQL schema, loader, 12 analysis queries
├── powerbi/                    Power BI guide (DAX) + theme
├── data/raw | reference | processed
├── reports/                    data_quality_report.md, sql_results.md
└── run_all.py
```
