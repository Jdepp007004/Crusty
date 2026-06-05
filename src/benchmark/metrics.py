"""
src/benchmark/metrics.py — Evaluation metrics for entity resolution quality.

Evaluates the system against Method 1 ground truth (known overlapping public
companies) and prints a formatted results table.

METRICS
-------
- Precision:        TP / (TP + FP)  — fraction of predicted matches that are correct
- Recall:           TP / (TP + FN)  — fraction of GT matches that were found
- F1 Score:         harmonic mean of precision and recall
- Pair Quality:     TP / total_candidate_pairs  — how informative blocking is
- Reduction Ratio:  1 - (candidates / total_possible)  — blocking efficiency

ALSO RUNS
---------
- Baseline 1: exact name match (case-insensitive, no normalization)
- Baseline 2: normalized name exact match
"""

from __future__ import annotations

import logging
import time
from typing import Optional

from src.benchmark.ground_truth import get_ground_truth_pairs
from src.db import get_conn

logger = logging.getLogger(__name__)


def run_benchmark() -> dict:
    """
    Evaluate the entity resolution pipeline against the ground-truth dataset.

    Computes precision, recall, F1, pair quality, and blocking reduction ratio.
    Prints a formatted results table and returns all metrics as a dict.

    Returns:
        A dict containing:
          - ``tp``, ``fp``, ``fn``
          - ``precision``, ``recall``, ``f1``
          - ``pair_quality``, ``reduction_ratio``
          - ``total_records``, ``candidate_pairs``
          - ``gt_pairs_evaluated``, ``gt_pairs_in_candidates``
    """
    start = time.time()
    conn = get_conn()
    gt_pairs = get_ground_truth_pairs()

    logger.info("Benchmark: loading cluster assignments")
    clusters = conn.execute("SELECT record_id, cluster_id FROM clusters").fetchall()
    record_to_cluster: dict[str, str] = {rid: cid for rid, cid in clusters}

    # Records actually present in our dataset
    all_rids: set[str] = {
        r[0] for r in conn.execute("SELECT record_id FROM records").fetchall()
    }

    # Build a set of canonical GT positive pairs (for O(1) lookup)
    gt_match_pairs: set[tuple[str, str]] = set()
    for a, b, _ in gt_pairs:
        gt_match_pairs.add((a, b) if a < b else (b, a))

    # Evaluate TP and FN
    tp: int = 0
    fn: int = 0
    for a, b, is_match in gt_pairs:
        if a not in all_rids or b not in all_rids:
            continue  # Skip pairs where one or both records are not in our data
        ca = record_to_cluster.get(a)
        cb = record_to_cluster.get(b)
        predicted_match = ca is not None and cb is not None and ca == cb
        if is_match and predicted_match:
            tp += 1
        elif is_match and not predicted_match:
            fn += 1

    # Count FP: pairs in the same cluster that are NOT in the ground truth
    fp: int = 0
    cluster_members: dict[str, list[str]] = {}
    for rid, cid in conn.execute(
        "SELECT record_id, cluster_id FROM clusters"
    ).fetchall():
        cluster_members.setdefault(cid, []).append(rid)

    for cid, members in cluster_members.items():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                key = (members[i], members[j]) if members[i] < members[j] else (members[j], members[i])
                if key not in gt_match_pairs:
                    fp += 1

    # Blocking metrics
    total_records: int = len(all_rids)
    total_possible: int = total_records * (total_records - 1) // 2
    candidate_count: int = conn.execute(
        "SELECT COUNT(*) FROM candidate_pairs"
    ).fetchone()[0]
    reduction_ratio: float = (
        1.0 - (candidate_count / total_possible) if total_possible > 0 else 0.0
    )

    # Count how many GT pairs made it into the candidate set
    gt_in_candidates: int = 0
    for a, b, _ in gt_pairs:
        if a not in all_rids or b not in all_rids:
            continue
        ka, kb = (a, b) if a < b else (b, a)
        pair_exists = conn.execute(
            """
            SELECT COUNT(*) FROM candidate_pairs
            WHERE (record_id_a = ? AND record_id_b = ?)
               OR (record_id_a = ? AND record_id_b = ?)
            """,
            [ka, kb, kb, ka],
        ).fetchone()[0]
        if pair_exists > 0:
            gt_in_candidates += 1

    precision: float = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall: float = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1: float = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )
    pair_quality: float = tp / candidate_count if candidate_count > 0 else 0.0

    results = {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "pair_quality": round(pair_quality, 6),
        "reduction_ratio": round(reduction_ratio, 6),
        "total_records": total_records,
        "candidate_pairs": candidate_count,
        "gt_pairs_evaluated": tp + fn,
        "gt_pairs_in_candidates": gt_in_candidates,
    }

    _print_results(results)

    elapsed = time.time() - start
    logger.info("Benchmark: completed in %.1fs", elapsed)
    return results


