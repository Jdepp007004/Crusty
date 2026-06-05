"""
src/matching/splink_model.py — Probabilistic record linkage using Splink.

Splink implements the Fellegi-Sunter probabilistic record linkage model,
trained via unsupervised Expectation-Maximization (EM). No labeled data
is required — Splink infers model parameters from the data distribution.

USAGE PATTERN
-------------
Call ``run(df_a, df_b)`` once per source pair:
  - run(df_edgar, df_gleif)
  - run(df_edgar, df_wikidata)
  - run(df_gleif, df_wikidata)

Each call trains the EM model on that pair and writes match scores to the
``match_scores`` table. The table supports UPSERT so reruns are safe.

THRESHOLDS
----------
- HIGH_THRESHOLD (0.85): high precision, fewer false positives.
- LOW_THRESHOLD  (0.70): higher recall, more false positives tolerated.
- Prediction threshold (0.5): broad net at prediction time; the clustering
  threshold (default 0.85) is the final filter.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

import pandas as pd

from src.db import get_conn

logger = logging.getLogger(__name__)

HIGH_THRESHOLD: float = 0.85
LOW_THRESHOLD: float = 0.70


def run(df_a: pd.DataFrame, df_b: pd.DataFrame) -> None:
    """
    Train Splink on a pair of source DataFrames and write match scores to DuckDB.

    Steps:
      1. Initialize Splink with the DuckDB backend.
      2. Configure blocking rules and field comparisons.
      3. Estimate u-probabilities via random sampling.
      4. Run EM training on two blocking rules (name, country).
      5. Predict match probabilities for all pairs (threshold 0.5).
      6. Upsert results into the ``match_scores`` table.

    This function is idempotent: repeated calls update existing rows rather
    than inserting duplicates.

    Args:
        df_a: First source DataFrame (e.g. EDGAR records).
        df_b: Second source DataFrame (e.g. GLEIF records).

    Raises:
        RuntimeError: If Splink training or prediction fails unexpectedly.
    """
    import splink.comparison_library as cl
    from splink import DuckDBAPI, Linker, SettingsCreator

    if df_a.empty or df_b.empty:
        logger.warning("Splink: one or both DataFrames are empty — skipping")
        return

    src_a = df_a["source"].iloc[0] if "source" in df_a.columns else "unknown_a"
    src_b = df_b["source"].iloc[0] if "source" in df_b.columns else "unknown_b"
    logger.info("Splink: training on %s (%d) <-> %s (%d)", src_a, len(df_a), src_b, len(df_b))

    start = time.time()
    conn = get_conn()
    db_api = DuckDBAPI(connection=conn)

    # Register candidate matching macro to restrict predictions to exactly candidate_pairs
    conn.execute("""
    CREATE OR REPLACE MACRO is_candidate(ida, idb) AS (
        ida || '-' || idb IN (SELECT record_id_a || '-' || record_id_b FROM candidate_pairs)
    )
    """)

    settings = SettingsCreator(
        link_type="link_only",
        unique_id_column_name="record_id",
        probability_two_random_records_match=0.01,
        blocking_rules_to_generate_predictions=[
            "is_candidate(l.record_id, r.record_id)"
        ],
        comparisons=[
            cl.JaroWinklerAtThresholds(
                "name_normalized",
                [0.9, 0.8, 0.7],
            ).configure(
                m_probabilities=[0.70, 0.15, 0.05, 0.05, 0.05],
                u_probabilities=[0.001, 0.009, 0.040, 0.050, 0.900]
            ),
            cl.ExactMatch("ticker").configure(
                m_probabilities=[0.80, 0.20],
                u_probabilities=[0.001, 0.999]
            ),
            cl.ExactMatch("domain").configure(
                m_probabilities=[0.80, 0.20],
                u_probabilities=[0.001, 0.999]
            ),
            cl.ExactMatch("country").configure(
                m_probabilities=[0.90, 0.10],
                u_probabilities=[0.100, 0.900]
            ),
            cl.ExactMatch("sic_code").configure(
                m_probabilities=[0.80, 0.20],
                u_probabilities=[0.050, 0.950]
            ),
        ],
        retain_matching_columns=True,
        retain_intermediate_calculation_columns=True,
        em_convergence=0.001,
        max_iterations=20,
    )

    try:
        linker = Linker(
            [df_a, df_b],
            settings,
            db_api=db_api,
        )

        # Phase 1: estimate u-probabilities via random sampling
        logger.info("Splink: estimating u-probabilities via random sampling")
        linker.training.estimate_u_using_random_sampling(max_pairs=5_000_000)

        # Phase 2: EM training with two blocking rules
        logger.info("Splink: EM training on name_normalized blocking rule")
        try:
            linker.training.estimate_parameters_using_expectation_maximisation(
                "l.name_normalized = r.name_normalized"
            )
        except Exception as e:
            logger.warning("Splink: skipping EM training for name_normalized: %s", e)

        logger.info("Splink: EM training on country blocking rule")
        try:
            linker.training.estimate_parameters_using_expectation_maximisation(
                "l.country = r.country"
            )
        except Exception as e:
            logger.warning("Splink: skipping EM training for country: %s", e)

        # Phase 3: Predict
        logger.info("Splink: predicting match probabilities")
        df_predictions = linker.inference.predict(threshold_match_probability=0.0)
        predictions_pd: pd.DataFrame = df_predictions.as_pandas_dataframe()

    except Exception as exc:
        logger.error(
            "Splink training/prediction failed for %s <-> %s: %s", src_a, src_b, exc
        )
        raise RuntimeError(f"Splink failed for {src_a} <-> {src_b}: {exc}") from exc

    # Write to match_scores
    _write_predictions(conn, predictions_pd)

    elapsed = time.time() - start
    logger.info("Splink: %s <-> %s completed in %.1fs", src_a, src_b, elapsed)


def _write_predictions(conn, predictions_pd: pd.DataFrame) -> None:
    """
    Extract record IDs and probabilities from Splink output and upsert into
    the ``match_scores`` table.

    Splink uses varying column names depending on version; this function
    handles all known variants.

    Args:
        conn: Open DuckDB connection.
        predictions_pd: DataFrame returned by :meth:`splink.Linker.inference.predict`.
    """
    if "match_probability" not in predictions_pd.columns:
        logger.warning("Splink predictions missing 'match_probability' column — skipping write")
        return

    rows: list[tuple[str, str, float]] = []
    for _, row in predictions_pd.iterrows():
        # Handle Splink's column name variants across versions
        id_l: Optional[str] = (
            row.get("record_id_l")
            or row.get("record_id_a")
            or row.get("unique_id_l")
        )
        id_r: Optional[str] = (
            row.get("record_id_r")
            or row.get("record_id_b")
            or row.get("unique_id_r")
        )
        if id_l is None or id_r is None:
            continue
        prob: float = float(row["match_probability"])
        a, b = (str(id_l), str(id_r)) if str(id_l) < str(id_r) else (str(id_r), str(id_l))
        rows.append((a, b, prob))

    if not rows:
        logger.warning("Splink: no valid predictions to write")
        return

    conn.executemany(
        """
        INSERT INTO match_scores (record_id_a, record_id_b, match_probability)
        VALUES (?, ?, ?)
        ON CONFLICT (record_id_a, record_id_b) DO UPDATE SET
            match_probability = excluded.match_probability
        """,
        rows,
    )
    logger.info("Splink: %d match scores written to DB", len(rows))
    print(f"Splink: {len(rows)} match scores written")
