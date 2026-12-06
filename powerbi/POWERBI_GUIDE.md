# Build the SurveyGuard Power BI dashboard (≈ 1.5–2 hours)

Everything is already cleaned and modelled by Python. In Power BI you only **import, relate, add measures and drag visuals**.

---

## Step 1 – Import data (Home → Get data → Text/CSV)

Import these files from `SurveyGuard/data/`:

| File | Table name in Power BI | Role |
|---|---|---|
| `processed/survey_validated.csv` | **Survey** | Fact table – 1 row per interview, with flags & status |
| `processed/issue_log.csv` | **Issues** | Fact table – 1 row per rule broken |
| `reference/interviewers.csv` | **Interviewers** | Dimension |
| `reference/district_targets.csv` | **Districts** | Dimension |
| `processed/validation_rules.csv` | **Rules** | Dimension |
| `processed/interviewer_scorecard.csv` | **Scorecard** | Ready-made risk scores |
| `processed/quota_tracking.csv` | **Quota** | Ready-made quota achievement |

In Power Query, check types: `interview_start` = Date/Time, `interview_date` = Date, ratings/age/duration = Decimal, flags = Whole number. Click **Close & Apply**.

> Option: instead of CSVs use **Get data → PostgreSQL** (server `localhost`, database `surveyguard`) after running the SQL scripts. Same tables.

## Step 2 – Create a Date table (Modeling → New table)

```DAX
Calendar = CALENDAR ( DATE(2026,11,1), DATE(2026,11,30) )
```
Add columns: `Day = FORMAT('Calendar'[Date], "dd-MMM")`, `Weekday = FORMAT('Calendar'[Date], "ddd")`.

## Step 3 – Relationships (Model view, all single direction, many-to-one)

| From (many) | To (one) |
|---|---|
| Survey[interviewer_id] | Interviewers[interviewer_id] |
| Survey[district] | Districts[district] |
| Survey[interview_date] | Calendar[Date] |
| Issues[rule_id] | Rules[rule_id] |
| Issues[row_no] | Survey[row_no] |
| Scorecard[interviewer_id] | Interviewers[interviewer_id] |
| Quota[district] | Districts[district] |

## Step 4 – DAX measures (create a blank table called `_Measures` and add these)

```DAX
Total Interviews = COUNTROWS ( Survey )

Valid Interviews = CALCULATE ( [Total Interviews], Survey[record_status] = "Valid" )
Needs Review     = CALCULATE ( [Total Interviews], Survey[record_status] = "Needs Review" )
Rejected         = CALCULATE ( [Total Interviews], Survey[record_status] = "Rejected" )

Valid % = DIVIDE ( [Valid Interviews], [Total Interviews] )
Rejection % = DIVIDE ( [Rejected], [Total Interviews] )

Target = SUM ( Districts[completes_target] )
Target Achieved % = DIVIDE ( [Valid Interviews], [Target] )
Remaining to Target = MAX ( 0, [Target] - [Valid Interviews] )

Avg DQ Score = AVERAGE ( Survey[dq_score] )
Avg Duration (min) = AVERAGE ( Survey[duration_min] )

Short Interview % = DIVIDE ( SUM ( Survey[flag_R11] ), [Total Interviews] )
Straight-lining % = DIVIDE ( SUM ( Survey[flag_R13] ), [Total Interviews] )
GPS Mismatch %    = DIVIDE ( SUM ( Survey[flag_R14] ), [Total Interviews] )
Duplicates        = SUM ( Survey[flag_R06] ) + SUM ( Survey[flag_R07] )
No Consent        = SUM ( Survey[flag_R08] )

Records with Issues = DISTINCTCOUNT ( Issues[row_no] )
Issue Count = COUNTROWS ( Issues )

Cumulative Valid =
CALCULATE ( [Valid Interviews],
    FILTER ( ALL ( 'Calendar'[Date] ), 'Calendar'[Date] <= MAX ( 'Calendar'[Date] ) ) )

Avg Satisfaction (All) =
AVERAGEX ( FILTER ( Survey, Survey[q5_overall_satisfaction] >= 1 && Survey[q5_overall_satisfaction] <= 5 ),
           Survey[q5_overall_satisfaction] )
Avg Satisfaction (Valid) =
CALCULATE ( AVERAGE ( Survey[q5_overall_satisfaction] ), Survey[record_status] = "Valid" )
Satisfaction Bias = [Avg Satisfaction (All)] - [Avg Satisfaction (Valid)]

Coverage Status =
VAR c = [Target Achieved %]
RETURN SWITCH ( TRUE (), c >= 0.85, "On track", c >= 0.60, "Behind target", "Critical" )
```
Format `%` measures as Percentage with 1 decimal.

## Step 5 – Build 4 pages

**Theme:** View → Themes → Browse → `powerbi/surveyguard_theme.json`.
**Status colours (use everywhere):** Valid `#0AAC23` · Needs Review `#FBB315` · Rejected `#DC3C3D`.
**Slicers on every page (top row):** State, District, Date range, Area type. Use *View → Sync slicers*.

### Page 1 – Survey Overview
- 6 **Cards**: Total Interviews, Valid Interviews, Needs Review, Rejected, Target Achieved %, Avg DQ Score
- **Stacked column**: X = Calendar[Date], Y = Total Interviews, Legend = Survey[record_status]
- **Line chart**: X = Calendar[Date], Y = Cumulative Valid, plus a constant line = 6000 (Analytics pane)
- **Bar chart**: Rules[dimension] vs Issue Count

### Page 2 – Field Progress
- **Bar chart**: Districts[district] vs Target Achieved % (sort ascending), conditional colour by value (red < 60%, amber < 85%, green)
- **Map** (or Azure map): Latitude/Longitude = Districts[latitude]/[longitude], bubble size = Total Interviews, colour = Target Achieved %
- **Matrix**: Rows = Quota[district], Columns = Quota[quota_group], Values = SUM(Quota[achievement_pct]) with background-colour conditional formatting
- **Table**: district, Target, Valid Interviews, Remaining to Target, Coverage Status

### Page 3 – Interviewer Monitoring
- 3 **Cards**: count of Scorecard rows where risk_level = "High" / "Medium", Avg Duration (min)
- **Bar chart**: Scorecard[interviewer_id] vs Scorecard[risk_score] (top N = 15), colour by risk_level
- **Scatter**: X = Short Interview %, Y = Straight-lining %, Size = Total Interviews, Details = interviewer_id
- **Table**: Scorecard columns + `recommended_action`, with data bars on risk_score
- Add a **drill-through page** on interviewer_id showing daily volume + duration histogram

### Page 4 – Data Quality
- **Bar chart**: Rules[description] vs Issue Count, legend = Rules[severity]
- **Matrix heatmap**: Rows = Issues[district], Columns = Issues[rule_id], Values = Issue Count, colour scale
- **Clustered column**: Survey[state] vs Avg Satisfaction (All) and Avg Satisfaction (Valid) → shows how bad data biases the result
- **Table** (review queue): filter record_status = "Needs Review": response_id, interviewer_id, district, issue_list, dq_score

## Step 6 – Finish
- Add a text box on page 1: *"Synthetic demo data – Household Consumer Sentiment Survey, Nov 2026"*
- Add **bookmarks/buttons** for page navigation
- File → Export → PDF, and take screenshots for your resume / LinkedIn / GitHub README (`screenshots/` folder)
