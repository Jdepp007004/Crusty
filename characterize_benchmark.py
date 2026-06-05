#!/usr/bin/env python3
"""
characterize_benchmark.py
Phases 1-3 of V2 benchmark characterization.
Runs against current DB state — no pipeline run required.
Run from crustdata-er root.
"""
from __future__ import annotations
import sys
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(".").resolve()))
from src.benchmark.ground_truth import KNOWN_MATCHES, get_ground_truth_pairs
from src.db import get_conn


# ── similarity helpers ────────────────────────────────────────────────────────

def jaro(s1, s2):
    if s1 == s2: return 1.0
    l1, l2 = len(s1), len(s2)
    if not l1 or not l2: return 0.0
    md = max(l1, l2) // 2 - 1
    if md < 0: md = 0
    s1m = [False]*l1; s2m = [False]*l2
    matches = 0
    for i in range(l1):
        for j in range(max(0, i-md), min(i+md+1, l2)):
            if s2m[j] or s1[i] != s2[j]: continue
            s1m[i] = s2m[j] = True; matches += 1; break
    if not matches: return 0.0
    t = 0; k = 0
    for i in range(l1):
        if not s1m[i]: continue
        while not s2m[k]: k += 1
        if s1[i] != s2[k]: t += 1
        k += 1
    return (matches/l1 + matches/l2 + (matches-t/2)/matches) / 3

def jaro_winkler(s1, s2, p=0.1):
    j = jaro(s1, s2)
    prefix = sum(1 for c1, c2 in zip(s1[:4], s2[:4]) if c1 == c2)
    return j + prefix * p * (1 - j)

def token_jaccard(a, b):
    ta, tb = set(a.split()), set(b.split())
    if not ta and not tb: return 1.0
    if not ta or not tb: return 0.0
    return len(ta & tb) / len(ta | tb)

def trigrams(s):
    if len(s) < 3: return {s} if s else set()
    return {s[i:i+3] for i in range(len(s) - 2)}

def jaccard_3g(a, b):
    ta, tb = trigrams(a), trigrams(b)
    if not ta and not tb: return 1.0
    if not ta or not tb: return 0.0
    return len(ta & tb) / len(ta | tb)


# ── pair classification ───────────────────────────────────────────────────────

def classify_pair(raw_a, raw_b, norm_a, norm_b):
    """
    Classify the relationship between two company name pairs.
    Returns (category, difficulty)
    """
    # Exact after normalization
    if norm_a == norm_b:
        return "Exact Match", "Easy"

    ta = set(norm_a.split())
    tb = set(norm_b.split())

    # One is strict subset of the other (abbreviation or short-form)
    # e.g. "ibm" vs "international business machines"
    if ta and tb:
        if ta.issubset(tb) or tb.issubset(ta):
            # If one is much shorter, it's an abbreviation
            len_ratio = min(len(norm_a), len(norm_b)) / max(len(norm_a), len(norm_b))
            if len_ratio < 0.5:
                return "Abbreviation", "Hard"
            return "Abbreviation", "Medium"

    # Same tokens, different order
    if sorted(ta) == sorted(tb) and ta != tb:
        return "Token Order Variation", "Medium"

    jw = jaro_winkler(norm_a, norm_b)
    tj = token_jaccard(norm_a, norm_b)
    j3 = jaccard_3g(norm_a, norm_b)

    # Corporate suffix variation: high JW but not exact
    # e.g. "microsoft corp" vs "microsoft corporation" → both normalize to "microsoft"
    # but if they didn't normalize: "microsoft corp" vs "microsoft" would be here
    if jw >= 0.92:
        return "Corporate Suffix Variation", "Easy"

    # High token overlap — minor fuzzy
    if tj >= 0.6:
        return "Minor Fuzzy Match", "Medium"

    # Moderate similarity
    if jw >= 0.75 or j3 >= 0.4:
        return "Major Fuzzy Match", "Hard"

    # Parent/subsidiary: shared first token, rest different
    if ta and tb and list(ta)[0] == list(tb)[0]:
        return "Parent/Subsidiary", "Hard"

    # Low similarity — alias or rebrand
    return "Alias/Rebrand", "Hard"


