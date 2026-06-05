#!/usr/bin/env python3
"""investigate_gt_pairs.py - run from crustdata-er root."""

from __future__ import annotations
import sys
import re
from pathlib import Path

sys.path.insert(0, str(Path(".").resolve()))

from src.benchmark.ground_truth import get_ground_truth_pairs
from src.db import get_conn


def trigrams(s):
    if len(s) < 3:
        return {s} if s else set()
    return {s[i:i+3] for i in range(len(s) - 2)}


def jaccard(a, b):
    ta, tb = trigrams(a), trigrams(b)
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def jaro(s1, s2):
    if s1 == s2:
        return 1.0
    l1, l2 = len(s1), len(s2)
    if not l1 or not l2:
        return 0.0
    match_dist = max(l1, l2) // 2 - 1
    if match_dist < 0:
        match_dist = 0
    s1m = [False] * l1
    s2m = [False] * l2
    matches = 0
    for i in range(l1):
        for j in range(max(0, i - match_dist), min(i + match_dist + 1, l2)):
            if s2m[j] or s1[i] != s2[j]:
                continue
            s1m[i] = s2m[j] = True
            matches += 1
            break
    if not matches:
        return 0.0
    t = 0
    k = 0
    for i in range(l1):
        if not s1m[i]:
            continue
        while not s2m[k]:
            k += 1
        if s1[i] != s2[k]:
            t += 1
        k += 1
    return (matches/l1 + matches/l2 + (matches - t/2)/matches) / 3


def jaro_winkler(s1, s2, p=0.1):
    j = jaro(s1, s2)
    prefix = 0
    for c1, c2 in zip(s1[:4], s2[:4]):
        if c1 == c2:
            prefix += 1
        else:
            break
    return j + prefix * p * (1 - j)


def token_jaccard(a, b):
    ta, tb = set(a.split()), set(b.split())
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def classify(na, nb, raw_a, raw_b):
    if na == nb:
        return "exact_normalized"
    ta, tb = set(na.split()), set(nb.split())
    if ta and tb and (ta.issubset(tb) or tb.issubset(ta)):
        return "abbreviation"
    if sorted(ta) == sorted(tb) and ta != tb:
        return "token_order"
    jw = jaro_winkler(na, nb)
    if jw >= 0.88:
        return "suffix_variation"
    tj = token_jaccard(na, nb)
    if tj >= 0.5:
        return "suffix_variation"
    j3 = jaccard(na, nb)
    if j3 < 0.15 and jw < 0.7:
        return "rebrand_alias"
    return "punctuation_variation"


