#!/usr/bin/env python3
"""
inspect_sources.py
Inspect what fields are actually populated per source in the DB.
Run from crustdata-er root.
"""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(".").resolve()))
from src.db import get_conn

def main():
    conn = get_conn()

    for source in ("edgar", "gleif", "wikidata"):
        rows = conn.execute(f"""
            SELECT record_id, name_raw, name_normalized, ticker, domain,
                   country, city, sic_code, state, source_id
            FROM records WHERE source = '{source}'
        """).fetchall()
        cols = ["record_id","name_raw","name_normalized","ticker","domain",
                "country","city","sic_code","state","source_id"]

        total = len(rows)
        print(f"\n{'='*60}")
        print(f"SOURCE: {source.upper()}  ({total} records)")
        print(f"{'='*60}")

        # Field population stats
        for ci, col in enumerate(cols):
            populated = sum(1 for r in rows if r[ci] and str(r[ci]).strip() not in ("", "None", "nan"))
            print(f"  {col:25s}: {populated:6d} / {total}  ({populated/total:.0%})")

        # Sample 10 records with ticker
        with_ticker = [r for r in rows if r[3] and str(r[3]).strip() not in ("", "None")]
        print(f"\n  Sample records WITH ticker ({len(with_ticker)} total):")
        for r in with_ticker[:10]:
            print(f"    [{r[0]}]  ticker={r[3]}  name={r[1][:50]}  domain={r[4]}")

        # Sample 10 records with domain
        with_domain = [r for r in rows if r[4] and str(r[4]).strip() not in ("", "None")]
        print(f"\n  Sample records WITH domain ({len(with_domain)} total):")
        for r in with_domain[:10]:
            print(f"    [{r[0]}]  domain={r[4]}  name={r[1][:50]}")


if __name__ == "__main__":
    main()