def main():
    conn = get_conn()

    # Load records
    rows = conn.execute(
        "SELECT record_id, source, name_raw, name_normalized FROM records"
    ).fetchall()
    rec_map = {r[0]: {"source": r[1], "name_raw": r[2], "name_normalized": r[3] or ""}
               for r in rows}
    all_rids = set(rec_map)

    # Load candidate pairs
    cp_rows = conn.execute(
        "SELECT record_id_a, record_id_b, blocker FROM candidate_pairs"
    ).fetchall()
    candidate_map: dict[tuple[str,str], list[str]] = defaultdict(list)
    for a, b, blocker in cp_rows:
        key = (a, b) if a < b else (b, a)
        candidate_map[key].append(blocker)

    total_candidates = len(cp_rows)
    print(f"Records in DB     : {len(all_rids)}")
    print(f"Candidate pairs   : {total_candidates}")

    gt_pairs = get_ground_truth_pairs()
    print(f"V2 GT pairs       : {len(gt_pairs)}")

    # ── Classify every pair ───────────────────────────────────────────────────
    classified = []
    for a, b, _ in gt_pairs:
        if a not in all_rids or b not in all_rids:
            classified.append({
                "id_a": a, "id_b": b,
                "in_db": False,
                "raw_a": "NOT_IN_DB", "raw_b": "NOT_IN_DB",
                "norm_a": "", "norm_b": "",
                "category": "SKIPPED", "difficulty": "N/A",
                "jw": 0, "tj": 0, "j3": 0,
                "in_candidates": False, "blockers": [],
            })
            continue

        ra, rb = rec_map[a], rec_map[b]
        norm_a, norm_b = ra["name_normalized"], rb["name_normalized"]
        raw_a, raw_b = ra["name_raw"], rb["name_raw"]

        jw = jaro_winkler(norm_a, norm_b)
        tj = token_jaccard(norm_a, norm_b)
        j3 = jaccard_3g(norm_a, norm_b)

        cat, diff = classify_pair(raw_a, raw_b, norm_a, norm_b)
        key = (a, b) if a < b else (b, a)
        blockers = candidate_map.get(key, [])

        classified.append({
            "id_a": a, "id_b": b,
            "in_db": True,
            "raw_a": raw_a, "raw_b": raw_b,
            "norm_a": norm_a, "norm_b": norm_b,
            "category": cat, "difficulty": diff,
            "jw": round(jw, 4), "tj": round(tj, 4), "j3": round(j3, 4),
            "in_candidates": len(blockers) > 0,
            "blockers": list(set(blockers)),
        })

    in_db_pairs = [c for c in classified if c["in_db"]]
    n = len(in_db_pairs)
    print(f"Pairs evaluated   : {n}")
    survived = [c for c in in_db_pairs if c["in_candidates"]]
    print(f"Survived blocking : {len(survived)} ({len(survived)/n:.1%})")

    # ── Category counts ───────────────────────────────────────────────────────
    cat_counts = defaultdict(int)
    diff_counts = defaultdict(int)
    for c in in_db_pairs:
        cat_counts[c["category"]] += 1
        diff_counts[c["difficulty"]] += 1

    # ── Blocker contribution ──────────────────────────────────────────────────
    blocker_tp = defaultdict(int)  # GT pairs captured per blocker
    for c in in_db_pairs:
        for bl in c["blockers"]:
            blocker_tp[bl] += 1

    # ── WRITE Phase 1: BENCHMARK_V2_DIFFICULTY.md ─────────────────────────────
    p = Path("reports/BENCHMARK_V2_DIFFICULTY.md")
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    lines.append("# Benchmark V2 Difficulty Analysis\n")
    lines.append(f"_V2 pairs: {n} evaluated of {len(gt_pairs)} defined_\n")

    lines.append("## Category Distribution\n")
    lines.append("| Category | Count | % | Difficulty |")
    lines.append("|---|---|---|---|")
    diff_map = {
        "Exact Match": "Easy",
        "Corporate Suffix Variation": "Easy",
        "Abbreviation": "Medium/Hard",
        "Token Order Variation": "Medium",
        "Minor Fuzzy Match": "Medium",
        "Major Fuzzy Match": "Hard",
        "Parent/Subsidiary": "Hard",
        "Alias/Rebrand": "Hard",
    }
    for cat, cnt in sorted(cat_counts.items(), key=lambda x: -x[1]):
        lines.append(f"| {cat} | {cnt} | {cnt/n:.1%} | {diff_map.get(cat,'?')} |")
    lines.append("")

    lines.append("## Full Pair Classification\n")
    lines.append("| # | EDGAR Name | GLEIF Name | Norm A | Norm B | JW | J3 | Category | Difficulty | Blocked? |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for i, c in enumerate(in_db_pairs, 1):
        bl_sym = "YES" if c["in_candidates"] else "NO"
        lines.append(
            f"| {i} | {c['raw_a'][:40]} | {c['raw_b'][:40]} "
            f"| {c['norm_a'][:30]} | {c['norm_b'][:30]} "
            f"| {c['jw']} | {c['j3']} "
            f"| {c['category']} | {c['difficulty']} | {bl_sym} |"
        )
    lines.append("")

    lines.append("## Per-Category Detail\n")
    by_cat = defaultdict(list)
    for c in in_db_pairs:
        by_cat[c["category"]].append(c)
    for cat, pairs in sorted(by_cat.items()):
        lines.append(f"### {cat} ({len(pairs)} pairs)\n")
        for c in pairs[:5]:
            lines.append(f"- `{c['raw_a']}` ↔ `{c['raw_b']}`")
            lines.append(f"  - Norm: `{c['norm_a']}` ↔ `{c['norm_b']}`")
            lines.append(f"  - JW={c['jw']}, J3={c['j3']}, Blocked={c['in_candidates']}")
        lines.append("")

    p.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nBENCHMARK_V2_DIFFICULTY.md written.")

    # ── WRITE Phase 2: BENCHMARK_STRENGTH.md ─────────────────────────────────
    easy = diff_counts["Easy"]
    medium = diff_counts["Medium"]
    hard = diff_counts["Hard"]

    p2 = Path("reports/BENCHMARK_STRENGTH.md")
    lines2 = []
    lines2.append("# Benchmark V2 Strength Assessment\n")
    lines2.append(f"Total V2 pairs evaluated: **{n}**\n")
    lines2.append("## Difficulty Breakdown\n")
    lines2.append("| Difficulty | Count | % | Description |")
    lines2.append("|---|---|---|---|")
    lines2.append(f"| Easy | {easy} | {easy/n:.1%} | Exact match or corporate suffix variation |")
    lines2.append(f"| Medium | {medium} | {medium/n:.1%} | Abbreviation, token order, minor fuzzy |")
    lines2.append(f"| Hard | {hard} | {hard/n:.1%} | Major fuzzy, alias, rebrand, subsidiary |")
    lines2.append("")

    lines2.append("## Benchmark Strength Verdict\n")
    easy_pct = easy / n
    if easy_pct > 0.70:
        verdict = "**WEAK** — Benchmark is dominated by easy pairs. A simple exact-match baseline would score highly."
        strength_score = "WEAK"
    elif easy_pct > 0.40:
        verdict = "**MODERATE** — Mix of easy and medium pairs. Measures basic ER capability but not robust."
        strength_score = "MODERATE"
    else:
        verdict = "**STRONG** — Significant proportion of hard pairs. Tests real ER capability."
        strength_score = "STRONG"

    lines2.append(f"{verdict}\n")
    lines2.append("## Implications\n")
    lines2.append(f"- Easy pairs ({easy_pct:.0%}): any system with correct blocking + exact-name lookup will catch these")
    lines2.append(f"- Medium pairs ({medium/n:.0%}): require fuzzy matching or token reasoning")
    lines2.append(f"- Hard pairs ({hard/n:.0%}): require alias tables, embedding similarity, or structured metadata matching")
    lines2.append("")
    lines2.append("## Category Detail\n")
    lines2.append("| Category | Difficulty | Count | Typical Blocking Strategy |")
    lines2.append("|---|---|---|---|")
    strat = {
        "Exact Match": "Any blocker catches this",
        "Corporate Suffix Variation": "LSH or exact normalized name",
        "Abbreviation": "Token overlap or alias table",
        "Token Order Variation": "LSH or token-set matching",
        "Minor Fuzzy Match": "LSH with low threshold",
        "Major Fuzzy Match": "Embedding similarity required",
        "Alias/Rebrand": "External alias table required",
        "Parent/Subsidiary": "Hierarchy lookup required",
    }
    for cat, cnt in sorted(cat_counts.items(), key=lambda x: -x[1]):
        diff = diff_map.get(cat, "?")
        lines2.append(f"| {cat} | {diff} | {cnt} | {strat.get(cat,'?')} |")

    p2.write_text("\n".join(lines2), encoding="utf-8")
    print(f"BENCHMARK_STRENGTH.md written.")

    # ── WRITE Phase 3: BLOCKER_CONTRIBUTION.md ───────────────────────────────
    p3 = Path("reports/BLOCKER_CONTRIBUTION.md")
    lines3 = []
    lines3.append("# Blocker Contribution Analysis\n")
    lines3.append(f"_V2 GT pairs evaluated: {n}_\n")
    lines3.append(f"_Candidate pairs in DB: {total_candidates}_\n")

    lines3.append("## Overall Blocking Recall\n")
    lines3.append(f"- GT pairs surviving blocking: **{len(survived)} / {n} ({len(survived)/n:.1%})**\n")

    lines3.append("## Recall Contribution Per Blocker\n")
    lines3.append("| Blocker | GT Pairs Captured | Recall Contribution |")
    lines3.append("|---|---|---|")
    for bl, cnt in sorted(blocker_tp.items(), key=lambda x: -x[1]):
        lines3.append(f"| {bl} | {cnt} | {cnt/n:.1%} |")
    if not blocker_tp:
        lines3.append("| (none) | 0 | 0% |")
    lines3.append("")

    lines3.append("## Per-Pair Blocking Detail\n")
    lines3.append("| # | EDGAR Name | GLEIF Name | Survived? | Blocker(s) | Category |")
    lines3.append("|---|---|---|---|---|---|")
    for i, c in enumerate(in_db_pairs, 1):
        sym = "YES" if c["in_candidates"] else "NO"
        bl_str = ", ".join(c["blockers"]) if c["blockers"] else "—"
        lines3.append(
            f"| {i} | {c['raw_a'][:35]} | {c['raw_b'][:35]} "
            f"| {sym} | {bl_str} | {c['category']} |"
        )
    lines3.append("")

    lines3.append("## Missed Pairs — Blocking Failure Detail\n")
    missed = [c for c in in_db_pairs if not c["in_candidates"]]
    for c in missed:
        lines3.append(f"### {c['raw_a']} ↔ {c['raw_b']}")
        lines3.append(f"- Norm A: `{c['norm_a']}`")
        lines3.append(f"- Norm B: `{c['norm_b']}`")
        lines3.append(f"- Jaccard 3-gram: {c['j3']} (LSH threshold=0.4)")
        lines3.append(f"- Jaro-Winkler: {c['jw']}")
        lines3.append(f"- Category: {c['category']}")
        lines3.append(f"- Why missed: {'J3 < 0.4, below LSH threshold' if c['j3'] < 0.4 else 'LSH collision failure'}")
        lines3.append("")

    p3.write_text("\n".join(lines3), encoding="utf-8")
    print(f"BLOCKER_CONTRIBUTION.md written.")

    # ── Console summary ───────────────────────────────────────────────────────
    print(f"\n{'='*55}")
    print("CHARACTERIZATION SUMMARY")
    print(f"{'='*55}")
    print(f"  V2 pairs evaluated : {n}")
    print(f"  Survived blocking  : {len(survived)} ({len(survived)/n:.1%})")
    print(f"\n  Difficulty:")
    print(f"    Easy   : {easy} ({easy/n:.1%})")
    print(f"    Medium : {medium} ({medium/n:.1%})")
    print(f"    Hard   : {hard} ({hard/n:.1%})")
    print(f"\n  Strength verdict: {strength_score}")
    print(f"\n  Categories:")
    for cat, cnt in sorted(cat_counts.items(), key=lambda x: -x[1]):
        print(f"    {cat:35s}: {cnt}")
    print(f"\n  Blocker recall contribution:")
    for bl, cnt in sorted(blocker_tp.items(), key=lambda x: -x[1]):
        print(f"    {bl:15s}: {cnt} GT pairs ({cnt/n:.1%})")
    if not blocker_tp:
        print("    (no GT pairs in current candidate set)")


if __name__ == "__main__":
    main()
