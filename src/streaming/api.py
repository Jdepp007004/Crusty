"""
src/streaming/api.py — FastAPI service for real-time entity resolution.

Exposes two endpoints:
  - POST /resolve — resolve a new company record against the indexed entity set
  - GET  /health  — health check and index size

The IncrementalResolver is initialized once at startup and kept warm in memory.
All subsequent /resolve calls reuse the same resolver instance (including its
LSH index, embedding map, and cluster state).

STARTUP
-------
On first startup with no existing data:
  - ``records`` table is empty → resolver is initialized with an empty index.
  - Subsequent /resolve calls still work (all become new singletons).

On startup after a full pipeline run:
  - All records are loaded from DuckDB.
  - Resolver builds its index (~10–30s depending on dataset size).
  - /resolve requests are then served in <500ms p95.
"""

from __future__ import annotations

import logging
import uuid
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

app = FastAPI(
    title="B2B Entity Resolution API",
    description=(
        "Real-time company entity resolution against EDGAR, GLEIF, and Wikidata entities. "
        "POST /resolve to match a new company record against the existing entity set."
    ),
    version="1.0.0",
)

# Module-level singletons — initialized on startup
_resolver = None
_df_all = None


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------
class RecordInput(BaseModel):
    """Input schema for the /resolve endpoint."""

    source: str = Field(..., description="Source system name (e.g. 'edgar', 'gleif', 'test')")
    name_raw: str = Field(..., description="Raw company name as it appears in the source")
    domain: Optional[str] = Field(None, description="Website domain (optional)")
    country: Optional[str] = Field(None, description="ISO 3166-1 alpha-2 country code")
    city: Optional[str] = Field(None, description="City name")
    sic_code: Optional[str] = Field(None, description="SIC code string (e.g. '3571')")
    founded_year: Optional[int] = Field(None, description="4-digit founding year")
    employee_count: Optional[int] = Field(None, description="Known headcount")
    ticker: Optional[str] = Field(None, description="Stock exchange ticker symbol")
    description: Optional[str] = Field(None, description="Short company description")
    state: Optional[str] = Field(None, description="US state abbreviation (e.g. 'CA')")


class ResolveResponse(BaseModel):
    """Response schema for the /resolve endpoint."""

    matched: bool
    cluster_id: Optional[str]
    match_probability: float
    latency_ms: float
    candidate_count: int


class HealthResponse(BaseModel):
    """Response schema for the /health endpoint."""

    status: str
    records_indexed: int


# ---------------------------------------------------------------------------
# Lifecycle events
# ---------------------------------------------------------------------------
@app.on_event("startup")
def startup() -> None:
    """
    Initialize the IncrementalResolver on server startup.

    Loads all records from the DuckDB database and builds the in-memory index.
    If no records exist yet, initializes with an empty index (still functional).
    """
    global _resolver, _df_all
    from src.db import get_conn
    from src.streaming.incremental import IncrementalResolver

    logger.info("API startup: loading records from DuckDB")
    try:
        conn = get_conn()
        _df_all = conn.execute("SELECT * FROM records").df()
        logger.info("API startup: %d records loaded", len(_df_all))
        _resolver = IncrementalResolver(_df_all, match_threshold=0.72)
        logger.info("API startup: IncrementalResolver ready")
    except Exception as exc:
        logger.error("API startup failed: %s", exc)
        raise


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.post("/resolve", response_model=ResolveResponse)
def resolve_record(record: RecordInput) -> ResolveResponse:
    """
    Resolve a new company record against the indexed entity set.

    Normalizes the input, builds a CanonicalRecord, and delegates to the
    IncrementalResolver. Returns match result including cluster ID, probability,
    and latency.

    Args:
        record: Input record fields. Only ``source`` and ``name_raw`` are required.

    Returns:
        A :class:`ResolveResponse` with match details.

    Raises:
        HTTPException 503: If the resolver has not been initialized.
        HTTPException 422: If input validation fails (handled by Pydantic).
    """
    from src.schema import CanonicalRecord, normalize_domain, normalize_name

    if _resolver is None:
        raise HTTPException(status_code=503, detail="Resolver not initialized")

    canonical = CanonicalRecord(
        record_id=f"{record.source}_{uuid.uuid4().hex[:8]}",
        source=record.source,
        name_raw=record.name_raw,
        name_normalized=normalize_name(record.name_raw),
        source_id=uuid.uuid4().hex[:8],
        domain=normalize_domain(record.domain) if record.domain else None,
        country=record.country,
        city=record.city,
        sic_code=record.sic_code,
        founded_year=record.founded_year,
        employee_count=record.employee_count,
        ticker=record.ticker,
        description=record.description,
        state=record.state,
    )

    result = _resolver.resolve(canonical)
    return ResolveResponse(**result)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """
    Health check endpoint.

    Returns the server status and the number of records currently indexed
    in the resolver.

    Returns:
        A :class:`HealthResponse` indicating server readiness.
    """
    records_indexed: int = len(_df_all) if _df_all is not None else 0
    return HealthResponse(status="ok", records_indexed=records_indexed)
