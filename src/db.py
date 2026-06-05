"""
src/db.py — DuckDB connection singleton and schema initialization.

Provides a single file-based DuckDB connection that is created on first call
and reused for the lifetime of the process. All tables are created with
IF NOT EXISTS to support idempotent re-runs.

The database file lives at ``data/er.duckdb``, relative to the project root
(one level above this file).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import duckdb

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Database path — resolve relative to the project root (parent of src/)
# ---------------------------------------------------------------------------
_PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
DB_PATH: Path = _PROJECT_ROOT / "data" / "er.duckdb"

# Module-level singleton
_conn: Optional[duckdb.DuckDBPyConnection] = None


def get_conn() -> duckdb.DuckDBPyConnection:
    """
    Return the singleton DuckDB connection, creating it if necessary.

    On first call:
      1. Creates the ``data/`` directory if it does not exist.
      2. Opens (or creates) ``data/er.duckdb``.
      3. Runs :func:`_initialize_schema` to create all tables.

    Subsequent calls return the same connection object without re-running
    schema initialization.

    Returns:
        An open :class:`duckdb.DuckDBPyConnection` instance.
    """
    global _conn
    if _conn is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        logger.info("Opening DuckDB database at %s", DB_PATH)
        _conn = duckdb.connect(str(DB_PATH))
        _initialize_schema(_conn)
        logger.info("DuckDB schema initialized")
    return _conn


def reset_conn() -> None:
    """
    Close and reset the singleton connection.

    Intended for use in tests that need a fresh database state. After calling
    this function, the next :func:`get_conn` call will re-open the database.
    """
    global _conn
    if _conn is not None:
        try:
            _conn.close()
        except Exception:
            pass
        _conn = None
        logger.debug("DuckDB connection reset")


def _initialize_schema(conn: duckdb.DuckDBPyConnection) -> None:
    """
    Create all required tables if they do not already exist.

    This function is idempotent — calling it multiple times is safe.

    Tables created:
      - ``records``          — canonical records from all sources
      - ``candidate_pairs``  — blocking output
      - ``pair_features``    — computed similarity features
      - ``match_scores``     — Splink match probabilities
      - ``clusters``         — Union-Find cluster assignments
      - ``golden_records``   — final merged company entities

    Args:
        conn: An open DuckDB connection.
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS records (
            record_id       VARCHAR PRIMARY KEY,
            source          VARCHAR NOT NULL,
            name_raw        VARCHAR NOT NULL,
            name_normalized VARCHAR NOT NULL,
            source_id       VARCHAR NOT NULL,
            domain          VARCHAR,
            country         VARCHAR,
            city            VARCHAR,
            sic_code        VARCHAR,
            founded_year    INTEGER,
            employee_count  INTEGER,
            ticker          VARCHAR,
            description     VARCHAR,
            state           VARCHAR
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS candidate_pairs (
            record_id_a     VARCHAR NOT NULL,
            record_id_b     VARCHAR NOT NULL,
            blocker         VARCHAR NOT NULL,
            PRIMARY KEY (record_id_a, record_id_b)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS pair_features (
            record_id_a             VARCHAR NOT NULL,
            record_id_b             VARCHAR NOT NULL,
            name_jaro_winkler       FLOAT,
            name_token_sort_ratio   FLOAT,
            name_token_set_ratio    FLOAT,
            name_embedding_sim      FLOAT,
            domain_exact_match      BOOLEAN,
            country_match           BOOLEAN,
            city_jaro_winkler       FLOAT,
            sic_match               BOOLEAN,
            sic_broad_match         BOOLEAN,
            ticker_match            BOOLEAN,
            founded_year_delta      INTEGER,
            employee_log_ratio      FLOAT,
            PRIMARY KEY (record_id_a, record_id_b)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS match_scores (
            record_id_a         VARCHAR NOT NULL,
            record_id_b         VARCHAR NOT NULL,
            match_probability   FLOAT NOT NULL,
            PRIMARY KEY (record_id_a, record_id_b)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS clusters (
            record_id   VARCHAR PRIMARY KEY,
            cluster_id  VARCHAR NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS golden_records (
            cluster_id          VARCHAR PRIMARY KEY,
            name_canonical      VARCHAR NOT NULL,
            domain              VARCHAR,
            country             VARCHAR,
            city                VARCHAR,
            sic_code            VARCHAR,
            founded_year        INTEGER,
            employee_count      INTEGER,
            ticker              VARCHAR,
            description         VARCHAR,
            state               VARCHAR,
            source_record_ids   VARCHAR,
            sources_present     VARCHAR,
            confidence          VARCHAR
        )
    """)

    logger.debug("All DuckDB tables verified / created")
