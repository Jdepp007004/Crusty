"""
tests/test_ingest.py — Integration tests for ingestion outputs.

Tests verify the schema and data quality of parquet files produced by each
ingestion module. Tests are skipped if data files are not yet present (first
run before ingestion).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest


REQUIRED_COLUMNS = [
    "record_id",
    "source",
    "name_raw",
    "name_normalized",
    "source_id",
    "domain",
    "country",
    "city",
    "sic_code",
    "founded_year",
    "employee_count",
    "ticker",
    "description",
    "state",
]


def _load_parquet_or_skip(path: Path) -> pd.DataFrame:
    """Load a parquet file or skip the test if it doesn't exist."""
    if not path.exists():
        pytest.skip(f"Data not yet ingested: {path}")
    return pd.read_parquet(path)


# ---------------------------------------------------------------------------
# EDGAR tests
# ---------------------------------------------------------------------------
class TestEdgarIngest:
    def test_output_exists(self):
        p = Path("data/processed/edgar.parquet")
        if not p.exists():
            pytest.skip("edgar.parquet not found — run: python main.py ingest edgar")

    def test_required_columns_present(self):
        df = _load_parquet_or_skip(Path("data/processed/edgar.parquet"))
        for col in REQUIRED_COLUMNS:
            assert col in df.columns, f"Missing column: {col}"

    def test_source_column_correct(self):
        df = _load_parquet_or_skip(Path("data/processed/edgar.parquet"))
        assert (df["source"] == "edgar").all(), "Not all rows have source='edgar'"

    def test_record_ids_prefixed(self):
        df = _load_parquet_or_skip(Path("data/processed/edgar.parquet"))
        assert df["record_id"].str.startswith("edgar_").all()

    def test_minimum_record_count(self):
        df = _load_parquet_or_skip(Path("data/processed/edgar.parquet"))
        assert len(df) > 1000, f"Expected >1000 EDGAR records, got {len(df)}"

    def test_no_null_record_ids(self):
        df = _load_parquet_or_skip(Path("data/processed/edgar.parquet"))
        assert df["record_id"].notna().all()

    def test_record_ids_unique(self):
        df = _load_parquet_or_skip(Path("data/processed/edgar.parquet"))
        assert df["record_id"].is_unique, "Duplicate record_ids in edgar.parquet"

    def test_no_null_name_raw(self):
        df = _load_parquet_or_skip(Path("data/processed/edgar.parquet"))
        assert df["name_raw"].notna().all()

    def test_no_null_name_normalized(self):
        df = _load_parquet_or_skip(Path("data/processed/edgar.parquet"))
        assert df["name_normalized"].notna().all()

    def test_country_is_us(self):
        df = _load_parquet_or_skip(Path("data/processed/edgar.parquet"))
        non_us = df[df["country"] != "US"]
        assert len(non_us) == 0, f"{len(non_us)} non-US records in EDGAR data"


# ---------------------------------------------------------------------------
# GLEIF tests
# ---------------------------------------------------------------------------
class TestGleifIngest:
    def _find_gleif_parquet(self) -> Path:
        """Return GLEIF parquet path (full or US-only)."""
        for p in [
            Path("data/processed/gleif.parquet"),
            Path("data/processed/gleif_us.parquet"),
        ]:
            if p.exists():
                return p
        pytest.skip("GLEIF data not yet ingested")

    def test_required_columns_present(self):
        df = pd.read_parquet(self._find_gleif_parquet())
        for col in REQUIRED_COLUMNS:
            assert col in df.columns, f"Missing column: {col}"

    def test_source_column_correct(self):
        df = pd.read_parquet(self._find_gleif_parquet())
        assert (df["source"] == "gleif").all()

    def test_record_ids_prefixed(self):
        df = pd.read_parquet(self._find_gleif_parquet())
        assert df["record_id"].str.startswith("gleif_").all()

    def test_minimum_record_count(self):
        df = pd.read_parquet(self._find_gleif_parquet())
        assert len(df) > 100, f"Expected >100 GLEIF records, got {len(df)}"

    def test_no_null_record_ids(self):
        df = pd.read_parquet(self._find_gleif_parquet())
        assert df["record_id"].notna().all()

    def test_record_ids_unique(self):
        df = pd.read_parquet(self._find_gleif_parquet())
        assert df["record_id"].is_unique


# ---------------------------------------------------------------------------
# Wikidata tests
# ---------------------------------------------------------------------------
class TestWikidataIngest:
    def test_required_columns_present(self):
        df = _load_parquet_or_skip(Path("data/processed/wikidata.parquet"))
        for col in REQUIRED_COLUMNS:
            assert col in df.columns, f"Missing column: {col}"

    def test_source_column_correct(self):
        df = _load_parquet_or_skip(Path("data/processed/wikidata.parquet"))
        assert (df["source"] == "wikidata").all()

    def test_record_ids_prefixed(self):
        df = _load_parquet_or_skip(Path("data/processed/wikidata.parquet"))
        assert df["record_id"].str.startswith("wikidata_").all()

    def test_no_null_record_ids(self):
        df = _load_parquet_or_skip(Path("data/processed/wikidata.parquet"))
        assert df["record_id"].notna().all()

    def test_record_ids_unique(self):
        df = _load_parquet_or_skip(Path("data/processed/wikidata.parquet"))
        assert df["record_id"].is_unique


# ---------------------------------------------------------------------------
# Cross-file tests
# ---------------------------------------------------------------------------
class TestAllParquetFiles:
    def test_no_null_record_ids_in_any_parquet(self):
        processed_dir = Path("data/processed")
        if not processed_dir.exists():
            pytest.skip("data/processed does not exist yet")
        for path in processed_dir.glob("*.parquet"):
            df = pd.read_parquet(path)
            if "record_id" in df.columns:
                assert df["record_id"].notna().all(), (
                    f"Null record_ids in {path}"
                )

    def test_unique_record_ids_in_each_parquet(self):
        processed_dir = Path("data/processed")
        if not processed_dir.exists():
            pytest.skip("data/processed does not exist yet")
        for path in processed_dir.glob("*.parquet"):
            df = pd.read_parquet(path)
            if "record_id" in df.columns:
                assert df["record_id"].is_unique, (
                    f"Duplicate record_ids in {path}"
                )
