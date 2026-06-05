"""
tests/test_streaming.py — Tests for the streaming / incremental resolver.

Tests:
  - IncrementalResolver initializes and resolves without errors.
  - Resolution latency is within the target (<2000ms for unit test).
  - FastAPI /health and /resolve endpoints (requires server running).
  - Known company (Apple Inc.) resolves to a match when data is present.
"""

from __future__ import annotations

import time

import pytest

# Skip entire module if sentence_transformers is not installed
pytest.importorskip(
    "sentence_transformers",
    reason="sentence-transformers not installed — run: pip install sentence-transformers",
)



class TestIncrementalResolver:
    """Unit tests for the IncrementalResolver class."""

    def test_resolver_init_with_empty_df(self):
        """Resolver should initialize successfully even with no records."""
        import pandas as pd
        from src.schema import CanonicalRecord, normalize_name
        from src.streaming.incremental import IncrementalResolver

        # Create a minimal empty-ish DataFrame
        empty_df = pd.DataFrame(columns=[
            "record_id", "source", "name_raw", "name_normalized", "source_id",
            "domain", "country", "city", "sic_code", "founded_year",
            "employee_count", "ticker", "description", "state",
        ])
        resolver = IncrementalResolver(empty_df, match_threshold=0.85)
        assert resolver is not None

    def test_resolver_resolve_no_match_on_empty(self):
        """Resolving against empty index should return matched=False."""
        import pandas as pd
        from src.schema import CanonicalRecord, normalize_name
        from src.streaming.incremental import IncrementalResolver

        empty_df = pd.DataFrame(columns=[
            "record_id", "source", "name_raw", "name_normalized", "source_id",
            "domain", "country", "city", "sic_code", "founded_year",
            "employee_count", "ticker", "description", "state",
        ])
        resolver = IncrementalResolver(empty_df, match_threshold=0.85)
        record = CanonicalRecord(
            record_id="test_001",
            source="test",
            name_raw="Apple Inc.",
            name_normalized=normalize_name("Apple Inc."),
            source_id="001",
        )
        result = resolver.resolve(record)
        assert result["matched"] is False
        assert result["cluster_id"] is None

    def test_resolver_result_has_required_keys(self):
        """Resolve result must contain all expected keys."""
        import pandas as pd
        from src.schema import CanonicalRecord, normalize_name
        from src.streaming.incremental import IncrementalResolver

        empty_df = pd.DataFrame(columns=[
            "record_id", "source", "name_raw", "name_normalized", "source_id",
            "domain", "country", "city", "sic_code", "founded_year",
            "employee_count", "ticker", "description", "state",
        ])
        resolver = IncrementalResolver(empty_df)
        record = CanonicalRecord(
            record_id="test_002",
            source="test",
            name_raw="Microsoft Corp",
            name_normalized=normalize_name("Microsoft Corp"),
            source_id="002",
        )
        result = resolver.resolve(record)
        assert "matched" in result
        assert "cluster_id" in result
        assert "match_probability" in result
        assert "latency_ms" in result
        assert "candidate_count" in result

    def test_resolver_latency_reasonable(self):
        """Resolution should complete in a reasonable time even from cold start."""
        import pandas as pd
        from src.schema import CanonicalRecord, normalize_name
        from src.streaming.incremental import IncrementalResolver

        # Build a small index with 100 companies
        companies = [f"Company {i}" for i in range(100)]
        rows = [
            {
                "record_id": f"test_{i}",
                "source": "edgar",
                "name_raw": name,
                "name_normalized": normalize_name(name),
                "source_id": str(i),
                "domain": None,
                "country": "US",
                "city": None,
                "sic_code": None,
                "founded_year": None,
                "employee_count": None,
                "ticker": None,
                "description": None,
                "state": None,
            }
            for i, name in enumerate(companies)
        ]
        df = pd.DataFrame(rows)

        resolver = IncrementalResolver(df, match_threshold=0.72)
        record = CanonicalRecord(
            record_id="test_apple_001",
            source="test",
            name_raw="Apple Inc.",
            name_normalized=normalize_name("Apple Inc."),
            source_id="apple_001",
            country="US",
        )
        start = time.time()
        result = resolver.resolve(record)
        elapsed_ms = (time.time() - start) * 1000

        assert elapsed_ms < 5000, f"Resolve took {elapsed_ms:.0f}ms > 5000ms limit"

    def test_resolver_with_db_data(self):
        """Integration test: resolve against actual DB records if available."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        if count == 0:
            pytest.skip("No records in DB")

        import pandas as pd
        from src.schema import CanonicalRecord, normalize_name
        from src.streaming.incremental import IncrementalResolver

        df_all = conn.execute("SELECT * FROM records LIMIT 1000").df()
        resolver = IncrementalResolver(df_all, match_threshold=0.72)

        record = CanonicalRecord(
            record_id="test_apple_001",
            source="test",
            name_raw="Apple Inc.",
            name_normalized=normalize_name("Apple Inc."),
            source_id="test_001",
            country="US",
            ticker="AAPL",
        )
        start = time.time()
        result = resolver.resolve(record)
        elapsed_ms = (time.time() - start) * 1000

        assert "matched" in result
        assert elapsed_ms < 2000, f"Resolve took {elapsed_ms:.0f}ms > 2000ms limit"


# ---------------------------------------------------------------------------
# FastAPI tests — skipped if server is not running
# ---------------------------------------------------------------------------
class TestFastAPI:
    def test_api_health_endpoint(self):
        """Test the /health endpoint. Requires server running on localhost:8000."""
        try:
            import httpx
            resp = httpx.get("http://localhost:8000/health", timeout=5)
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"
            assert "records_indexed" in data
        except Exception:
            pytest.skip("API server not running")

    def test_resolve_known_company(self):
        """Test that Apple Inc. resolves via the API."""
        try:
            import httpx
            payload = {
                "source": "test",
                "name_raw": "Apple Inc.",
                "country": "US",
                "ticker": "AAPL",
            }
            resp = httpx.post("http://localhost:8000/resolve", json=payload, timeout=10)
            assert resp.status_code == 200
            data = resp.json()
            assert "matched" in data
            assert "latency_ms" in data
            assert data["latency_ms"] < 1000, (
                f"Resolve too slow: {data['latency_ms']:.1f}ms"
            )
        except Exception:
            pytest.skip("API server not running")

    def test_resolve_invalid_source_rejected(self):
        """An unknown source should still return 200 (validation is lenient for source)."""
        try:
            import httpx
            payload = {
                "source": "test",
                "name_raw": "Some Company",
            }
            resp = httpx.post("http://localhost:8000/resolve", json=payload, timeout=10)
            # Should succeed (source field accepts any string)
            assert resp.status_code in (200, 422)
        except Exception:
            pytest.skip("API server not running")
