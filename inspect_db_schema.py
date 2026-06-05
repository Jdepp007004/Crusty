#!/usr/bin/env python3
"""inspect_db_schema.py - show all tables and row counts in the DuckDB."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(".").resolve()))
from src.db import get_conn

def main():
    conn = get_conn()
    tables = conn.execute("SHOW TABLES").fetchall()
    print("Tables in DB:")
    for (t,) in tables:
        cnt = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        cols = conn.execute(f"DESCRIBE {t}").fetchall()
        print(f"\n  [{t}]  rows={cnt}")
        for col in cols:
            print(f"    {col[0]:30s}  {col[1]}")

if __name__ == "__main__":
    main()
