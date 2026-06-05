"""
src/synthesis/golden_record.py — Golden record synthesis from clusters.

For each cluster of co-referring records, produces a single authoritative
"golden record" by merging fields from all member records according to a
source trust ordering.

FIELD TRUST HIERARCHY
---------------------
Each field has an ordered list of sources. The first source in the list that
has a non-null, non-empty value wins:

  - name_canonical:  GLEIF > EDGAR > Wikidata  (GLEIF has authoritative legal names)
  - domain:          Wikidata > GLEIF > EDGAR   (Wikidata has website data)
  - country:         GLEIF > EDGAR > Wikidata   (GLEIF is authoritative for country)
  - city:            GLEIF > EDGAR > Wikidata
  - sic_code:        EDGAR > GLEIF > Wikidata   (EDGAR is authoritative for SIC)
  - founded_year:    Wikidata > GLEIF > EDGAR
  - employee_count:  Wikidata > GLEIF > EDGAR
  - ticker:          EDGAR > Wikidata > GLEIF   (EDGAR is authoritative for ticker)
  - description:     Wikidata > GLEIF > EDGAR
  - state:           EDGAR > GLEIF > Wikidata   (EDGAR has US state data)

CONFIDENCE
----------
- "high": cluster has records from >1 source (cross-source corroboration).
- "low": cluster has records from only 1 source (no corroboration).
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Optional

import pandas as pd

from src.db import get_conn

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Source trust order per field
# ---------------------------------------------------------------------------
FIELD_TRUST: dict[str, list[str]] = {
    "name_canonical": ["gleif", "edgar", "wikidata"],
    "domain":         ["wikidata", "gleif", "edgar"],
    "country":        ["gleif", "edgar", "wikidata"],
    "city":           ["gleif", "edgar", "wikidata"],
    "sic_code":       ["edgar", "gleif", "wikidata"],
    "founded_year":   ["wikidata", "gleif", "edgar"],
    "employee_count": ["wikidata", "gleif", "edgar"],
    "ticker":         ["edgar", "wikidata", "gleif"],
    "description":    ["wikidata", "gleif", "edgar"],
    "state":          ["edgar", "gleif", "wikidata"],
}


def run() -> int:
    """
    Synthesize one golden record per cluster and write to the ``golden_records`` table.

    Reads the ``clusters`` and ``records`` tables, applies :func:`_merge_cluster`
    to each cluster, and bulk-inserts the results. Previous golden records are
    replaced atomically.

    Returns:
        Number of golden records created.
    """
    start = time.time()
    conn = get_conn()

    logger.info("Golden record synthesis: loading records and clusters")
    df_records: pd.DataFrame = conn.execute("SELECT * FROM records").df()
    df_clusters: pd.DataFrame = conn.execute("SELECT * FROM clusters").df()

    # Join clusters to records
    df: pd.DataFrame = df_clusters.merge(df_records, on="record_id", how="left")

    logger.info(
        "Golden record synthesis: %d clusters, %d total records",
        df["cluster_id"].nunique(),
        len(df),
    )

    golden_rows: list[dict[str, Any]] = []
    
    # Fast native Python grouping instead of extremely slow pandas iterrows
    from collections import defaultdict
    grouped = defaultdict(list)
    for row in df.to_dict("records"):
        grouped[row["cluster_id"]].append(row)

    for cluster_id, group in grouped.items():
        golden = _merge_cluster(cluster_id, group)
        golden_rows.append(golden)

    conn.execute("DELETE FROM golden_records")
    conn.executemany(
        """
        INSERT INTO golden_records
            (cluster_id, name_canonical, domain, country, city, sic_code,
             founded_year, employee_count, ticker, description, state,
             source_record_ids, sources_present, confidence)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        [
            (
                g["cluster_id"],
                g["name_canonical"],
                g["domain"],
                g["country"],
                g["city"],
                g["sic_code"],
                g["founded_year"],
                g["employee_count"],
                g["ticker"],
                g["description"],
                g["state"],
                json.dumps(g["source_record_ids"]),
                json.dumps(g["sources_present"]),
                g["confidence"],
            )
            for g in golden_rows
        ],
    )

    elapsed = time.time() - start
    logger.info(
        "Golden record synthesis: %d records created in %.1fs",
        len(golden_rows),
        elapsed,
    )
    print(f"Golden records: {len(golden_rows)} created")
    return len(golden_rows)


def _merge_cluster(cluster_id: str, group: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Merge all records in a cluster into a single golden record dict.

    Applies the FIELD_TRUST priority order to pick the best available value
    for each field. Records with multiple members from different sources
    receive "high" confidence; single-source clusters get "low" confidence.

    Args:
        cluster_id: The cluster identifier string.
        group: A list of dicts representing records in this cluster,
               with all CanonicalRecord fields as keys.

    Returns:
        A dict with all golden record fields populated.
    """
    sources_present: list[str] = list({r.get("source") for r in group if pd.notna(r.get("source"))})
    confidence: str = "high" if len(sources_present) > 1 else "low"

    # Build source → row lookup (take the first row per source for multi-row sources)
    by_source: dict[str, Any] = {}
    for row in group:
        src = row.get("source")
        if pd.notna(src) and src not in by_source:
            by_source[src] = row

    def pick(field: str, trust_order: list[str]) -> Optional[Any]:
        """Pick the first non-null, non-empty value from the trust order."""
        for src in trust_order:
            row = by_source.get(src)
            if row is None:
                continue
            val = row.get(field)
            if val is None:
                continue
            val_str = str(val).strip()
            if val_str in ("", "None", "nan", "NaN", "NaT"):
                continue
            return val
        return None

    return {
        "cluster_id": cluster_id,
        "name_canonical": pick("name_raw", FIELD_TRUST["name_canonical"]),
        "domain":         pick("domain",         FIELD_TRUST["domain"]),
        "country":        pick("country",         FIELD_TRUST["country"]),
        "city":           pick("city",            FIELD_TRUST["city"]),
        "sic_code":       pick("sic_code",        FIELD_TRUST["sic_code"]),
        "founded_year":   pick("founded_year",    FIELD_TRUST["founded_year"]),
        "employee_count": pick("employee_count",  FIELD_TRUST["employee_count"]),
        "ticker":         pick("ticker",          FIELD_TRUST["ticker"]),
        "description":    pick("description",     FIELD_TRUST["description"]),
        "state":          pick("state",           FIELD_TRUST["state"]),
        "source_record_ids": [r["record_id"] for r in group],
        "sources_present":   sources_present,
        "confidence":        confidence,
    }
