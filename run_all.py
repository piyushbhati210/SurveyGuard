"""Run the full SurveyGuard pipeline: generate data -> clean & validate -> load DB + SQL analysis."""
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
for step in ["generate_data.py", "clean_validate.py", "load_db.py", "export_web.py"]:
    print(f"\n########## {step}")
    subprocess.run([sys.executable, str(SRC / step)], check=True, cwd=SRC)
print("\nDone. Start the dashboard with:  streamlit run app/dashboard.py")
