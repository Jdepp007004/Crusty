"""
src/blocking/exact_blockers.py — Deterministic exact-match blocking.

Two complementary blockers that pair records sharing identical high-confidence
identifiers:

1. **Domain blocker** — pairs records with the same website domain (e.g. ``apple.com``).
   A shared domain is a near-certain signal that two records refer to the same company.

2. **Ticker blocker** — pairs records with the same stock exchange ticker symbol
   (e.g. ``AAPL``). Authoritative for public companies that appear in both EDGAR
   and Wikidata.

Both functions are idempotent: ``ON CONFLICT DO NOTHING`` prevents duplicate rows
in the ``candidate_pairs`` table. Only cross-source pairs are emitted.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

import pandas as pd

from src.db import get_conn

logger = logging.getLogger(__name__)


def run_domain_blocker(df_all: pd.DataFrame) -> int:
    """
    Pair records that share an identical, non-null website domain.

    A shared domain is a strong signal of entity co-reference across sources.
    Only cross-source pairs are inserted (records from the same source that
    share a domain are not compared — they are deduplicated at ingestion time).

    Args:
        df_all: Combined DataFrame with columns ``record_id``, ``source``,
                and ``domain``.

    Returns:
        Number of new candidate pairs inserted (after duplicate suppression).
    """
    start = time.time()
    conn = get_conn()

    has_domain = df_all[
        df_all["domain"].notna() & (df_all["domain"].str.strip() != "")
    ].copy()

    logger.info("Domain blocker: %d records with non-null domain", len(has_domain))

    pairs: set[tuple[str, str]] = set()
    for domain, group in has_domain.groupby("domain"):
        rids = list(group["record_id"])
        sources = list(group["source"])
        if len(rids) < 2:
            continue
        for i in range(len(rids)):
            for j in range(i + 1, len(rids)):
                if sources[i] != sources[j]:
                    pair: tuple[str, str] = (
                        (rids[i], rids[j]) if rids[i] < rids[j] else (rids[j], rids[i])
                    )
                    pairs.add(pair)

    if pairs:
        conn.executemany(
            """
            INSERT INTO candidate_pairs (record_id_a, record_id_b, blocker)
            VALUES (?, ?, ?)
            ON CONFLICT DO NOTHING
            """,
            [(a, b, "domain") for a, b in pairs],
        )

    elapsed = time.time() - start
    logger.info("Domain blocker: %d pairs added in %.2fs", len(pairs), elapsed)
    print(f"Domain blocker: {len(pairs)} pairs added")
    return len(pairs)


def run_ticker_blocker(df_all: pd.DataFrame) -> int:
    """
    Pair records that share an identical, non-null stock ticker symbol.

    Ticker symbols are highly authoritative: ``AAPL`` in EDGAR and ``AAPL``
    in Wikidata refer to the same company with near certainty.

    Args:
        df_all: Combined DataFrame with columns ``record_id``, ``source``,
                and ``ticker``.

    Returns:
        Number of new candidate pairs inserted (after duplicate suppression).
    """
    start = time.time()
    conn = get_conn()

    has_ticker = df_all[
        df_all["ticker"].notna() & (df_all["ticker"].str.strip() != "")
    ].copy()

    logger.info("Ticker blocker: %d records with non-null ticker", len(has_ticker))

    pairs: set[tuple[str, str]] = set()
    for ticker, group in has_ticker.groupby("ticker"):
        rids = list(group["record_id"])
        sources = list(group["source"])
        if len(rids) < 2:
            continue
        for i in range(len(rids)):
            for j in range(i + 1, len(rids)):
                if sources[i] != sources[j]:
                    pair: tuple[str, str] = (
                        (rids[i], rids[j]) if rids[i] < rids[j] else (rids[j], rids[i])
                    )
                    pairs.add(pair)

    if pairs:
        conn.executemany(
            """
            INSERT INTO candidate_pairs (record_id_a, record_id_b, blocker)
            VALUES (?, ?, ?)
            ON CONFLICT DO NOTHING
            """,
            [(a, b, "ticker") for a, b in pairs],
        )

    elapsed = time.time() - start
    logger.info("Ticker blocker: %d pairs added in %.2fs", len(pairs), elapsed)
    print(f"Ticker blocker: {len(pairs)} pairs added")
    return len(pairs)
