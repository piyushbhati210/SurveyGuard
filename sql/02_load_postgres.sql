-- SurveyGuard - load processed CSVs into PostgreSQL
-- Run from the SurveyGuard folder (paths are relative to where psql is started):
--   psql -U postgres -d surveyguard -f sql/02_load_postgres.sql

\copy district_targets FROM 'data/reference/district_targets.csv' WITH (FORMAT csv, HEADER true)
\copy interviewers     FROM 'data/reference/interviewers.csv'     WITH (FORMAT csv, HEADER true)
\copy validation_rules FROM 'data/processed/validation_rules.csv' WITH (FORMAT csv, HEADER true)
\copy survey_validated FROM 'data/processed/survey_validated.csv' WITH (FORMAT csv, HEADER true)
\copy issue_log        FROM 'data/processed/issue_log.csv'        WITH (FORMAT csv, HEADER true)

SELECT 'survey_validated' AS table_name, COUNT(*) AS rows FROM survey_validated
UNION ALL SELECT 'issue_log', COUNT(*) FROM issue_log
UNION ALL SELECT 'interviewers', COUNT(*) FROM interviewers;
