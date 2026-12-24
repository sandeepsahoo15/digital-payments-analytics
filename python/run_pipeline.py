"""
run_pipeline.py
Rebuild the whole project end to end:
  generate data -> clean -> load MySQL -> run SQL analyses -> EDA -> segmentation -> forecasting -> Excel
MySQL steps are skipped (with a message) if MySQL is not reachable, so the Python analysis still runs.
Usage:  python python/run_pipeline.py            (from the repository root)
        python python/run_pipeline.py --skip-generate   (reuse data/raw)
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / "python"

def run(cmd, **kw):
    print(f"\n>>> {' '.join(map(str, cmd)) if isinstance(cmd, list) else cmd}", flush=True)
    subprocess.run(cmd, check=True, cwd=ROOT, **kw)

if "--skip-generate" not in sys.argv:
    run([sys.executable, PY / "00_generate_data.py"])
run([sys.executable, PY / "01_data_cleaning.py"])

user, pwd = os.getenv("MYSQL_USER", "root"), os.getenv("MYSQL_PASSWORD", "")
try:
    with open(ROOT / "sql" / "00_schema.sql") as f:
        run(["mysql", "--local-infile=1", f"-u{user}"] + ([f"-p{pwd}"] if pwd else []), stdin=f)
    run([sys.executable, PY / "sql_runner.py"])
except (FileNotFoundError, subprocess.CalledProcessError) as e:
    print(f"!! MySQL step skipped ({e}). The Python analysis below does not need MySQL.")

for step in ["02_eda.py", "03_customer_segmentation.py", "04_transaction_forecasting.py", "05_build_excel_dashboard.py"]:
    run([sys.executable, PY / step])
print("\nDone.")