def main():
    conn = get_conn()

    rows = conn.execute(
        "SELECT record_id, source, name_raw, name_normalized, ticker, domain FROM records"
    ).fetchall()
    rec_map = {r[0]: {"source": r[1], "name_raw": r[2],
                      "name_normalized": r[3] or "",
                      "ticker": r[4], "domain": r[5]} for r in rows}
    all_rids = set(rec_map)

    cp_rows = conn.execute("SELECT record_id_a, record_id_b FROM candidate_pairs").fetchall()
    candidate_set = set()
    for a, b in cp_rows:
        candidate_set.add((a, b) if a < b else (b, a))

    gt_pairs = get_ground_truth_pairs()
    print(f"GT pairs defined: {len(gt_pairs)}")
    print(f"Records in DB: {len(all_rids)}")
    print(f"Candidate pairs in DB: {len(candidate_set)}")

    results = []
    missing = 0

    for a, b, _ in gt_pairs:
        if a not in all_rids or b not in all_rids:
            missing += 1
            continue
        ra, rb = rec_map[a], rec_map[b]
        na, nb = ra["name_normalized"], rb["name_normalized"]
        j3 = jaccard(na, nb)
        jw = jaro_winkler(na, nb)
        tj = token_jaccard(na, nb)
        key = (a, b) if a < b else (b, a)
        in_cands = key in candidate_set
        cat = classify(na, nb, ra["name_raw"], rb["name_raw"])

        same_ticker = bool(ra["ticker"] and rb["ticker"] and ra["ticker"] == rb["ticker"])
        same_domain = bool(ra["domain"] and rb["domain"] and ra["domain"] == rb["domain"])

        results.append({
            "id_a": a, "id_b": b,
            "src_a": ra["source"], "src_b": rb["source"],
            "raw_a": ra["name_raw"], "raw_b": rb["name_raw"],
            "norm_a": na, "norm_b": nb,
            "j3": j3, "jw": jw, "tj": tj,
            "in_cands": in_cands,
            "cat": cat,
            "lsh_miss": j3 < 0.4,
            "same_ticker": same_ticker,
            "same_domain": same_domain,
            "ticker_a": ra["ticker"], "ticker_b": rb["ticker"],
            "domain_a": ra["domain"], "domain_b": rb["domain"],
        })

    evaluated = len(results)
    survived = sum(1 for r in results if r["in_cands"])
    missed_list = [r for r in results if not r["in_cands"]]

    print(f"\nSkipped (not in DB): {missing}")
    print(f"Evaluated: {evaluated}")
    print(f"Survived blocking: {survived} ({survived/evaluated:.1%})")
    print(f"Missed: {len(missed_list)}")

    # Category counts
    cats = {}
    for r in results:
        cats[r["cat"]] = cats.get(r["cat"], 0) + 1

    print("\n--- Category breakdown (all evaluated) ---")
    for cat, cnt in sorted(cats.items(), key=lambda x: -x[1]):
        print(f"  {cat:30s}: {cnt}")

    # Failure modes
    fm = {"rebrand_alias": 0, "lsh_threshold": 0, "normalization": 0, "ticker_domain": 0}
    for r in missed_list:
        if r["cat"] == "rebrand_alias":
            fm["rebrand_alias"] += 1
        elif r["lsh_miss"]:
            fm["lsh_threshold"] += 1
        if r["cat"] in ("exact_normalized", "suffix_variation"):
            fm["normalization"] += 1
        if r["same_ticker"] or r["same_domain"]:
            fm["ticker_domain"] += 1

    n_missed = len(missed_list)
    print("\n--- Failure modes (missed pairs) ---")
    print(f"  Q1 Rebrand/alias:       {fm['rebrand_alias']} ({fm['rebrand_alias']/n_missed:.1%})")
    print(f"  Q2 Normalization gaps:  {fm['normalization']} ({fm['normalization']/n_missed:.1%})")
    print(f"  Q3 LSH threshold:       {fm['lsh_threshold']} ({fm['lsh_threshold']/n_missed:.1%})")
    print(f"  Q4 Missing ticker/dom:  {fm['ticker_domain']} ({fm['ticker_domain']/n_missed:.1%})")

    # Write markdown report
    out = Path("reports/GROUND_TRUTH_CLASSIFICATION.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    lines.append("# Ground Truth Pair Classification\n")
    lines.append("_Live DuckDB query — no mocks._\n")
    lines.append(f"- GT pairs defined: {len(gt_pairs)}")
    lines.append(f"- Skipped (record not in 100k subset): {missing}")
    lines.append(f"- Evaluated: {evaluated}")
    lines.append(f"- Survived blocking: {survived} ({survived/evaluated:.1%})")
    lines.append(f"- Missed by blocking: {n_missed}\n")

    lines.append("## Category Counts\n")
    lines.append("| Category | Count | % of Evaluated |")
    lines.append("|---|---|---|")
    for cat, cnt in sorted(cats.items(), key=lambda x: -x[1]):
        lines.append(f"| {cat} | {cnt} | {cnt/evaluated:.1%} |")

    lines.append("\n## Blocking Failure Mode Analysis\n")
    lines.append(f"Total missed: **{n_missed}**\n")
    lines.append("| # | Question | Count | % of Missed |")
    lines.append("|---|---|---|---|")
    lines.append(f"| Q1 | Rebrand/alias | {fm['rebrand_alias']} | {fm['rebrand_alias']/n_missed:.1%} |")
    lines.append(f"| Q2 | Normalization gaps | {fm['normalization']} | {fm['normalization']/n_missed:.1%} |")
    lines.append(f"| Q3 | LSH threshold too strict | {fm['lsh_threshold']} | {fm['lsh_threshold']/n_missed:.1%} |")
    lines.append(f"| Q4 | Missing ticker/domain data | {fm['ticker_domain']} | {fm['ticker_domain']/n_missed:.1%} |")

    if fm["rebrand_alias"] / n_missed > 0.2:
        lines.append("\n> [!WARNING] Rebrands >20% of missed pairs — alias table should be designed.")
    else:
        lines.append("\n> [!NOTE] Rebrands ≤20% of missed — alias table is NOT the primary fix needed.")

    lines.append("\n## Full Pair Table\n")
    lines.append("| # | Src A | Src B | Raw A | Raw B | Norm A | Norm B | J3 | JW | TJ | Blocked? | Category |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(results, 1):
        sym = "YES" if r["in_cands"] else "NO"
        lines.append(
            f"| {i} | {r['src_a']} | {r['src_b']} "
            f"| {r['raw_a'][:40]} | {r['raw_b'][:40]} "
            f"| {r['norm_a'][:35]} | {r['norm_b'][:35]} "
            f"| {r['j3']:.3f} | {r['jw']:.3f} | {r['tj']:.3f} "
            f"| {sym} | {r['cat']} |"
        )

    lines.append("\n## Missed Pairs — Detailed\n")
    for r in missed_list:
        lines.append(f"### {r['id_a']} ↔ {r['id_b']}")
        lines.append(f"- Sources: **{r['src_a']}** ↔ **{r['src_b']}**")
        lines.append(f"- Raw: `{r['raw_a']}` vs `{r['raw_b']}`")
        lines.append(f"- Normalized: `{r['norm_a']}` vs `{r['norm_b']}`")
        lines.append(f"- Jaccard 3-gram: **{r['j3']:.4f}** (LSH threshold = 0.4)")
        lines.append(f"- Jaro-Winkler: {r['jw']:.4f}")
        lines.append(f"- Token Jaccard: {r['tj']:.4f}")
        lines.append(f"- Category: **{r['cat']}**")
        lines.append(f"- Ticker A: `{r['ticker_a']}`, Ticker B: `{r['ticker_b']}`")
        lines.append(f"- Domain A: `{r['domain_a']}`, Domain B: `{r['domain_b']}`")
        lines.append("")

    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nReport written to: {out.resolve()}")


if __name__ == "__main__":
    main()
