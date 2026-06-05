#!/usr/bin/env python3
"""
audit_benchmark.py
Audits every identifier in KNOWN_MATCHES against the actual resolved entity in DB.
Run from crustdata-er root.
"""
from __future__ import annotations
import sys
import csv
from pathlib import Path

sys.path.insert(0, str(Path(".").resolve()))

from src.benchmark.ground_truth import KNOWN_MATCHES
from src.db import get_conn

# Expected company names — same order as KNOWN_MATCHES
EXPECTED_NAMES = [
    "Apple Inc.",
    "Microsoft Corporation",
    "Alphabet Inc. (Google)",
    "IBM",
    "Intel Corporation",
    "Johnson & Johnson",
    "Exxon Mobil",
    "General Electric",
    "Walmart",
    "Boeing",
    "Caterpillar",
    "Amazon",
    "Meta Platforms (Facebook)",
    "Tesla",
    "Airbnb",
    "Visa Inc.",
    "Mastercard",
    "Lockheed Martin",
    "Morgan Stanley",
    "Goldman Sachs",
    "JPMorgan Chase",
    "Bank of America",
    "Pfizer",
    "Salesforce",
    "Oracle",
    "Berkshire Hathaway",
    "3M",
    "Procter & Gamble",
    "Deere & Company",
]

def name_match(resolved: str, expected: str) -> bool:
    """Loose match: check if any significant word from expected appears in resolved."""
    if not resolved:
        return False
    r = resolved.lower()
    e = expected.lower()
    # Grab the first significant word from expected (skip Inc/Corp etc)
    stopwords = {"inc", "corp", "corporation", "co", "ltd", "llc", "the", "&", "and", "plc"}
    tokens = [t.strip(".,()") for t in e.split() if t.strip(".,()").lower() not in stopwords and len(t) > 2]
    if not tokens:
        return False
    # All significant tokens must appear in resolved
    return all(tok in r for tok in tokens[:2])


