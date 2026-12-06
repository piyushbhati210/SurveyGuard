-- SurveyGuard - PostgreSQL schema
-- Run:  psql -U postgres -d surveyguard -f sql/01_schema_postgres.sql

DROP TABLE IF EXISTS issue_log, survey_validated, validation_rules, interviewers, district_targets CASCADE;

CREATE TABLE district_targets (
    district            VARCHAR(40) PRIMARY KEY,
    state               VARCHAR(40) NOT NULL,
    latitude            NUMERIC(8,5),
    longitude           NUMERIC(8,5),
    urban_share_target  NUMERIC(4,2),
    completes_target    INTEGER NOT NULL
);

CREATE TABLE interviewers (
    interviewer_id      VARCHAR(10) PRIMARY KEY,
    interviewer_name    VARCHAR(60),
    assigned_district   VARCHAR(40) REFERENCES district_targets(district),
    state               VARCHAR(40),
    experience_months   INTEGER,
    supervisor_id       VARCHAR(10)
);

CREATE TABLE validation_rules (
    rule_id             VARCHAR(5) PRIMARY KEY,
    dimension           VARCHAR(20),
    severity            VARCHAR(10),
    description         TEXT,
    records_flagged     INTEGER,
    pct_of_records      NUMERIC(6,2)
);

-- One row per submitted interview (all records, incl. rejected), with rule flags
CREATE TABLE survey_validated (
    row_no                  INTEGER PRIMARY KEY,
    response_id             VARCHAR(20),
    interviewer_id          VARCHAR(10) REFERENCES interviewers(interviewer_id),
    state                   VARCHAR(40),
    district                VARCHAR(40),
    district_raw            VARCHAR(60),
    area_type               VARCHAR(10),
    interview_start         TIMESTAMP,
    interview_date          DATE,
    interview_hour          NUMERIC(4,1),
    duration_min            NUMERIC(6,1),
    gps_lat                 NUMERIC(8,5),
    gps_lon                 NUMERIC(8,5),
    gps_distance_km         NUMERIC(8,1),
    respondent_age          NUMERIC(5,1),
    age_group               VARCHAR(10),
    gender                  VARCHAR(10),
    education               VARCHAR(40),
    occupation              VARCHAR(40),
    monthly_income_band     VARCHAR(20),
    interview_language      VARCHAR(20),
    respondent_phone        VARCHAR(12),   -- masked, e.g. XXXXXX1234
    consent                 VARCHAR(5),
    q1_household_finances   NUMERIC(4,1),
    q2_essential_services   NUMERIC(4,1),
    q3_healthcare_access    NUMERIC(4,1),
    q4_employment_outlook   NUMERIC(4,1),
    q5_overall_satisfaction NUMERIC(4,1),
    nps_recommend_0_10      NUMERIC(4,1),
    flag_R01 SMALLINT, flag_R02 SMALLINT, flag_R03 SMALLINT, flag_R04 SMALLINT,
    flag_R05 SMALLINT, flag_R06 SMALLINT, flag_R07 SMALLINT, flag_R08 SMALLINT,
    flag_R09 SMALLINT, flag_R10 SMALLINT, flag_R11 SMALLINT, flag_R12 SMALLINT,
    flag_R13 SMALLINT, flag_R14 SMALLINT, flag_R15 SMALLINT, flag_R16 SMALLINT,
    critical_issues         SMALLINT,
    warning_issues          SMALLINT,
    issue_list              TEXT,
    record_status           VARCHAR(15),   -- Valid / Needs Review / Rejected
    dq_score                NUMERIC(5,1)
);

-- Long format: one row per (record, rule broken)
CREATE TABLE issue_log (
    row_no              INTEGER REFERENCES survey_validated(row_no),
    response_id         VARCHAR(20),
    interviewer_id      VARCHAR(10),
    district            VARCHAR(40),
    interview_date      DATE,
    rule_id             VARCHAR(5) REFERENCES validation_rules(rule_id),
    dimension           VARCHAR(20),
    severity            VARCHAR(10),
    rule_description    TEXT
);

CREATE INDEX idx_sv_interviewer ON survey_validated(interviewer_id);
CREATE INDEX idx_sv_district    ON survey_validated(district);
CREATE INDEX idx_sv_status      ON survey_validated(record_status);
CREATE INDEX idx_issue_rule     ON issue_log(rule_id);
