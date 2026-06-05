"""
src/features/structured.py — Structured (numeric) feature computation.

Computes numeric similarity features for all candidate pairs based on
structured fields, and updates the ``pair_features`` table.

Features computed:
  - ``founded_year_delta``  — Absolute difference in founding years. None if either
                              record is missing a founding year.
  - ``employee_log_ratio``  — |log(emp_a) - log(emp_b)|. Measures relative size
                              difference on a log scale, which is more robust to
                              extreme values (e.g. 100 vs 200 employees is treated
                              similarly to 100K vs 200K). None if either is missing
                              or zero.
"""

from __future__ import annotations

import logging
import math
import time
from typing import Any, Optional

import pandas as pd

from src.db import get_conn

logger = logging.getLogger(__name__)


def compute_structured_features(df_all: pd.DataFrame) -> None:
    """
    Compute founded-year and employee-count features for all candidate pairs.

    Reads candidate pairs from the DB, computes ``founded_year_delta`` and
    ``employee_log_ratio``, and updates existing ``pair_features`` rows.

    This function should be called AFTER :func:`~src.features.string_sim.compute_string_features`
    has populated the initial rows in ``pair_features``.

    Args:
        df_all: Combined records DataFrame. Must contain ``record_id``,
                ``founded_year``, and ``employee_count`` columns.
    """
    start = time.time()
    conn = get_conn()

    record_map: dict[str, dict[str, Any]] = (
        df_all.set_index("record_id").to_dict("index")
    )

    pairs = conn.execute(
        "SELECT record_id_a, record_id_b FROM candidate_pairs"
    ).fetchall()

    logger.info("Structured features: computing for %d pairs", len(pairs))

    batch: list[tuple] = []
    for a, b in pairs:
        ra: dict[str, Any] = record_map.get(a, {})
        rb: dict[str, Any] = record_map.get(b, {})

        # Founded year delta
        fy_a: Optional[int] = _safe_int(ra.get("founded_year"))
        fy_b: Optional[int] = _safe_int(rb.get("founded_year"))
        yr_delta: Optional[int] = (
            abs(fy_a - fy_b) if fy_a is not None and fy_b is not None else None
        )

        # Employee log ratio
        emp_a: Optional[int] = _safe_int(ra.get("employee_count"))
        emp_b: Optional[int] = _safe_int(rb.get("employee_count"))
        log_ratio: Optional[float] = None
        if emp_a and emp_b and emp_a > 0 and emp_b > 0:
            log_ratio = abs(math.log(emp_a) - math.log(emp_b))

        batch.append((yr_delta, log_ratio, a, b))

    conn.executemany(
        """
        UPDATE pair_features
        SET founded_year_delta = ?,
            employee_log_ratio = ?
        WHERE record_id_a = ? AND record_id_b = ?
        """,
        batch,
    )

    elapsed = time.time() - start
    logger.info("Structured features: updated %d pairs in %.1fs", len(batch), elapsed)
    print(f"Structured features updated for {len(batch)} pairs")


def _safe_int(value: Any) -> Optional[int]:
    """
    Safely convert a value to int, returning None for null/NaN/invalid values.

    Args:
        value: Any value that might be an int, float, str, or None/NaN.

    Returns:
        Integer value or None.
    """
    if value is None:
        return None
    try:
        f = float(value)
        if math.isnan(f):
            return None
        return int(f)
    except (TypeError, ValueError):
        return None