def _print_results(r: dict) -> None:
    """
    Print a formatted benchmark results table to stdout.

    Args:
        r: The results dict from :func:`run_benchmark`.
    """
    print("\n" + "=" * 60)
    print("BENCHMARK RESULTS — Method 1 (Known Public Companies)")
    print("=" * 60)
    print(f"  Total records in system:     {r['total_records']:>10,}")
    print(f"  GT pairs evaluated:          {r['gt_pairs_evaluated']:>10,}")
    print(f"  GT pairs in candidates:      {r['gt_pairs_in_candidates']:>10,}")
    print(f"  Candidate pairs (blocking):  {r['candidate_pairs']:>10,}")
    print(f"  Reduction ratio:             {r['reduction_ratio']:>10.4%}")
    print("-" * 60)
    print(f"  True Positives:              {r['tp']:>10,}")
    print(f"  False Positives:             {r['fp']:>10,}")
    print(f"  False Negatives:             {r['fn']:>10,}")
    print("-" * 60)
    print(f"  Precision:                   {r['precision']:>10.4f}")
    print(f"  Recall:                      {r['recall']:>10.4f}")
    print(f"  F1 Score:                    {r['f1']:>10.4f}")
    print(f"  Pair Quality:                {r['pair_quality']:>10.6f}")
    print("=" * 60)


def compare_with_baselines() -> None:
    """
    Compute precision, recall, and F1 for two naive baseline methods.

    Baseline 1: Exact match on raw company name (case-insensitive).
    Baseline 2: Exact match on normalized company name.

    Prints results to stdout for comparison with the full pipeline metrics.
    """
    conn = get_conn()
    gt_pairs = get_ground_truth_pairs()
    all_rids: set[str] = {
        r[0] for r in conn.execute("SELECT record_id FROM records").fetchall()
    }

    gt_match_keys: set[tuple[str, str]] = set()
    for a, b, _ in gt_pairs:
        gt_match_keys.add((a, b) if a < b else (b, a))

    for baseline_name, match_fn in [
        ("Exact name match (raw)", _exact_raw_match),
        ("Exact name match (normalized)", _exact_norm_match),
    ]:
        tp = fp = fn = 0
        predicted_pairs = match_fn(conn)
        predicted_keys: set[tuple[str, str]] = set()
        for a, b in predicted_pairs:
            key = (a, b) if a < b else (b, a)
            predicted_keys.add(key)
            if key in gt_match_keys:
                tp += 1
            else:
                fp += 1
        for a, b, _ in gt_pairs:
            if a not in all_rids or b not in all_rids:
                continue
            key = (a, b) if a < b else (b, a)
            if key not in predicted_keys:
                fn += 1

        prec = tp / (tp + fp) if tp + fp > 0 else 0.0
        rec = tp / (tp + fn) if tp + fn > 0 else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec > 0 else 0.0
        print(f"\nBaseline: {baseline_name}")
        print(f"  Precision={prec:.4f}  Recall={rec:.4f}  F1={f1:.4f}")


def _exact_raw_match(conn) -> list[tuple[str, str]]:
    """
    Return all cross-source record pairs with identical raw names (case-insensitive).

    Args:
        conn: Open DuckDB connection.

    Returns:
        List of (record_id_a, record_id_b) tuples.
    """
    return conn.execute(
        """
        SELECT a.record_id, b.record_id
        FROM records a JOIN records b
          ON LOWER(a.name_raw) = LOWER(b.name_raw)
          AND a.source != b.source
          AND a.record_id < b.record_id
        """
    ).fetchall()


def _exact_norm_match(conn) -> list[tuple[str, str]]:
    """
    Return all cross-source record pairs with identical normalized names.

    Args:
        conn: Open DuckDB connection.

    Returns:
        List of (record_id_a, record_id_b) tuples.
    """
    return conn.execute(
        """
        SELECT a.record_id, b.record_id
        FROM records a JOIN records b
          ON a.name_normalized = b.name_normalized
          AND a.name_normalized != ''
          AND a.source != b.source
          AND a.record_id < b.record_id
        """
    ).fetchall()
