"""
tests/test_matching.py — Tests for the Splink probabilistic matching layer.

Verifies:
  - match_scores table is populated after matching.
  - All match probabilities are in [0, 1].
  - Apple Inc. (EDGAR ↔ GLEIF) has a high match score.
"""

from __future__ import annotations

import pytest


class TestMatchScores:
    def test_match_scores_populated(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
        if count == 0:
            pytest.skip("Matching not yet run")
        assert count > 0

    def test_match_probabilities_valid_range(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
        if count == 0:
            pytest.skip("Matching not yet run")
        bad = conn.execute(
            """
            SELECT COUNT(*) FROM match_scores
            WHERE match_probability < 0 OR match_probability > 1
            """
        ).fetchone()[0]
        assert bad == 0, f"{bad} match probabilities outside [0, 1]"

    def test_no_null_match_probabilities(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
        if count == 0:
            pytest.skip("Matching not yet run")
        nulls = conn.execute(
            "SELECT COUNT(*) FROM match_scores WHERE match_probability IS NULL"
        ).fetchone()[0]
        assert nulls == 0

    def test_apple_has_high_match_score(self):
        """Apple Inc. EDGAR ↔ GLEIF should have a match probability >= 0.7."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
        if count == 0:
            pytest.skip("Matching not yet run")

        apple_e = "edgar_320193"
        apple_g = "gleif_2594003MKWDXIUD5Y774"

        e_exists = conn.execute(
            "SELECT COUNT(*) FROM records WHERE record_id = ?", [apple_e]
        ).fetchone()[0]
        g_exists = conn.execute(
            "SELECT COUNT(*) FROM records WHERE record_id = ?", [apple_g]
        ).fetchone()[0]

        if not (e_exists and g_exists):
            pytest.skip("Apple records not in DB")

        result = conn.execute(
            """
            SELECT match_probability FROM match_scores
            WHERE (record_id_a = ? AND record_id_b = ?)
               OR (record_id_a = ? AND record_id_b = ?)
            """,
            [apple_e, apple_g, apple_g, apple_e],
        ).fetchone()

        if result is None:
            pytest.skip("Apple EDGAR↔GLEIF pair not scored (may not be in candidates)")
        assert result[0] >= 0.7, f"Apple match score too low: {result[0]:.4f}"

    def test_no_self_scores(self):
        """No record should have a match score against itself."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
        if count == 0:
            pytest.skip("Matching not yet run")
        self_scores = conn.execute(
            "SELECT COUNT(*) FROM match_scores WHERE record_id_a = record_id_b"
        ).fetchone()[0]
        assert self_scores == 0

    def test_canonical_ordering_in_match_scores(self):
        """record_id_a should be lexicographically <= record_id_b."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
        if count == 0:
            pytest.skip("Matching not yet run")
        out_of_order = conn.execute(
            "SELECT COUNT(*) FROM match_scores WHERE record_id_a > record_id_b"
        ).fetchone()[0]
        assert out_of_order == 0, f"{out_of_order} match scores with non-canonical ordering"
