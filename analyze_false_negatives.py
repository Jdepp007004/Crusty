#!/usr/bin/env python3
"""
analyze_false_negatives.py
For every V2 GT pair, determine:
  - Was it in candidate_pairs?
  - Is it in match_scores? If so, what probability?
  - Are the two records in the same cluster?
  - If not, what is the failure mode?
Run from crustdata-er root.
"""
from __future__ import annotations
import sys
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(".").resolve()))
from src.benchmark.ground_truth import get_ground_truth_pairs
from src.db import get_conn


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

def token_set_ratio(a, b):
    ta, tb = set(a.split()), set(b.split())
    intersection = ta & tb
    only_a = ta - tb
    only_b = tb - ta
    sorted_intersection = " ".join(sorted(intersection))
    sorted_only_a = " ".join(sorted(only_a))
    sorted_only_b = " ".join(sorted(only_b))
    s1 = (sorted_intersection + " " + sorted_only_a).strip()
    s2 = (sorted_intersection + " " + sorted_only_b).strip()
    return jaro_winkler(s1, s2)


def main():
    conn = get_conn()

    # ── Load all DB state ────────────────────────────────────────────────────
    rec_rows = conn.execute(
        "SELECT record_id, source, name_raw, name_normalized, ticker, domain, country FROM records"
    ).fetchall()
    rec_map = {r[0]: {
        "source": r[1], "name_raw": r[2], "name_normalized": r[3] or "",
        "ticker": r[4], "domain": r[5], "country": r[6]
    } for r in rec_rows}

    # candidate_pairs (current V2 blocking run)
    cp_rows = conn.execute(
        "SELECT record_id_a, record_id_b, blocker FROM candidate_pairs"
    ).fetchall()
    candidate_set = {}
    for a, b, bl in cp_rows:
        key = (a, b) if a < b else (b, a)
        candidate_set[key] = bl

    # match_scores (from last completed Splink run — may be from prior pipeline)
    ms_rows = conn.execute(
        "SELECT record_id_a, record_id_b, match_probability FROM match_scores"
    ).fetchall()
    match_scores = {}
    for a, b, p in ms_rows:
        key = (a, b) if a < b else (b, a)
        match_scores[key] = p

    # pair_features (from last feature-engineering run — may be from prior pipeline)
    pf_rows = conn.execute(
        "SELECT record_id_a, record_id_b, name_jaro_winkler, name_token_sort_ratio, "
        "name_token_set_ratio, name_embedding_sim, country_match, ticker_match "
        "FROM pair_features"
    ).fetchall()
    pair_features = {}
    for row in pf_rows:
        a, b = row[0], row[1]
        key = (a, b) if a < b else (b, a)
        pair_features[key] = {
            "name_jw": row[2], "name_tsr": row[3], "name_tset": row[4],
            "name_emb": row[5], "country_match": row[6], "ticker_match": row[7]
        }

    # clusters (from last clustering run)
    cl_rows = conn.execute("SELECT record_id, cluster_id FROM clusters").fetchall()
    cluster_map = {r[0]: r[1] for r in cl_rows}

    print(f"Records       : {len(rec_map)}")
    print(f"Candidates    : {len(candidate_set)}")
    print(f"Match scores  : {len(match_scores)}  (pipeline run: {'CURRENT' if len(match_scores) > 1000 else 'PRIOR/PARTIAL'})")
    print(f"Pair features : {len(pair_features)}  (pipeline run: {'CURRENT' if len(pair_features) > 10000 else 'PRIOR/PARTIAL'})")
    print(f"Clusters      : {len(cluster_map)}")

    # ── Analyse every V2 GT pair ─────────────────────────────────────────────
    gt_pairs = get_ground_truth_pairs()
    print(f"V2 GT pairs   : {len(gt_pairs)}\n")

    results = []
    for a, b, _ in gt_pairs:
        if a not in rec_map or b not in rec_map:
            results.append({"id_a": a, "id_b": b, "status": "NOT_IN_DB"})
            continue

        ra, rb = rec_map[a], rec_map[b]
        key = (a, b) if a < b else (b, a)

        in_cands      = key in candidate_set
        blocker       = candidate_set.get(key, None)
        match_prob    = match_scores.get(key, None)
        features      = pair_features.get(key, None)

        cl_a = cluster_map.get(a)
        cl_b = cluster_map.get(b)
        same_cluster  = (cl_a is not None and cl_b is not None and cl_a == cl_b)

        # Compute live similarities from name strings
        na, nb = ra["name_normalized"], rb["name_normalized"]
        live_jw  = round(jaro_winkler(na, nb), 4)
        live_tset = round(token_set_ratio(na, nb), 4)

        # Determine failure mode
        if same_cluster:
            failure = "TRUE_POSITIVE"
        elif not in_cands:
            failure = "BLOCKING_MISS"
        elif match_prob is not None and match_prob < 0.5:
            failure = "SPLINK_THRESHOLD"
        elif match_prob is None:
            # Pair is in candidates but no match score exists
            # This means Splink did not score it (pipeline was cancelled, or threshold=0 pruned it)
            failure = "SPLINK_NOT_SCORED"
        else:
            failure = "CLUSTERING_MISS"

        results.append({
            "id_a": a, "id_b": b,
            "name_a": ra["name_raw"],
            "name_b": rb["name_raw"],
            "norm_a": na,
            "norm_b": nb,
            "source_a": ra["source"],
            "source_b": rb["source"],
            "in_cands": in_cands,
            "blocker": blocker,
            "match_prob": match_prob,
            "features": features,
            "cl_a": cl_a,
            "cl_b": cl_b,
            "same_cluster": same_cluster,
            "live_jw": live_jw,
            "live_tset": live_tset,
            "failure": failure,
            "status": "OK",
        })

    # ── Tally ─────────────────────────────────────────────────────────────────
    ok = [r for r in results if r["status"] == "OK"]
    tps   = [r for r in ok if r["failure"] == "TRUE_POSITIVE"]
    fns   = [r for r in ok if r["failure"] != "TRUE_POSITIVE"]
    not_scored = [r for r in fns if r["failure"] == "SPLINK_NOT_SCORED"]
    splink_low = [r for r in fns if r["failure"] == "SPLINK_THRESHOLD"]
    blocked    = [r for r in fns if r["failure"] == "BLOCKING_MISS"]
    cluster_m  = [r for r in fns if r["failure"] == "CLUSTERING_MISS"]

    print(f"True Positives (same cluster) : {len(tps)}")
    print(f"False Negatives total         : {len(fns)}")
    print(f"  Blocking miss               : {len(blocked)}")
    print(f"  Splink not scored           : {len(not_scored)}")
    print(f"  Splink prob < 0.5           : {len(splink_low)}")
    print(f"  Clustering miss             : {len(cluster_m)}")

    # ── Write MATCHING_FAILURE_ANALYSIS.md ────────────────────────────────────
    out = Path("reports/MATCHING_FAILURE_ANALYSIS.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    lines.append("# Matching Failure Analysis — V2 Ground Truth\n")
    lines.append("_Live DuckDB query. No mocks._\n")

    lines.append("## Pipeline State Note\n")
    lines.append(f"- `match_scores` rows: {len(match_scores)} — {'from a prior small-subset run' if len(match_scores) < 1000 else 'current run'}")
    lines.append(f"- `pair_features` rows: {len(pair_features)} — {'from prior 10k run' if len(pair_features) < 20000 else 'current run'}")
    lines.append(f"- `clusters` rows: {len(cluster_map)} — from last completed pipeline run")
    lines.append(f"- `candidate_pairs` rows: {len(candidate_set)} — from current V2 blocking run")
    lines.append(f"\n> The pipeline was cancelled during feature engineering. Match scores and features are from a **prior pipeline run** (different candidate set). Cluster assignments are from the prior completed 100k pipeline run.\n")

    lines.append("## Summary\n")
    lines.append(f"| Status | Count |")
    lines.append(f"|---|---|")
    lines.append(f"| GT pairs total | {len(gt_pairs)} |")
    lines.append(f"| In DB | {len(ok)} |")
    lines.append(f"| **True Positives** | **{len(tps)}** |")
    lines.append(f"| **False Negatives** | **{len(fns)}** |")
    lines.append(f"| — Blocking miss | {len(blocked)} |")
    lines.append(f"| — Splink not scored (pipeline incomplete) | {len(not_scored)} |")
    lines.append(f"| — Splink prob < 0.5 | {len(splink_low)} |")
    lines.append(f"| — Clustering miss | {len(cluster_m)} |")
    lines.append("")

    lines.append("## Failure Mode Classification\n")
    lines.append("| Failure Mode | Count | Root Cause |")
    lines.append("|---|---|---|")
    lines.append(f"| Blocking miss | {len(blocked)} | LSH did not generate pair as candidate |")
    lines.append(f"| Splink not scored | {len(not_scored)} | Pair in candidates but pipeline cancelled before scoring |")
    lines.append(f"| Splink threshold | {len(splink_low)} | match_probability below cluster threshold |")
    lines.append(f"| Clustering miss | {len(cluster_m)} | Scored above threshold but not co-clustered |")
    lines.append("")

    lines.append("## True Positives (co-clustered)\n")
    lines.append("| # | Company A | Company B | Blocker | Match Prob | Cluster |")
    lines.append("|---|---|---|---|---|---|")
    for i, r in enumerate(tps, 1):
        mp = f"{r['match_prob']:.4f}" if r["match_prob"] is not None else "N/A"
        lines.append(f"| {i} | {r['name_a'][:35]} | {r['name_b'][:35]} | {r['blocker']} | {mp} | {str(r['cl_a'])[:20]} |")
    lines.append("")

    lines.append("## False Negatives — Full Detail\n")
    for i, r in enumerate(fns, 1):
        lines.append(f"### FN-{i:02d}: {r['name_a']} ↔ {r['name_b']}")
        lines.append(f"- **Source A**: {r['source_a']}  (`{r['id_a']}`)")
        lines.append(f"- **Source B**: {r['source_b']}  (`{r['id_b']}`)")
        lines.append(f"- **Norm A**: `{r['norm_a']}`")
        lines.append(f"- **Norm B**: `{r['norm_b']}`")
        lines.append(f"- **Live JW similarity**: {r['live_jw']}")
        lines.append(f"- **Live token-set similarity**: {r['live_tset']}")
        lines.append(f"- **In candidate pairs (V2 blocking)**: {'YES — ' + str(r['blocker']) if r['in_cands'] else 'NO'}")

        if r["match_prob"] is not None:
            lines.append(f"- **Splink match_probability**: {r['match_prob']:.6f}")
        else:
            lines.append(f"- **Splink match_probability**: NOT SCORED (pipeline incomplete)")

        if r["features"]:
            f = r["features"]
            lines.append(f"- **Features (prior run)**:")
            lines.append(f"  - name_jaro_winkler: {f['name_jw']}")
            lines.append(f"  - name_token_set_ratio: {f['name_tset']}")
            lines.append(f"  - name_embedding_sim: {f['name_emb']}")
            lines.append(f"  - country_match: {f['country_match']}")
            lines.append(f"  - ticker_match: {f['ticker_match']}")
        else:
            lines.append(f"- **Features**: NOT AVAILABLE (pair not in prior feature run)")

        lines.append(f"- **Cluster A**: `{r['cl_a']}`")
        lines.append(f"- **Cluster B**: `{r['cl_b']}`")
        lines.append(f"- **Same cluster**: {r['same_cluster']}")
        lines.append(f"- **Failure mode**: **{r['failure']}**")

        # Reason narrative
        if r["failure"] == "BLOCKING_MISS":
            lines.append(f"- **Reason**: LSH did not place this pair in candidates. JW={r['live_jw']} — "
                         f"{'pair should have been caught' if r['live_jw'] >= 0.9 else 'names too dissimilar for LSH at threshold=0.4'}.")
        elif r["failure"] == "SPLINK_NOT_SCORED":
            lines.append(f"- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline "
                         f"was cancelled during feature engineering before Splink could score it. "
                         f"Cannot determine match probability without completing the pipeline.")
        elif r["failure"] == "SPLINK_THRESHOLD":
            lines.append(f"- **Reason**: Splink assigned match_probability={r['match_prob']:.4f} which is "
                         f"below the clustering threshold. Feature signals were too weak.")
        elif r["failure"] == "CLUSTERING_MISS":
            lines.append(f"- **Reason**: Scored above threshold but Union-Find did not merge into same cluster. "
                         f"Likely an intermediate link in the cluster chain is missing.")
        lines.append("")

    lines.append("## Root Cause Summary\n")
    lines.append("The primary root cause of false negatives is **pipeline incompleteness**.\n")
    lines.append(f"- {len(not_scored)} of {len(fns)} FNs are `SPLINK_NOT_SCORED` — the pipeline was cancelled")
    lines.append(f"  during feature engineering before Splink scored the V2 candidate pairs.")
    lines.append(f"- The cluster assignments (from a prior run) do not reflect the V2 candidate pairs.")
    lines.append(f"- A complete pipeline run is required before failure modes can be definitively classified.\n")
    lines.append("**Actionable conclusion**: Run `python main.py pipeline --subset 100000` to completion,")
    lines.append("then re-run this script. At that point, failure modes will be attributable to")
    lines.append("Splink threshold, feature engineering gaps, or clustering — not pipeline state.")

    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nMATCHING_FAILURE_ANALYSIS.md written: {out.resolve()}")

    # Console detail for all FNs
    print(f"\n{'='*60}")
    print("FALSE NEGATIVE DETAIL")
    print(f"{'='*60}")
    for i, r in enumerate(fns, 1):
        print(f"\nFN-{i:02d}: {r['name_a']}")
        print(f"      <-> {r['name_b']}")
        print(f"  In candidates : {'YES (' + r['blocker'] + ')' if r['in_cands'] else 'NO'}")
        mp_str = f"{r['match_prob']:.6f}" if r['match_prob'] is not None else "NOT SCORED"
        print(f"  Match prob    : {mp_str}")
        print(f"  Cluster A     : {r['cl_a']}")
        print(f"  Cluster B     : {r['cl_b']}")
        print(f"  Same cluster  : {r['same_cluster']}")
        print(f"  Live JW       : {r['live_jw']}")
        print(f"  Failure       : {r['failure']}")


if __name__ == "__main__":
    main()
