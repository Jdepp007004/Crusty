"""
tests/test_features.py — Tests for the feature engineering layer.

Verifies:
  - pair_features table is populated after feature computation.
  - All numeric similarity scores are in valid ranges.
  - Embedding similarities are within [-1, 1].
  - String feature utilities produce correct values.
"""

from __future__ import annotations

import pytest


class TestStringSimUtilities:
    """Unit tests for the string similarity utility functions."""

    def test_jaro_winkler_identical(self):
        from rapidfuzz import distance
        sim = distance.JaroWinkler.normalized_similarity("apple", "apple")
        assert sim == pytest.approx(1.0)

    def test_jaro_winkler_completely_different(self):
        from rapidfuzz import distance
        sim = distance.JaroWinkler.normalized_similarity("apple", "boeing")
        assert 0.0 <= sim <= 1.0

    def test_token_sort_ratio_identical(self):
        from rapidfuzz import fuzz
        ratio = fuzz.token_sort_ratio("apple inc", "apple inc") / 100.0
        assert ratio == pytest.approx(1.0)

    def test_token_set_ratio_reordered(self):
        """Token set ratio should handle word reordering."""
        from rapidfuzz import fuzz
        ratio = fuzz.token_set_ratio("inc apple", "apple inc") / 100.0
        assert ratio == pytest.approx(1.0)

    def test_all_scores_in_zero_one_range(self):
        from rapidfuzz import distance, fuzz
        test_pairs = [
            ("apple", "apple inc"),
            ("microsoft corporation", "microsoft"),
            ("abc", "xyz"),
            ("", "apple"),
        ]
        for a, b in test_pairs:
            jw = distance.JaroWinkler.normalized_similarity(a, b)
            tsr = fuzz.token_sort_ratio(a, b) / 100.0
            tsetr = fuzz.token_set_ratio(a, b) / 100.0
            assert 0.0 <= jw <= 1.0, f"JW out of range for ({a}, {b}): {jw}"
            assert 0.0 <= tsr <= 1.0, f"TSR out of range for ({a}, {b}): {tsr}"
            assert 0.0 <= tsetr <= 1.0, f"TSETR out of range for ({a}, {b}): {tsetr}"


class TestPairFeatures:
    """Integration tests for the pair_features DB table."""

    def test_pair_features_populated(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
        if count == 0:
            pytest.skip("Features not yet computed")
        assert count > 0

    def test_jaro_winkler_range(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
        if count == 0:
            pytest.skip("Features not yet computed")
        bad = conn.execute(
            """
            SELECT COUNT(*) FROM pair_features
            WHERE name_jaro_winkler < 0 OR name_jaro_winkler > 1
            """
        ).fetchone()[0]
        assert bad == 0, f"{bad} rows with name_jaro_winkler out of [0, 1]"

    def test_token_sort_ratio_range(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
        if count == 0:
            pytest.skip("Features not yet computed")
        bad = conn.execute(
            """
            SELECT COUNT(*) FROM pair_features
            WHERE name_token_sort_ratio < 0 OR name_token_sort_ratio > 1
            """
        ).fetchone()[0]
        assert bad == 0

    def test_token_set_ratio_range(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
        if count == 0:
            pytest.skip("Features not yet computed")
        bad = conn.execute(
            """
            SELECT COUNT(*) FROM pair_features
            WHERE name_token_set_ratio < 0 OR name_token_set_ratio > 1
            """
        ).fetchone()[0]
        assert bad == 0

    def test_embedding_sim_range(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute(
            "SELECT COUNT(*) FROM pair_features WHERE name_embedding_sim IS NOT NULL"
        ).fetchone()[0]
        if count == 0:
            pytest.skip("Embeddings not yet computed")
        bad = conn.execute(
            """
            SELECT COUNT(*) FROM pair_features
            WHERE name_embedding_sim IS NOT NULL
              AND (name_embedding_sim < -1 OR name_embedding_sim > 1)
            """
        ).fetchone()[0]
        assert bad == 0, f"{bad} embedding similarities out of [-1, 1]"

    def test_pair_features_count_matches_candidates(self):
        """pair_features should have at most as many rows as candidate_pairs."""
        from src.db import get_conn
        conn = get_conn()
        pf_count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
        cp_count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
        if pf_count == 0 or cp_count == 0:
            pytest.skip("No data yet")
        assert pf_count <= cp_count, (
            f"pair_features ({pf_count}) > candidate_pairs ({cp_count}) — impossible"
        )

    def test_no_duplicate_pairs_in_features(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
        if count == 0:
            pytest.skip("Features not yet computed")
        distinct = conn.execute(
            "SELECT COUNT(DISTINCT (record_id_a || '|' || record_id_b)) FROM pair_features"
        ).fetchone()[0]
        assert distinct == count, "Duplicate pairs found in pair_features"
