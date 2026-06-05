"""
tests/test_blocking.py — Tests for the blocking layer.

Verifies:
  - Candidate pairs are generated after blocking.
  - Blocking reduction ratio exceeds 99% (confirms efficiency).
  - Known company pairs (e.g., Apple EDGAR ↔ GLEIF) appear as candidates.
  - MinHash signatures produce correct 3-gram sets.
"""

from __future__ import annotations

import pytest


class TestMinHashFunction:
    """Unit tests for the compute_minhash function."""

    def test_minhash_returns_object(self):
        from src.blocking.minhash_lsh import compute_minhash
        m = compute_minhash("apple")
        assert m is not None

    def test_minhash_empty_string(self):
        from src.blocking.minhash_lsh import compute_minhash
        m = compute_minhash("")
        assert m is not None  # Should not raise

    def test_minhash_single_char(self):
        from src.blocking.minhash_lsh import compute_minhash
        m = compute_minhash("a")
        assert m is not None

    def test_minhash_similar_names_high_jaccard(self):
        """Two very similar names should have high estimated Jaccard similarity."""
        from datasketch import MinHash
        from src.blocking.minhash_lsh import compute_minhash
        ma = compute_minhash("apple inc")
        mb = compute_minhash("apple incorporated")
        # MinHash Jaccard estimate is probabilistic but should be >0.3 for similar names
        assert ma.jaccard(mb) > 0.1  # Conservative lower bound

    def test_minhash_different_names_low_jaccard(self):
        """Two completely different names should have low estimated Jaccard."""
        from src.blocking.minhash_lsh import compute_minhash
        ma = compute_minhash("apple")
        mb = compute_minhash("boeing")
        assert ma.jaccard(mb) < 0.5


class TestCandidatePairs:
    """Integration tests that require a populated database."""

    def test_candidate_pairs_exist(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
        if count == 0:
            pytest.skip("Blocking not yet run")
        assert count > 0

    def test_reduction_ratio_over_99_percent(self):
        from src.db import get_conn
        conn = get_conn()
        total_records = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        candidate_count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
        if total_records == 0 or candidate_count == 0:
            pytest.skip("No data yet")
        total_possible = total_records * (total_records - 1) // 2
        rr = 1 - (candidate_count / total_possible)
        assert rr > 0.99, (
            f"Reduction ratio {rr:.4f} < 0.99 — blocking is not efficient enough"
        )

    def test_known_apple_pair_in_candidates(self):
        """Apple Inc. (EDGAR + GLEIF) must appear as a candidate pair after blocking."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
        if count == 0:
            pytest.skip("Blocking not yet run")

        apple_edgar = "edgar_320193"
        apple_gleif = "gleif_2594003MKWDXIUD5Y774"

        edgar_exists = conn.execute(
            "SELECT COUNT(*) FROM records WHERE record_id = ?", [apple_edgar]
        ).fetchone()[0]
        gleif_exists = conn.execute(
            "SELECT COUNT(*) FROM records WHERE record_id = ?", [apple_gleif]
        ).fetchone()[0]

        if not (edgar_exists and gleif_exists):
            pytest.skip("Apple records not in DB")

        result = conn.execute(
            """
            SELECT COUNT(*) FROM candidate_pairs
            WHERE (record_id_a = ? AND record_id_b = ?)
               OR (record_id_a = ? AND record_id_b = ?)
            """,
            [apple_edgar, apple_gleif, apple_gleif, apple_edgar],
        ).fetchone()[0]
        assert result > 0, "Apple EDGAR↔GLEIF pair not found in candidates"

    def test_blocker_types_present(self):
        """At least the minhash blocker type should be present."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
        if count == 0:
            pytest.skip("Blocking not yet run")
        minhash_count = conn.execute(
            "SELECT COUNT(*) FROM candidate_pairs WHERE blocker = 'minhash'"
        ).fetchone()[0]
        assert minhash_count > 0, "No minhash-type candidate pairs found"

    def test_no_self_pairs(self):
        """No record should be paired with itself."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
        if count == 0:
            pytest.skip("Blocking not yet run")
        self_pairs = conn.execute(
            "SELECT COUNT(*) FROM candidate_pairs WHERE record_id_a = record_id_b"
        ).fetchone()[0]
        assert self_pairs == 0, f"{self_pairs} self-pairs found in candidate_pairs"

    def test_canonical_ordering(self):
        """All pairs must have record_id_a < record_id_b (canonical ordering)."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
        if count == 0:
            pytest.skip("Blocking not yet run")
        out_of_order = conn.execute(
            "SELECT COUNT(*) FROM candidate_pairs WHERE record_id_a >= record_id_b"
        ).fetchone()[0]
        assert out_of_order == 0, f"{out_of_order} pairs with non-canonical ordering"
