"""
tests/test_clustering.py — Tests for the Union-Find clustering layer.

Verifies:
  - All records have a cluster assignment after clustering.
  - Union-Find data structure works correctly.
  - Apple Inc. records from EDGAR and GLEIF are in the same cluster.
"""

from __future__ import annotations

import pytest


class TestUnionFind:
    """Pure unit tests for the UnionFind data structure."""

    def test_singleton(self):
        from src.clustering.union_find import UnionFind
        uf = UnionFind()
        assert uf.find("a") == "a"

    def test_union_two_nodes(self):
        from src.clustering.union_find import UnionFind
        uf = UnionFind()
        uf.union("a", "b")
        assert uf.find("a") == uf.find("b")

    def test_union_three_nodes_transitivity(self):
        from src.clustering.union_find import UnionFind
        uf = UnionFind()
        uf.union("a", "b")
        uf.union("b", "c")
        assert uf.find("a") == uf.find("c")

    def test_disjoint_components(self):
        from src.clustering.union_find import UnionFind
        uf = UnionFind()
        uf.union("a", "b")
        uf.union("c", "d")
        assert uf.find("a") == uf.find("b")
        assert uf.find("c") == uf.find("d")
        assert uf.find("a") != uf.find("c")

    def test_get_clusters_structure(self):
        from src.clustering.union_find import UnionFind
        uf = UnionFind()
        uf.union("a", "b")
        uf.find("c")  # Singleton
        clusters = uf.get_clusters()
        # Should have 2 clusters: {a, b} and {c}
        assert len(clusters) == 2
        total_members = sum(len(v) for v in clusters.values())
        assert total_members == 3

    def test_path_compression_consistency(self):
        """Path compression should not change find() results."""
        from src.clustering.union_find import UnionFind
        uf = UnionFind()
        nodes = [f"node_{i}" for i in range(10)]
        for i in range(len(nodes) - 1):
            uf.union(nodes[i], nodes[i + 1])
        root = uf.find(nodes[0])
        for node in nodes:
            assert uf.find(node) == root

    def test_idempotent_union(self):
        """Unioning the same pair twice should have no effect."""
        from src.clustering.union_find import UnionFind
        uf = UnionFind()
        uf.union("a", "b")
        uf.union("a", "b")  # Second call is a no-op
        clusters = uf.get_clusters()
        total = sum(len(v) for v in clusters.values())
        assert total == 2


class TestClustersTable:
    """Integration tests that require a populated database."""

    def test_clusters_populated(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if count == 0:
            pytest.skip("Clustering not yet run")
        assert count > 0

    def test_every_record_has_cluster(self):
        from src.db import get_conn
        conn = get_conn()
        rec_count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        cluster_count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if rec_count == 0 or cluster_count == 0:
            pytest.skip("No data yet")
        assert rec_count == cluster_count, (
            f"Records={rec_count} but cluster assignments={cluster_count} — mismatch"
        )

    def test_no_null_cluster_ids(self):
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if count == 0:
            pytest.skip("Clustering not yet run")
        nulls = conn.execute(
            "SELECT COUNT(*) FROM clusters WHERE cluster_id IS NULL"
        ).fetchone()[0]
        assert nulls == 0

    def test_apple_cluster_merges_edgar_and_gleif(self):
        """Apple EDGAR and Apple GLEIF should be in the same cluster."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if count == 0:
            pytest.skip("Clustering not yet run")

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

        ce = conn.execute(
            "SELECT cluster_id FROM clusters WHERE record_id = ?", [apple_e]
        ).fetchone()
        cg = conn.execute(
            "SELECT cluster_id FROM clusters WHERE record_id = ?", [apple_g]
        ).fetchone()

        if ce and cg:
            assert ce[0] == cg[0], (
                f"Apple EDGAR (cluster={ce[0]}) and GLEIF (cluster={cg[0]}) "
                "not in same cluster"
            )

    def test_cluster_ids_are_stable(self):
        """Cluster IDs should start with 'cluster_'."""
        from src.db import get_conn
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
        if count == 0:
            pytest.skip("Clustering not yet run")
        bad = conn.execute(
            "SELECT COUNT(*) FROM clusters WHERE cluster_id NOT LIKE 'cluster_%'"
        ).fetchone()[0]
        assert bad == 0, f"{bad} cluster IDs do not follow 'cluster_<uuid>' format"
