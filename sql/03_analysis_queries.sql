-- SurveyGuard - business analysis queries
-- Written in standard SQL: runs on PostgreSQL and on SQLite (used by src/load_db.py).
-- Each query starts with a "-- name:" line so the Python runner can label results.

-- name: Q1 Overall survey KPIs
SELECT
    COUNT(*)                                                         AS total_submitted,
    SUM(CASE WHEN record_status = 'Valid'        THEN 1 ELSE 0 END)  AS valid,
    SUM(CASE WHEN record_status = 'Needs Review' THEN 1 ELSE 0 END)  AS needs_review,
    SUM(CASE WHEN record_status = 'Rejected'     THEN 1 ELSE 0 END)  AS rejected,
    ROUND(100.0 * SUM(CASE WHEN record_status = 'Valid' THEN 1 ELSE 0 END) / COUNT(*), 1) AS valid_pct,
    ROUND(AVG(dq_score), 1)                                          AS avg_dq_score
FROM survey_validated;

-- name: Q2 District coverage vs target (valid completes)
SELECT
    t.state,
    t.district,
    t.completes_target,
    COUNT(s.row_no)                                                  AS submitted,
    SUM(CASE WHEN s.record_status = 'Valid' THEN 1 ELSE 0 END)       AS valid,
    ROUND(100.0 * SUM(CASE WHEN s.record_status = 'Valid' THEN 1 ELSE 0 END) / t.completes_target, 1) AS coverage_pct
FROM district_targets t
LEFT JOIN survey_validated s ON s.district = t.district
GROUP BY t.state, t.district, t.completes_target
ORDER BY coverage_pct;

-- name: Q3 Districts needing extra field staff (coverage below 85%)
SELECT district, state, completes_target, valid, completes_target - valid AS remaining
FROM (
    SELECT t.district, t.state, t.completes_target,
           SUM(CASE WHEN s.record_status = 'Valid' THEN 1 ELSE 0 END) AS valid
    FROM district_targets t
    LEFT JOIN survey_validated s ON s.district = t.district
    GROUP BY t.district, t.state, t.completes_target
) d
WHERE 100.0 * valid / completes_target < 85
ORDER BY remaining DESC;

-- name: Q4 Interviewer productivity and quality ranking
SELECT
    i.interviewer_id,
    i.interviewer_name,
    i.assigned_district,
    COUNT(*)                                                          AS submitted,
    SUM(CASE WHEN s.record_status = 'Valid' THEN 1 ELSE 0 END)        AS valid,
    ROUND(100.0 * SUM(CASE WHEN s.record_status = 'Valid' THEN 1 ELSE 0 END) / COUNT(*), 1) AS valid_pct,
    ROUND(AVG(s.dq_score), 1)                                         AS avg_dq_score,
    RANK() OVER (ORDER BY AVG(s.dq_score) DESC)                       AS quality_rank
FROM survey_validated s
JOIN interviewers i ON i.interviewer_id = s.interviewer_id
GROUP BY i.interviewer_id, i.interviewer_name, i.assigned_district
ORDER BY quality_rank;

-- name: Q5 Interviewers with suspicious patterns (possible fabrication)
SELECT
    interviewer_id,
    COUNT(*)                                       AS submitted,
    ROUND(AVG(duration_min), 1)                    AS avg_duration_min,
    ROUND(100.0 * SUM(flag_R11) / COUNT(*), 1)     AS short_interview_pct,
    ROUND(100.0 * SUM(flag_R13) / COUNT(*), 1)     AS straightlining_pct,
    ROUND(100.0 * SUM(flag_R14) / COUNT(*), 1)     AS gps_mismatch_pct,
    ROUND(100.0 * SUM(flag_R15) / COUNT(*), 1)     AS odd_hour_pct
FROM survey_validated
GROUP BY interviewer_id
HAVING 100.0 * SUM(flag_R11) / COUNT(*) > 10
    OR 100.0 * SUM(flag_R13) / COUNT(*) > 15
    OR 100.0 * SUM(flag_R14) / COUNT(*) > 10
ORDER BY short_interview_pct DESC;

-- name: Q6 Issues by data-quality dimension and severity
SELECT dimension, severity, COUNT(*) AS issues, COUNT(DISTINCT row_no) AS records_affected
FROM issue_log
GROUP BY dimension, severity
ORDER BY issues DESC;

-- name: Q7 Most common issue in each district
SELECT district, rule_id, rule_description, issues
FROM (
    SELECT district, rule_id, rule_description, COUNT(*) AS issues,
           ROW_NUMBER() OVER (PARTITION BY district ORDER BY COUNT(*) DESC) AS rn
    FROM issue_log
    WHERE district IS NOT NULL
    GROUP BY district, rule_id, rule_description
) x
WHERE rn = 1
ORDER BY issues DESC;

-- name: Q8 Daily field progress with running total of valid interviews
SELECT
    interview_date,
    COUNT(*)                                                         AS submitted,
    SUM(CASE WHEN record_status = 'Valid' THEN 1 ELSE 0 END)         AS valid,
    SUM(SUM(CASE WHEN record_status = 'Valid' THEN 1 ELSE 0 END)) OVER (ORDER BY interview_date) AS cumulative_valid
FROM survey_validated
WHERE interview_date IS NOT NULL
GROUP BY interview_date
ORDER BY interview_date;

-- name: Q9 Gender and age sample mix of valid interviews (quota check)
SELECT
    age_group,
    SUM(CASE WHEN gender = 'Male'   THEN 1 ELSE 0 END) AS male,
    SUM(CASE WHEN gender = 'Female' THEN 1 ELSE 0 END) AS female,
    COUNT(*)                                           AS total,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM survey_validated WHERE record_status = 'Valid'), 1) AS pct_of_sample
FROM survey_validated
WHERE record_status = 'Valid'
GROUP BY age_group
ORDER BY age_group;

-- name: Q10 Supervisor team summary
SELECT
    i.supervisor_id,
    COUNT(DISTINCT i.interviewer_id)                                  AS interviewers,
    COUNT(*)                                                          AS submitted,
    ROUND(100.0 * SUM(CASE WHEN s.record_status = 'Rejected' THEN 1 ELSE 0 END) / COUNT(*), 1) AS rejected_pct,
    ROUND(AVG(s.dq_score), 1)                                         AS avg_dq_score
FROM survey_validated s
JOIN interviewers i ON i.interviewer_id = s.interviewer_id
GROUP BY i.supervisor_id
ORDER BY avg_dq_score;

-- name: Q11 Does bad data change the result? Satisfaction by state, all vs valid
SELECT
    state,
    ROUND(AVG(CASE WHEN q5_overall_satisfaction BETWEEN 1 AND 5 THEN q5_overall_satisfaction END), 2) AS avg_all_records,
    ROUND(AVG(CASE WHEN record_status = 'Valid' THEN q5_overall_satisfaction END), 2)                 AS avg_valid_only
FROM survey_validated
WHERE state IS NOT NULL
GROUP BY state
ORDER BY state;

-- name: Q12 Interviewer-days with unrealistic volume (> 20 interviews)
SELECT interviewer_id, interview_date, COUNT(*) AS interviews, ROUND(AVG(duration_min), 1) AS avg_duration_min
FROM survey_validated
WHERE flag_R06 = 0
GROUP BY interviewer_id, interview_date
HAVING COUNT(*) > 20
ORDER BY interviews DESC;
