"""
src/blocking/minhash_lsh.py — MinHash LSH candidate generation.

PURPOSE
-------
Find candidate record pairs with high name similarity without O(n²) comparisons.
At 200K records, the full comparison space is ~20B pairs. MinHash LSH reduces
this to a manageable candidate set while maintaining high recall.

ALGORITHM
---------
1. Tokenize each normalized company name into character 3-grams.
2. Compute a MinHash signature (128 permutations) for each record's 3-gram set.
3. Insert all signatures into a single MinHashLSH index.
4. Query each signature; keep only CROSS-SOURCE pairs (edgar↔gleif, etc.).
5. Bulk-insert deduplicated pairs into the ``candidate_pairs`` DuckDB table.

DESIGN CHOICES
--------------
- 3-grams: capture substring similarity. "apple" and "appel" share many 3-grams.
- 128 perms: error rate ≈ 1/√128 ≈ 8.8% — acceptable for a recall-focused blocker.
- Threshold 0.4 Jaccard: intentionally LOW for high recall; precision comes from
  the Splink scoring layer downstream.
- Cross-source only: we only want to link records from different sources, never
  the same source to itself.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

import pandas as pd
from datasketch import MinHash, MinHashLSH
from tqdm import tqdm

from src.db import get_conn

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Hyperparameters — exported so streaming layer can import them
# ---------------------------------------------------------------------------
NUM_PERM: int = 128
THRESHOLD: float = 0.4


def compute_minhash(text: str) -> MinHash:
    """
    Compute a MinHash signature for a string using character 3-gram tokenization.

    Args:
        text: The normalized company name to hash.

    Returns:
        A :class:`datasketch.MinHash` object with :data:`NUM_PERM` permutations,
        updated with all character 3-grams of ``text``.
    """
    m = MinHash(num_perm=NUM_PERM)
    if not text:
        return m
    n = len(text)
    # For very short strings (< 3 chars), use the whole string as a single gram
    if n < 3:
        m.update(text.encode("utf-8"))
        return m
    for i in range(n - 2):
        gram = text[i : i + 3].encode("utf-8")
        m.update(gram)
    return m


def run(df_all: pd.DataFrame) -> int:
    """
    Build a MinHash LSH index from all records and insert cross-source candidate
    pairs into the ``candidate_pairs`` DuckDB table.

    This function is idempotent: if called twice, the ``ON CONFLICT DO NOTHING``
    clause prevents duplicate insertions.

    Args:
        df_all: Combined DataFrame of all records from all sources. Must contain
                columns ``record_id``, ``name_normalized``, and ``source``.

    Returns:
        Number of new candidate pairs generated (including duplicates suppressed
        by the deduplication step — the return value reflects unique pairs).
    """
    start = time.time()
    logger.info("MinHash LSH: starting candidate generation for %d records", len(df_all))

    conn = get_conn()
    lsh_index = MinHashLSH(threshold=THRESHOLD, num_perm=NUM_PERM)
    minhashes: dict[str, tuple[MinHash, str]] = {}  # record_id → (MinHash, source)

    # Step 1: Build the index
    for _, row in tqdm(df_all.iterrows(), total=len(df_all), desc="Building MinHash index"):
        rid: str = row["record_id"]
        name: str = (row["name_normalized"] or "").strip()
        if not name:
            logger.debug("Skipping record %s: empty name_normalized", rid)
            continue
        m = compute_minhash(name)
        minhashes[rid] = (m, row["source"])
        try:
            lsh_index.insert(rid, m)
        except ValueError:
            # Key already inserted — skip silently
            pass

    logger.info("MinHash index built: %d entries", len(minhashes))

    # Step 2: Query for cross-source candidate pairs
    candidate_pairs: set[tuple[str, str]] = set()
    for rid, (m, src_a) in tqdm(minhashes.items(), desc="Querying LSH"):
        neighbors = lsh_index.query(m)
        for neighbor in neighbors:
            if neighbor == rid:
                continue
            src_b = minhashes[neighbor][1]
            if src_a == src_b:
                continue  # same-source pair — skip
            # Canonical ordering: always sort so record_id_a < record_id_b
            pair: tuple[str, str] = (
                (rid, neighbor) if rid < neighbor else (neighbor, rid)
            )
            candidate_pairs.add(pair)

    logger.info("MinHash LSH: %d unique cross-source pairs before DB insert", len(candidate_pairs))

    # Step 3: Bulk-insert into DuckDB
    if candidate_pairs:
        pairs_list = [(a, b, "minhash") for a, b in candidate_pairs]
        conn.executemany(
            """
            INSERT INTO candidate_pairs (record_id_a, record_id_b, blocker)
            VALUES (?, ?, ?)
            ON CONFLICT DO NOTHING
            """,
            pairs_list,
        )

    elapsed = time.time() - start
    logger.info(
        "MinHash LSH: %d candidate pairs inserted in %.1fs",
        len(candidate_pairs),
        elapsed,
    )
    print(f"MinHash LSH: {len(candidate_pairs)} candidate pairs generated")
    return len(candidate_pairs)
