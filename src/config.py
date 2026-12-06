"""Shared configuration for SurveyGuard: paths, reference data and validation thresholds."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
REF = DATA / "reference"
PROCESSED = DATA / "processed"
REPORTS = ROOT / "reports"
DB_PATH = DATA / "surveyguard.db"

RAW_FILE = RAW / "survey_responses_raw.csv"

# district -> (state, latitude, longitude, urban share, main language, completes target)
DISTRICTS = {
    "Pune":        ("Maharashtra",   18.52, 73.86, 0.65, "Marathi", 300),
    "Nagpur":      ("Maharashtra",   21.15, 79.09, 0.55, "Marathi", 300),
    "Nashik":      ("Maharashtra",   20.00, 73.79, 0.45, "Marathi", 300),
    "Thane":       ("Maharashtra",   19.22, 72.98, 0.70, "Marathi", 300),
    "Lucknow":     ("Uttar Pradesh", 26.85, 80.95, 0.60, "Hindi",   300),
    "Varanasi":    ("Uttar Pradesh", 25.32, 82.97, 0.45, "Hindi",   300),
    "Agra":        ("Uttar Pradesh", 27.18, 78.01, 0.45, "Hindi",   300),
    "Kanpur Nagar":("Uttar Pradesh", 26.45, 80.33, 0.60, "Hindi",   300),
    "Patna":       ("Bihar",         25.59, 85.14, 0.50, "Hindi",   300),
    "Gaya":        ("Bihar",         24.79, 85.00, 0.20, "Hindi",   300),
    "Muzaffarpur": ("Bihar",         26.12, 85.39, 0.20, "Hindi",   300),
    "Bhagalpur":   ("Bihar",         25.24, 86.98, 0.25, "Hindi",   300),
    "Jaipur":      ("Rajasthan",     26.91, 75.79, 0.55, "Hindi",   300),
    "Jodhpur":     ("Rajasthan",     26.24, 73.02, 0.40, "Hindi",   300),
    "Udaipur":     ("Rajasthan",     24.58, 73.71, 0.30, "Hindi",   300),
    "Kota":        ("Rajasthan",     25.21, 75.86, 0.45, "Hindi",   300),
    "Kolkata":     ("West Bengal",   22.57, 88.36, 0.95, "Bengali", 300),
    "Bardhaman":   ("West Bengal",   23.23, 87.86, 0.35, "Bengali", 300),
    "Darjeeling":  ("West Bengal",   27.04, 88.26, 0.35, "Bengali", 300),
    "Murshidabad": ("West Bengal",   24.18, 88.27, 0.20, "Bengali", 300),
}

# Common spelling / legacy names seen in field data -> standard name
DISTRICT_ALIASES = {
    "puna": "Pune", "poona": "Pune", "nasik": "Nashik", "thana": "Thane",
    "benaras": "Varanasi", "banaras": "Varanasi", "kashi": "Varanasi",
    "kanpur": "Kanpur Nagar", "cawnpore": "Kanpur Nagar",
    "calcutta": "Kolkata", "burdwan": "Bardhaman", "darjiling": "Darjeeling",
    "jaipur city": "Jaipur", "lko": "Lucknow", "muzaffarpore": "Muzaffarpur",
}

GENDER_MAP = {"m": "Male", "male": "Male", "man": "Male",
              "f": "Female", "female": "Female", "woman": "Female",
              "o": "Other", "other": "Other", "third gender": "Other"}
CONSENT_MAP = {"yes": "Yes", "y": "Yes", "1": "Yes", "true": "Yes", "haan": "Yes",
               "no": "No", "n": "No", "0": "No", "false": "No", "nahi": "No"}
AREA_MAP = {"urban": "Urban", "u": "Urban", "city": "Urban",
            "rural": "Rural", "r": "Rural", "village": "Rural"}

RATING_COLS = ["q1_household_finances", "q2_essential_services",
               "q3_healthcare_access", "q4_employment_outlook",
               "q5_overall_satisfaction"]

# Validation thresholds (business rules agreed with the research team)
MIN_AGE, MAX_AGE = 18, 99
RATING_MIN, RATING_MAX = 1, 5
SHORT_DURATION_MIN = 5        # a full interview cannot be done properly in < 5 min
LONG_DURATION_MIN = 60
GPS_MAX_KM = 30               # interview location must be near assigned district
WORK_HOUR_START, WORK_HOUR_END = 8, 21
MAX_INTERVIEWS_PER_DAY = 20
SURVEY_START, SURVEY_END = "2026-11-01", "2026-11-30"

AGE_QUOTAS = {"18-29": 0.30, "30-44": 0.30, "45-59": 0.25, "60+": 0.15}
GENDER_QUOTAS = {"Male": 0.50, "Female": 0.50}
