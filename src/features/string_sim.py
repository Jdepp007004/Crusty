"""
src/features/string_sim.py — String similarity feature computation.

Computes string-based pairwise similarity features for all candidate pairs
and upserts them into the ``pair_features`` DuckDB table.

Features computed:
  - ``name_jaro_winkler``      — Jaro-Winkler similarity [0, 1] on normalized names.
  - ``name_token_sort_ratio``  — RapidFuzz token sort ratio [0, 1].
  - ``name_token_set_ratio``   — RapidFuzz token set ratio [0, 1].
  - ``domain_exact_match``     — Boolean: both records share the same domain.
  - ``country_match``          — Boolean: both records have the same country code.
  - ``city_jaro_winkler``      — Jaro-Winkler on city strings (None if either missing).
  - ``sic_match``              — Boolean: 4-digit SIC codes are identical.
  - ``sic_broad_match``        — Boolean: first 2 digits of SIC codes match (same major group).
  - ``ticker_match``           — Boolean: ticker symbols are identical.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

import pandas as pd
from rapidfuzz import distance, fuzz

from src.db import get_conn

logger = logging.getLogger(__name__)


def compute_string_features(df_all: pd.DataFrame) -> None:
    """
    Compute string similarity features for all candidate pairs in the DB.

    Reads candidate pairs from the ``candidate_pairs`` table, computes features
    using the record data from ``df_all``, and upserts into ``pair_features``.
    This function is idempotent — running it twice updates existing rows.

    Args:
        df_all: Combined records DataFrame with all fields. Must have ``record_id``
                as an addressable column (used as the index key for lookups).
    """
    start = time.time()
    conn = get_conn()

    # Build an in-memory dict for O(1) record lookups
    record_map: dict[str, dict[str, Any]] = (
        df_all.set_index("record_id").to_dict("index")
    )

    pairs = conn.execute(
        "SELECT record_id_a, record_id_b FROM candidate_pairs"
    ).fetchall()

    logger.info("String features: computing for %d pairs", len(pairs))

    batch: list[tuple] = []
    for a, b in pairs:
        ra: dict[str, Any] = record_map.get(a, {})
        rb: dict[str, Any] = record_map.get(b, {})

        na: str = (ra.get("name_normalized") or "").strip()
        nb: str = (rb.get("name_normalized") or "").strip()

        # Name similarity
        jw: float = distance.JaroWinkler.normalized_similarity(na, nb)
        tsr: float = fuzz.token_sort_ratio(na, nb) / 100.0
        tsetr: float = fuzz.token_set_ratio(na, nb) / 100.0

        # Domain exact match
        dom_a: Optional[str] = ra.get("domain")
        dom_b: Optional[str] = rb.get("domain")
        domain_match: bool = bool(
            dom_a and dom_b and dom_a.strip() == dom_b.strip()
        )

        # Country match
        country_a: Optional[str] = ra.get("country")
        country_b: Optional[str] = rb.get("country")
        country_match: bool = bool(
            country_a and country_b and country_a == country_b
        )

        # City Jaro-Winkler
        city_a: str = (ra.get("city") or "").strip()
        city_b: str = (rb.get("city") or "").strip()
        city_jw: Optional[float] = (
            distance.JaroWinkler.normalized_similarity(city_a, city_b)
            if city_a and city_b
            else None
        )

        # SIC code matching
        sic_a: Optional[str] = ra.get("sic_code")
        sic_b: Optional[str] = rb.get("sic_code")
        sic_match: bool = bool(sic_a and sic_b and sic_a == sic_b)
        sic_broad: bool = bool(
            sic_a and sic_b and len(sic_a) >= 2 and len(sic_b) >= 2
            and sic_a[:2] == sic_b[:2]
        )

        # Ticker match
        ticker_a: Optional[str] = ra.get("ticker")
        ticker_b: Optional[str] = rb.get("ticker")
        ticker_match: bool = bool(
            ticker_a and ticker_b and ticker_a == ticker_b
        )

        batch.append((
            a, b, jw, tsr, tsetr, domain_match, country_match,
            city_jw, sic_match, sic_broad, ticker_match,
        ))

    conn.executemany(
        """
        INSERT INTO pair_features
            (record_id_a, record_id_b, name_jaro_winkler, name_token_sort_ratio,
             name_token_set_ratio, domain_exact_match, country_match,
             city_jaro_winkler, sic_match, sic_broad_match, ticker_match)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT (record_id_a, record_id_b) DO UPDATE SET
            name_jaro_winkler       = excluded.name_jaro_winkler,
            name_token_sort_ratio   = excluded.name_token_sort_ratio,
            name_token_set_ratio    = excluded.name_token_set_ratio,
            domain_exact_match      = excluded.domain_exact_match,
            country_match           = excluded.country_match,
            city_jaro_winkler       = excluded.city_jaro_winkler,
            sic_match               = excluded.sic_match,
            sic_broad_match         = excluded.sic_broad_match,
            ticker_match            = excluded.ticker_match
        """,
        batch,
    )

    elapsed = time.time() - start
    logger.info("String features: completed %d pairs in %.1fs", len(batch), elapsed)
    print(f"String features computed for {len(batch)} pairs")
