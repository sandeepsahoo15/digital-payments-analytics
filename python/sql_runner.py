"""
sql_runner.py
Runs every labelled query (-- @name: ...) in sql/01-03 against MySQL and saves each result
to outputs/sql/<name>.csv, so the Python scripts, notebook and Power BI can reuse them.

Connection settings come from environment variables (defaults suit a local install):
  MYSQL_HOST=localhost MYSQL_USER=root MYSQL_PASSWORD=... MYSQL_DB=digital_payments
"""
import os
import re
import time
from pathlib import Path

import pandas as pd
import pymysql

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "sql"
OUT.mkdir(parents=True, exist_ok=True)

con = pymysql.connect(host=os.getenv("MYSQL_HOST", "localhost"), user=os.getenv("MYSQL_USER", "root"),
                      password=os.getenv("MYSQL_PASSWORD", ""), database=os.getenv("MYSQL_DB", "digital_payments"))
for f in sorted((ROOT / "sql").glob("0[1-9]_*.sql")):
    blocks = re.split(r"^-- @name: ", f.read_text(), flags=re.M)[1:]
    print(f"\n{f.name}")
    for b in blocks:
        name, body = b.split("\n", 1)
        t0 = time.time()
        with con.cursor() as cur:
            cur.execute(body.strip().rstrip(";"))
            df = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
        df.to_csv(OUT / f"{name.strip()}.csv", index=False)
        print(f"  {name.strip():36s} rows={len(df):4d}  {time.time() - t0:5.1f}s")
con.close()
