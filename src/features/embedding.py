"""
src/features/embedding.py — Sentence-embedding similarity features.

Computes the cosine similarity of normalized company name embeddings for all
candidate pairs, and updates the ``pair_features.name_embedding_sim`` column.

MODEL
-----
``all-MiniLM-L6-v2`` (80MB, CPU-compatible):
  - 384-dimensional embeddings.
  - Designed for semantic textual similarity.
  - Fast enough for batch processing on CPU (~512 sentences/s).

APPROACH
--------
1. Collect all unique record IDs that appear in candidate pairs.
2. Pre-compute embeddings for those records once (in batches of 512).
3. L2-normalize embeddings so dot product == cosine similarity.
4. For each candidate pair, compute dot product of the two embedding vectors.
5. Update ``pair_features.name_embedding_sim``.

This two-pass approach (embed once, then compute all pair similarities) avoids
redundant model calls and scales to large candidate sets.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

from src.db import get_conn

logger = logging.getLogger(__name__)

MODEL_NAME: str = "all-MiniLM-L6-v2"
BATCH_SIZE: int = 512


def compute_embedding_features(df_all: pd.DataFrame) -> None:
    """
    Compute cosine-similarity embedding features for all candidate pairs.

    Uses ``all-MiniLM-L6-v2`` to encode company names. Embeddings are L2-normalized
    so the dot product equals cosine similarity. Values are in [-1, 1], typically
    [0, 1] for company names.

    This function should be called after string and structured features are computed,
    as it updates existing rows in ``pair_features``.

    Args:
        df_all: Combined records DataFrame. Must contain ``record_id`` and
                ``name_normalized`` columns.
    """
    start = time.time()
    conn = get_conn()

    logger.info("Embedding features: loading model '%s'", MODEL_NAME)
    model = SentenceTransformer(MODEL_NAME)

    # Identify all unique record IDs that participate in at least one candidate pair
    rows = conn.execute(
        "SELECT DISTINCT record_id_a FROM candidate_pairs "
        "UNION SELECT DISTINCT record_id_b FROM candidate_pairs"
    ).fetchall()
    active_rids: set[str] = {r[0] for r in rows}

    logger.info("Embedding features: %d unique records in candidate pairs", len(active_rids))

    active_df = df_all[df_all["record_id"].isin(active_rids)].copy()
    if active_df.empty:
        logger.warning("Embedding features: no active records found — skipping")
        return

    names: list[str] = active_df["name_normalized"].fillna("").tolist()
    rids: list[str] = active_df["record_id"].tolist()

    logger.info("Embedding features: encoding %d names in batches of %d", len(names), BATCH_SIZE)
    print(f"Computing embeddings for {len(names)} records...")

    embeddings: np.ndarray = model.encode(
        names,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
        normalize_embeddings=True,  # L2 normalize → dot product = cosine similarity
        convert_to_numpy=True,
    )

    emb_map: dict[str, np.ndarray] = {
        rid: emb for rid, emb in zip(rids, embeddings)
    }

    # Compute cosine similarities for all candidate pairs
    pairs = conn.execute(
        "SELECT record_id_a, record_id_b FROM candidate_pairs"
    ).fetchall()

    logger.info("Embedding features: computing similarities for %d pairs", len(pairs))

    batch: list[tuple[Optional[float], str, str]] = []
    for a, b in pairs:
        ea: Optional[np.ndarray] = emb_map.get(a)
        eb: Optional[np.ndarray] = emb_map.get(b)
        if ea is None or eb is None:
            sim: Optional[float] = None
        else:
            # Dot product of L2-normalized vectors = cosine similarity
            sim = float(np.dot(ea, eb))
        batch.append((sim, a, b))

    conn.executemany(
        """
        UPDATE pair_features
        SET name_embedding_sim = ?
        WHERE record_id_a = ? AND record_id_b = ?
        """,
        batch,
    )

    elapsed = time.time() - start
    logger.info(
        "Embedding features: %d similarities computed in %.1fs", len(batch), elapsed
    )
    print(f"Embedding similarities computed for {len(batch)} pairs")
