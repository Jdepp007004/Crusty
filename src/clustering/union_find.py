"""
src/clustering/union_find.py — Union-Find (Disjoint Set Union) clustering.

Groups records into entity clusters based on high-confidence match scores from
the Splink matching layer.

ALGORITHM
---------
Union-Find (also called Disjoint Set Union or DSU) with:
  - Path compression in :meth:`~UnionFind.find` for nearly O(1) amortized find.
  - Union by rank in :meth:`~UnionFind.union` to keep trees shallow.

WHY UNION-FIND FOR ENTITY RESOLUTION
--------------------------------------
Match scores produce a graph where nodes are records and edges are high-confidence
links. Connected components of this graph are the entity clusters. Union-Find
computes connected components in O(n·α(n)) time — nearly linear.

CLUSTER IDs
-----------
Each cluster receives a stable UUID5 derived from the sorted set of its member
record IDs. This means the same set of records always produces the same cluster ID,
making the pipeline deterministic and idempotent.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Optional

from src.db import get_conn

logger = logging.getLogger(__name__)


class UnionFind:
    """
    Union-Find data structure with path compression and union by rank.

    Supports string node identifiers (record IDs). Nodes are lazily initialized
    on first access via :meth:`find`.

    Attributes:
        parent: Maps each node to its parent (itself if root).
        rank:   Rank of each node (used for union by rank).
    """

    def __init__(self) -> None:
        self.parent: dict[str, str] = {}
        self.rank: dict[str, int] = {}

    def find(self, x: str) -> str:
        """
        Find the root of the component containing ``x`` with path compression.

        Lazily initializes ``x`` as its own parent if not yet seen.

        Args:
            x: A record ID string.

        Returns:
            The root representative of ``x``'s component.
        """
        if x not in self.parent:
            self.parent[x] = x
            self.rank[x] = 0
        if self.parent[x] != x:
            # Path compression: point directly to root
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, x: str, y: str) -> None:
        """
        Merge the components containing ``x`` and ``y``.

        Uses union by rank to keep trees balanced.

        Args:
            x: First record ID.
            y: Second record ID.
        """
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return  # Already in the same component
        # Union by rank: attach smaller tree under larger
        if self.rank[rx] < self.rank[ry]:
            rx, ry = ry, rx
        self.parent[ry] = rx
        if self.rank[rx] == self.rank[ry]:
            self.rank[rx] += 1

    def get_clusters(self) -> dict[str, list[str]]:
        """
        Return all clusters as a mapping from root ID to list of member IDs.

        Returns:
            Dict mapping root record ID → list of all record IDs in that component.
        """
        clusters: dict[str, list[str]] = {}
        for node in list(self.parent.keys()):
            root = self.find(node)
            clusters.setdefault(root, []).append(node)
        return clusters


def run(threshold: float = 0.85) -> int:
    """
    Cluster records using Union-Find over high-confidence match scores.

    Steps:
      1. Load match scores above ``threshold`` from the DB.
      2. Union each matched pair in the Union-Find structure.
      3. Ensure ALL records from the ``records`` table are represented
         (singletons are their own cluster).
      4. Assign stable UUID5-based cluster IDs.
      5. Write cluster assignments to the ``clusters`` table (replaces old).

    This function is idempotent: calling it twice produces the same cluster IDs
    for the same underlying data.

    Args:
        threshold: Minimum match probability to consider a pair as a match.
                   Defaults to 0.85 (high precision).

    Returns:
        Number of distinct clusters created.
    """
    start = time.time()
    conn = get_conn()
    uf = UnionFind()

    # Load high-confidence match scores
    scores = conn.execute(
        "SELECT record_id_a, record_id_b FROM match_scores WHERE match_probability >= ?",
        [threshold],
    ).fetchall()
    logger.info(
        "Clustering: %d match scores above threshold %.2f", len(scores), threshold
    )

    for a, b in scores:
        uf.union(a, b)

    # Ensure all records from the records table have a cluster assignment
    all_rids = conn.execute("SELECT record_id FROM records").fetchall()
    logger.info("Clustering: ensuring %d records are represented", len(all_rids))
    for (rid,) in all_rids:
        uf.find(rid)  # Lazily registers singleton

    clusters = uf.get_clusters()
    logger.info("Clustering: %d clusters from %d records", len(clusters), len(all_rids))

    # Assign stable cluster IDs
    rows: list[tuple[str, str]] = []
    for root, members in clusters.items():
        # UUID5 over the sorted members is deterministic
        cluster_id = "cluster_" + str(
            uuid.uuid5(uuid.NAMESPACE_DNS, "|".join(sorted(members)))
        )
        for rid in members:
            rows.append((rid, cluster_id))

    # Replace cluster assignments atomically
    conn.execute("DELETE FROM clusters")
    conn.executemany(
        "INSERT INTO clusters (record_id, cluster_id) VALUES (?, ?)",
        rows,
    )

    elapsed = time.time() - start
    logger.info(
        "Clustering: %d clusters, %d assignments written in %.1fs",
        len(clusters),
        len(rows),
        elapsed,
    )
    print(f"Clustering: {len(clusters)} clusters from {len(rows)} records")
    return len(clusters)
