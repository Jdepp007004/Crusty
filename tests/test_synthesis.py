"""
tests/test_synthesis.py — Tests for the golden record synthesis layer.

Verifies:
  - golden_records table is populated after synthesis.
  - All golden records have non-null canonical names.
  - Golden record count <= total record count (many-to-one mapping).
  - Field trust merging logic produces correct results.
"""

from __future__ import annotations

import pytest


class TestMergeClusterLogic:
    """Unit tests for the _merge_cluster function logic."""

    def test_single_source_cluster_low_confidence(self):
        """A cluster with records from only one source should get 'low' confidence."""
        import pandas as pd
        from src.synthesis.golden_record import _merge_cluster

        group = pd.DataFrame([
            {
                "record_id": "edgar_001",
                "source": "edgar",
                "name_raw": "Apple Inc.",
                "name_normalized": "apple",
                "source_id": "001",
                "domain": None,
                "country": "US",
                "city": "Cupertino",
                "sic_code": "3571",
                "founded_year": 1976,
                "employee_count": 150000,
                "ticker": "AAPL",
                "description": None,
                "state": "CA",
            }
        ])
        result = _merge_cluster("cluster_001", group)
        assert result["confidence"] == "low"

    def test_multi_source_cluster_high_confidence(self):
        """A cluster with records from >1 source should get 'high' confidence."""
        import pandas as pd
        from src.synthesis.golden_record import _merge_cluster

        group = pd.DataFrame([
            {
                "record_id": "edgar_001",
                "source": "edgar",
                "name_raw": "Apple Inc.",
                "name_normalized": "apple",
                "source_id": "001",
                "domain": None,
                "country": "US",
                "city": None,
                "sic_code": "3571",
                "founded_year": None,
                "employee_count": None,
                "ticker": "AAPL",
                "description": None,
                "state": "CA",
            },
            {
                "record_id": "wikidata_Q312",
                "source": "wikidata",
                "name_raw": "Apple",
                "name_normalized": "apple",
                "source_id": "Q312",
                "domain": "apple.com",
                "country": "US",
                "city": None,
                "sic_code": None,
                "founded_year": 1976,
                "employee_count": 150000,
                "ticker": None,
                "description": "Technology company",
                "state": None,
            },
        ])
        result = _merge_cluster("cluster_001", group)
        assert result["confidence"] == "high"

    def test_trust_order_for_ticker(self):
        """EDGAR should win for ticker over Wikidata."""
        import pandas as pd
        from src.synthesis.golden_record import _merge_cluster

        group = pd.DataFrame([
            {
                "record_id": "edgar_001",
                "source": "edgar",
                "name_raw": "Apple Inc.",
                "name_normalized": "apple",
                "source_id": "001",
                "domain": None,
                "country": "US",
                "city": None,
                "sic_code": None,
                "founded_year": None,
                "employee_count": None,
                "ticker": "AAPL",
                "description": None,
                "state": None,
            },
            {
                "record_id": "wikidata_Q312",
                "source": "wikidata",
                "name_raw": "Apple",
                "name_normalized": "apple",
                "source_id": "Q312",
                "domain": "apple.com",
                "country": "US",
                "city": None,
                "sic_code": None,
                "founded_year": 1976,
                "employee_count": None,
                "ticker": "AAPL_WIKI",  # Different — Edgar should win
                "description": None,
                "state": None,
            },
        ])
        result = _merge_cluster("cluster_001", group)
        # EDGAR has higher trust for ticker
        assert result["ticker"] == "AAPL"

    def test_domain_from_wikidata_when_edgar_missing(self):
        """If EDGAR has no domain, Wikidata's domain should be used."""
        import pandas as pd
        from src.synthesis.golden_record import _merge_cluster

        group = pd.DataFrame([
            {
                "record_id": "edgar_001",
                "source": "edgar",
                "name_raw": "Apple Inc.",
                "name_normalized": "apple",
                "source_id": "001",
                "domain": None,
                "country": "US",
                "city": None,
                "sic_code": None,
                "founded_year": None,
                "employee_count": None,
                "ticker": None,
                "description": None,
                "state": None,
            },
            {
                "record_id": "wikidata_Q312",
                "source": "wikidata",
                "name_raw": "Apple",
                "name_normalized": "apple",
                "source_id": "Q312",
                "domain": "apple.com",
                "country": "US",
                "city": None,
                "sic_code": None,
                "founded_year": None,
                "employee_count": None,
                "ticker": None,
                "description": None,
                "state": None,
            },
        ])
        result = _merge_cluster("cluster_001", group)
        assert result["domain"] == "apple.com"


class TestGoldenRecordsTable:
    """Integration tests for the golden_records DB table."""

    def test_golden_records_populated(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM golden_records").fetchone()[0]
        if count == 0:
            pytest.skip("Synthesis not yet run")
        assert count > 0

    def test_golden_records_have_canonical_names(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM golden_records").fetchone()[0]
        if count == 0:
            pytest.skip("Synthesis not yet run")
        null_names = conn.execute(
            "SELECT COUNT(*) FROM golden_records "
            "WHERE name_canonical IS NULL OR name_canonical = ''"
        ).fetchone()[0]
        assert null_names == 0, f"{null_names} golden records have null/empty names"

    def test_golden_record_count_leq_records(self):
        from src.db import get_conn
        conn = get_conn()
        rec_count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        golden_count = conn.execute("SELECT COUNT(*) FROM golden_records").fetchone()[0]
        if golden_count == 0:
            pytest.skip("Synthesis not yet run")
        assert golden_count <= rec_count, (
            f"golden_records ({golden_count}) > records ({rec_count}) — impossible"
        )

    def test_confidence_values_valid(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM golden_records").fetchone()[0]
        if count == 0:
            pytest.skip("Synthesis not yet run")
        invalid = conn.execute(
            "SELECT COUNT(*) FROM golden_records "
            "WHERE confidence NOT IN ('high', 'low')"
        ).fetchone()[0]
        assert invalid == 0, f"{invalid} golden records have invalid confidence value"

    def test_source_record_ids_is_json(self):
        """source_record_ids should be valid JSON arrays."""
        import json
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM golden_records").fetchone()[0]
        if count == 0:
            pytest.skip("Synthesis not yet run")
        sample = conn.execute(
            "SELECT source_record_ids FROM golden_records LIMIT 10"
        ).fetchall()
        for (v,) in sample:
            try:
                parsed = json.loads(v)
                assert isinstance(parsed, list)
            except (json.JSONDecodeError, TypeError) as exc:
                pytest.fail(f"source_record_ids is not valid JSON: {v!r} — {exc}")
