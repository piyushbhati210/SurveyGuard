# SurveyGuard - Data Quality Report

_Household Consumer Sentiment Survey, Nov 2026 (synthetic demo data)_

## Headline numbers
- Records received: **5,937**
- Valid (analysis-ready): **4,599 (77.5%)**
- Needs manual review / back-check: **798**
- Rejected: **540**
- Average data quality score: **93.1 / 100**

## Data quality by dimension (% of records passing)
- Completeness: 93.65%
- Consistency: 97.0%
- Integrity: 91.39%
- Timeliness: 99.73%
- Uniqueness: 97.78%
- Validity: 95.69%

## Key findings
1. **2 interviewer(s) are high risk**: INT07 (Thane, risk 33.7), INT18 (Patna, risk 12.9). Their interviews show rushed durations, straight-lining, GPS mismatch or duplicates.
2. **11 district(s) are behind target**: Thane (28.7%), Darjeeling (39.0%), Murshidabad (47.0%), Gaya (52.0%), Jodhpur (62.7%), Patna (72.0%).
3. **Bad data changes the answer**: average overall satisfaction is 3.167 in raw data vs 3.103 after cleaning (difference +0.06 on a 5-point scale).

## Recommended actions
- Pause and audit high-risk interviewers; re-interview a sample of their respondents.
- Re-allocate field staff to low-coverage districts before the survey closes.
- Call back respondents in the review queue (rushed / straight-lined / GPS issues).
- Add form-level validation (1-5 scale lock, age range, mandatory consent) to prevent errors at source.

## Rule summary
| Rule | Dimension | Severity | Records | Description |
|---|---|---|---|---|
| R01 | Completeness | Critical | 115 | Mandatory field missing (district or overall satisfaction) |
| R02 | Completeness | Warning | 270 | Demographic field missing (age / gender / education) |
| R03 | Validity | Critical | 101 | Rating outside the 1-5 scale |
| R04 | Validity | Critical | 37 | Age outside 18-99 |
| R05 | Validity | Warning | 120 | Invalid Indian mobile number |
| R06 | Uniqueness | Critical | 103 | Exact duplicate submission (re-upload) |
| R07 | Uniqueness | Critical | 29 | Same response ID reused with different answers |
| R08 | Consistency | Critical | 162 | Consent not given - cannot be used |
| R09 | Consistency | Warning | 16 | District not recognised after standardisation |
| R10 | Timeliness | Critical | 16 | Interview date outside survey period / in future |
| R11 | Integrity | Warning | 168 | Interview shorter than 5 min (rushed) |
| R12 | Integrity | Warning | 23 | Interview longer than 60 min |
| R13 | Integrity | Warning | 270 | Straight-lining: same answer for every rating question |
| R14 | Integrity | Warning | 68 | GPS more than 30 km from assigned district |
| R15 | Integrity | Warning | 53 | Interview outside 8:00-21:00 |
| R16 | Integrity | Warning | 242 | Interviewer did > 20 interviews that day |