def main():
    conn = get_conn()

    # Build lookup: record_id -> name_raw
    rows = conn.execute("SELECT record_id, name_raw, source FROM records").fetchall()
    rec_map = {r[0]: {"name_raw": r[1], "source": r[2]} for r in rows}

    results = []

    for i, (cik, lei, qid) in enumerate(KNOWN_MATCHES):
        expected = EXPECTED_NAMES[i] if i < len(EXPECTED_NAMES) else f"Company {i+1}"

        for id_type, id_val, record_id in [
            ("CIK",  cik, f"edgar_{cik}"),
            ("LEI",  lei, f"gleif_{lei}"),
            ("QID",  qid, f"wikidata_{qid}"),
        ]:
            rec = rec_map.get(record_id)
            if rec is None:
                resolved = "NOT IN DB"
                status = "NOT_IN_SUBSET"
            else:
                resolved = rec["name_raw"]
                status = "VALID" if name_match(resolved, expected) else "INVALID"

            results.append({
                "expected_company": expected,
                "source": id_type.lower() if id_type != "CIK" else "edgar",
                "id_type": id_type,
                "id_value": id_val,
                "record_id": record_id,
                "resolved_entity": resolved,
                "expected_entity": expected,
                "status": status,
            })

    # ── Stats ────────────────────────────────────────────────────────────────
    in_db    = [r for r in results if r["status"] != "NOT_IN_SUBSET"]
    valid    = [r for r in in_db if r["status"] == "VALID"]
    invalid  = [r for r in in_db if r["status"] == "INVALID"]
    not_in   = [r for r in results if r["status"] == "NOT_IN_SUBSET"]

    total_defined = len(results)
    total_in_db   = len(in_db)
    n_valid       = len(valid)
    n_invalid     = len(invalid)
    n_not_in      = len(not_in)
    invalid_pct   = n_invalid / total_in_db if total_in_db else 0

    print(f"Total identifiers defined : {total_defined}")
    print(f"In 100k subset            : {total_in_db}")
    print(f"Not in subset             : {n_not_in}")
    print(f"VALID                     : {n_valid}")
    print(f"INVALID                   : {n_invalid}  ({invalid_pct:.1%})")

    # Root cause tally for invalid records
    root_causes = {}
    for r in invalid:
        it = r["id_type"]
        root_causes[it] = root_causes.get(it, 0) + 1

    print("\nRoot causes (by identifier type):")
    for k, v in sorted(root_causes.items(), key=lambda x: -x[1]):
        print(f"  Incorrect {k}: {v}")

    # ── Write IDENTIFIER_AUDIT.csv ───────────────────────────────────────────
    csv_path = Path("reports/IDENTIFIER_AUDIT.csv")
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "company_name", "identifier_type", "identifier",
            "resolved_entity", "expected_entity", "status"
        ])
        writer.writeheader()
        for r in results:
            writer.writerow({
                "company_name":     r["expected_company"],
                "identifier_type":  r["id_type"],
                "identifier":       r["id_value"],
                "resolved_entity":  r["resolved_entity"],
                "expected_entity":  r["expected_entity"],
                "status":           r["status"],
            })
    print(f"\nCSV written: {csv_path.resolve()}")

    # ── Write BENCHMARK_INTEGRITY_AUDIT.md ───────────────────────────────────
    md_path = Path("reports/BENCHMARK_INTEGRITY_AUDIT.md")
    lines = []
    lines.append("# Benchmark Integrity Audit\n")
    lines.append("_All data queried live from DuckDB. No mocks._\n")

    lines.append("## Summary\n")
    lines.append(f"| Metric | Value |")
    lines.append(f"|---|---|")
    lines.append(f"| Total identifiers defined | {total_defined} |")
    lines.append(f"| Present in 100k subset | {total_in_db} |")
    lines.append(f"| Not in subset (skipped) | {n_not_in} |")
    lines.append(f"| **VALID** | **{n_valid}** |")
    lines.append(f"| **INVALID** | **{n_invalid}** |")
    lines.append(f"| **Invalid %** | **{invalid_pct:.1%}** |")
    lines.append("")

    # Verdict
    if invalid_pct >= 0.50:
        verdict = "## VERDICT: BENCHMARK_INVALID\n"
        justification = (
            f"{n_invalid} of {total_in_db} identifiers in the 100k subset "
            f"({invalid_pct:.1%}) resolve to completely wrong entities. "
            "The F1 score is not a meaningful measure of entity resolution quality "
            "because the ground truth labels point to wrong records. "
            "The benchmark must be repaired before any performance conclusions can be drawn."
        )
    elif invalid_pct >= 0.20:
        verdict = "## VERDICT: BENCHMARK_INVALID\n"
        justification = (
            f"{n_invalid} of {total_in_db} identifiers ({invalid_pct:.1%}) are corrupted. "
            "This is sufficient to materially distort precision, recall, and F1. "
            "Benchmark must be repaired."
        )
    else:
        verdict = "## VERDICT: BENCHMARK_VALID\n"
        justification = (
            f"Only {n_invalid} of {total_in_db} identifiers ({invalid_pct:.1%}) are invalid. "
            "The benchmark is substantially intact."
        )

    lines.append(verdict)
    lines.append(justification)
    lines.append("")

    # Root cause table
    lines.append("## Root Cause Analysis (Invalid Records)\n")
    lines.append("| Identifier Type | Count | Root Cause |")
    lines.append("|---|---|---|")
    rc_desc = {
        "CIK": "Incorrect CIK-to-company mapping in ground_truth.py",
        "LEI": "Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)",
        "QID": "Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)",
    }
    for k, v in sorted(root_causes.items(), key=lambda x: -x[1]):
        lines.append(f"| {k} | {v} | {rc_desc.get(k, 'Unknown')} |")
    lines.append("")

    # Full record table
    lines.append("## Full Record Table\n")
    lines.append("| # | Expected Company | ID Type | ID Value | Resolved Entity | Status |")
    lines.append("|---|---|---|---|---|---|")
    for i, r in enumerate(results, 1):
        status_icon = {"VALID": "✅ VALID", "INVALID": "❌ INVALID", "NOT_IN_SUBSET": "⚪ NOT IN SUBSET"}.get(r["status"], r["status"])
        lines.append(
            f"| {i} "
            f"| {r['expected_company']} "
            f"| {r['id_type']} "
            f"| `{r['id_value']}` "
            f"| {r['resolved_entity'][:60]} "
            f"| {status_icon} |"
        )
    lines.append("")

    # Invalid details
    lines.append("## Invalid Records — Detail\n")
    for r in invalid:
        lines.append(f"### {r['expected_company']} — {r['id_type']} `{r['id_value']}`")
        lines.append(f"- **Expected**: {r['expected_entity']}")
        lines.append(f"- **Actual resolved entity**: `{r['resolved_entity']}`")
        lines.append(f"- **Record ID in DB**: `{r['record_id']}`")
        lines.append(f"- **Root cause**: {rc_desc.get(r['id_type'], 'Unknown')}")
        lines.append("")

    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Audit written: {md_path.resolve()}")

    # Final verdict to stdout
    print(f"\n{'='*60}")
    if invalid_pct >= 0.20:
        print("FINAL VERDICT: BENCHMARK_INVALID")
    else:
        print("FINAL VERDICT: BENCHMARK_VALID")
    print(f"  {n_invalid}/{total_in_db} identifiers resolve to wrong entities ({invalid_pct:.1%})")
    print('='*60)


if __name__ == "__main__":
    main()
