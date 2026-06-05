"""
tests/test_benchmark.py — Tests for the benchmarking module.

Verifies:
  - Benchmark runs without error when pipeline has been executed.
  - Metrics dict contains all required keys.
  - Precision, recall, and reduction ratio meet minimum thresholds.
  - Ground truth utility function produces valid pairs.
"""

from __future__ import annotations

import pytest


class TestGroundTruth:
    """Unit tests for the ground_truth module (no DB required)."""

    def test_get_ground_truth_pairs_returns_list(self):
        from src.benchmark.ground_truth import get_ground_truth_pairs
        pairs = get_ground_truth_pairs()
        assert isinstance(pairs, list)
        assert len(pairs) > 0

    def test_all_pairs_are_tuples_of_three(self):
        from src.benchmark.ground_truth import get_ground_truth_pairs
        pairs = get_ground_truth_pairs()
        for item in pairs:
            assert len(item) == 3, f"Expected 3-tuple, got {len(item)}-tuple"

    def test_all_pairs_are_positive_matches(self):
        from src.benchmark.ground_truth import get_ground_truth_pairs
        pairs = get_ground_truth_pairs()
        for a, b, label in pairs:
            assert label is True, f"Non-positive pair found: ({a}, {b}, {label})"

    def test_no_duplicate_pairs(self):
        from src.benchmark.ground_truth import get_ground_truth_pairs
        pairs = get_ground_truth_pairs()
        keys = [(a, b) for a, b, _ in pairs]
        assert len(keys) == len(set(keys)), "Duplicate pairs in ground truth"

    def test_canonical_ordering(self):
        """record_id_a should be < record_id_b in all pairs."""
        from src.benchmark.ground_truth import get_ground_truth_pairs
        pairs = get_ground_truth_pairs()
        for a, b, _ in pairs:
            assert a < b, f"Non-canonical ordering: {a} >= {b}"

    def test_edgar_ids_prefixed_correctly(self):
        from src.benchmark.ground_truth import get_ground_truth_pairs
        pairs = get_ground_truth_pairs()
        edgar_ids = [p for a, b, _ in pairs for p in (a, b) if p.startswith("edgar_")]
        assert len(edgar_ids) > 0

    def test_gleif_ids_prefixed_correctly(self):
        from src.benchmark.ground_truth import get_ground_truth_pairs
        pairs = get_ground_truth_pairs()
        gleif_ids = [p for a, b, _ in pairs for p in (a, b) if p.startswith("gleif_")]
        assert len(gleif_ids) > 0

    def test_wikidata_ids_prefixed_correctly(self):
        from src.benchmark.ground_truth import get_ground_truth_pairs
        pairs = get_ground_truth_pairs()
        wiki_ids = [p for a, b, _ in pairs for p in (a, b) if p.startswith("wikidata_")]
        assert len(wiki_ids) > 0

    def test_apple_is_in_ground_truth(self):
        from src.benchmark.ground_truth import get_ground_truth_pairs
        pairs = get_ground_truth_pairs()
        all_ids = {p for a, b, _ in pairs for p in (a, b)}
        assert "edgar_320193" in all_ids, "Apple EDGAR CIK not in ground truth"
        assert "gleif_2594003MKWDXIUD5Y774" in all_ids, "Apple GLEIF LEI not in ground truth"


class TestBenchmarkMetrics:
    """Integration tests that require a completed pipeline run."""

    def test_benchmark_runs_and_returns_dict(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if count == 0:
            pytest.skip("Pipeline not yet run")
        from src.benchmark.metrics import run_benchmark
        results = run_benchmark()
        assert isinstance(results, dict)

    def test_benchmark_has_required_keys(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if count == 0:
            pytest.skip("Pipeline not yet run")
        from src.benchmark.metrics import run_benchmark
        results = run_benchmark()
        required_keys = [
            "precision", "recall", "f1", "pair_quality", "reduction_ratio",
            "tp", "fp", "fn", "total_records", "candidate_pairs",
        ]
        for key in required_keys:
            assert key in results, f"Missing key in benchmark results: {key}"

    def test_precision_above_minimum(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if count == 0:
            pytest.skip("Pipeline not yet run")
        from src.benchmark.metrics import run_benchmark
        results = run_benchmark()
        assert results["precision"] >= 0.80, (
            f"Precision {results['precision']:.4f} < 0.80 minimum"
        )

    def test_recall_above_minimum(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if count == 0:
            pytest.skip("Pipeline not yet run")
        from src.benchmark.metrics import run_benchmark
        results = run_benchmark()
        assert results["recall"] >= 0.60, (
            f"Recall {results['recall']:.4f} < 0.60 minimum"
        )

    def test_reduction_ratio_meaningful(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
        if count == 0:
            pytest.skip("Blocking not yet run")
        from src.benchmark.metrics import run_benchmark
        results = run_benchmark()
        assert results["reduction_ratio"] >= 0.99, (
            f"Reduction ratio {results['reduction_ratio']:.4f} < 0.99"
        )

    def test_metrics_in_valid_ranges(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if count == 0:
            pytest.skip("Pipeline not yet run")
        from src.benchmark.metrics import run_benchmark
        results = run_benchmark()
        assert 0.0 <= results["precision"] <= 1.0
        assert 0.0 <= results["recall"] <= 1.0
        assert 0.0 <= results["f1"] <= 1.0
        assert 0.0 <= results["reduction_ratio"] <= 1.0
        assert results["tp"] >= 0
        assert results["fp"] >= 0
        assert results["fn"] >= 0
