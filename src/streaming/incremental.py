"""
src/streaming/incremental.py — Stateful incremental entity resolution.

This is the production-critical component. When a new company record arrives
from a real-time crawler, this module resolves it against all known entities
in under 500ms.

ARCHITECTURE
------------
IncrementalResolver is a stateful class that keeps the following warm in memory:
  - MinHash LSH index (for fast candidate retrieval, O(1) amortized)
  - Embedding map (pre-computed vectors for all indexed records)
  - Union-Find structure (current cluster assignments)
  - SentenceTransformer model (loaded once at startup)

RESOLUTION FLOW
---------------
1. Compute MinHash of the new record's normalized name.
2. Query the LSH index for approximate nearest neighbors.
3. For each candidate, compute a weighted similarity score:
     - Jaro-Winkler on normalized names (40%)
     - Token sort ratio (30%)
     - Cosine embedding similarity (30%)
4. If best score >= match_threshold, the new record is linked to the best
   candidate's cluster. Otherwise it becomes a new singleton.
5. The record is added to the LSH index for future queries.

TARGET LATENCY
--------------
< 500ms p95 for datasets up to 500K records.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

import numpy as np
from datasketch import MinHash, MinHashLSH
from rapidfuzz import distance, fuzz
from sentence_transformers import SentenceTransformer

from src.blocking.minhash_lsh import NUM_PERM, THRESHOLD, compute_minhash
from src.clustering.union_find import UnionFind
from src.db import get_conn
from src.schema import CanonicalRecord

logger = logging.getLogger(__name__)

MODEL_NAME: str = "all-MiniLM-L6-v2"


class IncrementalResolver:
    """
    Stateful incremental resolver. Initialize once, then call :meth:`resolve`
    for each new record.

    The LSH index, embedding model, and Union-Find structure are kept warm in
    memory across calls. This amortizes initialization cost (~10–30s) across
    all subsequent queries.

    Args:
        df_all: DataFrame of all existing records. Used to pre-populate the
                LSH index and embedding map.
        match_threshold: Minimum weighted similarity score to declare a match.
                         Default 0.85; use 0.72 for higher recall in the API.
    """

    def __init__(self, df_all, match_threshold: float = 0.85) -> None:
        self.match_threshold = match_threshold
        logger.info("IncrementalResolver: initializing (match_threshold=%.2f)", match_threshold)
        init_start = time.time()

        # Load embedding model
        logger.info("IncrementalResolver: loading SentenceTransformer '%s'", MODEL_NAME)
        self.model = SentenceTransformer(MODEL_NAME)

        # Initialize LSH index
        self.lsh_index = MinHashLSH(threshold=THRESHOLD, num_perm=NUM_PERM)
        self.minhash_map: dict[str, MinHash] = {}       # record_id → MinHash
        self.embedding_map: dict[str, np.ndarray] = {}  # record_id → np.array
        self._name_cache: dict[str, str] = {}           # record_id → name_normalized

        print("IncrementalResolver: building in-memory index...")

        # Build LSH index from existing records
        for _, row in df_all.iterrows():
            rid: str = row["record_id"]
            name: str = (row["name_normalized"] or "").strip()
            m = compute_minhash(name)
            self.minhash_map[rid] = m
            self._name_cache[rid] = name
            try:
                self.lsh_index.insert(rid, m)
            except ValueError:
                pass  # Duplicate key — skip

        # Pre-compute embeddings for all indexed records
        logger.info("IncrementalResolver: computing embeddings for %d records", len(df_all))
        names: list[str] = df_all["name_normalized"].fillna("").tolist()
        rids: list[str] = df_all["record_id"].tolist()
        embeddings = self.model.encode(
            names,
            batch_size=512,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        for rid, emb in zip(rids, embeddings):
            self.embedding_map[rid] = emb

        # Reconstruct Union-Find from existing cluster assignments
        self.uf = UnionFind()
        conn = get_conn()
        clusters = conn.execute(
            "SELECT record_id, cluster_id FROM clusters"
        ).fetchall()

        # Group by cluster_id then union all members
        cluster_members: dict[str, list[str]] = {}
        for rid, cid in clusters:
            cluster_members.setdefault(cid, []).append(rid)
        for cid, members in cluster_members.items():
            for i in range(1, len(members)):
                self.uf.union(members[0], members[i])

        init_elapsed = time.time() - init_start
        logger.info(
            "IncrementalResolver: ready in %.1fs (%d records indexed)",
            init_elapsed,
            len(df_all),
        )
        print("IncrementalResolver: ready")

    def resolve(self, record: CanonicalRecord) -> dict:
        """
        Resolve a new record against the indexed entity set.

        Returns a result dict suitable for JSON serialization. If the record
        matches an existing entity, ``matched`` is True and ``cluster_id`` points
        to the winning cluster. Otherwise, the record is noted as a new entity.

        The new record's MinHash signature is inserted into the LSH index after
        resolution, making it available for future queries in this session.

        Args:
            record: A :class:`~src.schema.CanonicalRecord` representing the
                    incoming company.

        Returns:
            A dict with keys:
              - ``matched`` (bool): Whether a match was found above threshold.
              - ``cluster_id`` (str | None): ID of the matched cluster, or None.
              - ``match_probability`` (float): Best similarity score found.
              - ``latency_ms`` (float): Wall-clock time for this resolution in ms.
              - ``candidate_count`` (int): Number of LSH candidates evaluated.
        """
        start = time.time()
        rid: str = record.record_id
        name: str = record.name_normalized or ""

        # Step 1: MinHash LSH candidate lookup
        m = compute_minhash(name)
        candidates: list[str] = [c for c in self.lsh_index.query(m) if c != rid]

        # Step 2: Compute embedding for the new record
        emb_new: np.ndarray = self.model.encode(
            [name], normalize_embeddings=True, convert_to_numpy=True
        )[0]

        # Step 3: Score candidates
        best_score: float = 0.0
        best_candidate: Optional[str] = None

        for cand in candidates:
            emb_cand: Optional[np.ndarray] = self.embedding_map.get(cand)
            if emb_cand is None:
                continue

            name_cand: str = self._name_cache.get(cand, "")
            jw: float = distance.JaroWinkler.normalized_similarity(name, name_cand)
            tsr: float = fuzz.token_sort_ratio(name, name_cand) / 100.0
            emb_sim: float = float(np.dot(emb_new, emb_cand))

            # Weighted similarity score
            score: float = 0.4 * jw + 0.3 * tsr + 0.3 * emb_sim
            if score > best_score:
                best_score = score
                best_candidate = cand

        # Step 4: Apply threshold
        matched: bool = best_score >= self.match_threshold
        cluster_id: Optional[str] = None
        if matched and best_candidate:
            cluster_id = self.uf.find(best_candidate)
            self.uf.union(best_candidate, rid)

        # Step 5: Register new record in index for future queries
        self.minhash_map[rid] = m
        self._name_cache[rid] = name
        self.embedding_map[rid] = emb_new
        try:
            self.lsh_index.insert(rid, m)
        except ValueError:
            pass  # Already indexed

        latency_ms: float = (time.time() - start) * 1000

        logger.debug(
            "IncrementalResolver.resolve: rid=%s matched=%s score=%.4f latency=%.1fms candidates=%d",
            rid,
            matched,
            best_score,
            latency_ms,
            len(candidates),
        )

        return {
            "matched": matched,
            "cluster_id": cluster_id,
            "match_probability": round(best_score, 4),
            "latency_ms": round(latency_ms, 2),
            "candidate_count": len(candidates),
        }
