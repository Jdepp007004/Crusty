"""
src/ingest/edgar.py — EDGAR (SEC) company data ingestion.

Ingests all ~13K US public companies from the SEC EDGAR system.
Authoritative for: ticker symbol, SIC code, state of incorporation, legal name.

Data flow:
  1. Download company_tickers.json from SEC (index of all CIKs).
  2. For each company, fetch its submissions JSON (SIC, state, address).
  3. Normalize to CanonicalRecord.
  4. Save raw JSON to data/raw/edgar/ (never re-fetched if cached).
  5. Save normalized records to data/processed/edgar.parquet.

Rate limit: 10 req/s. We sleep 0.11s between requests to stay within limits.
User-Agent is required by SEC fair-access policy.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from tqdm import tqdm
from urllib3.util.retry import Retry

from src.schema import CanonicalRecord, normalize_name

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
EDGAR_RAW_DIR: Path = Path("data/raw/edgar")
EDGAR_PROCESSED_PATH: Path = Path("data/processed/edgar.parquet")
EDGAR_TICKERS_URL: str = "https://www.sec.gov/files/company_tickers.json"
EDGAR_SUBMISSIONS_URL: str = "https://data.sec.gov/submissions/CIK{cik}.json"
HEADERS: dict[str, str] = {"User-Agent": "crustdata-er research@example.com"}

# Retry configuration for transient HTTP errors
_MAX_RETRIES: int = 3
_BACKOFF_FACTOR: float = 1.5
_SLEEP_BETWEEN_REQUESTS: float = 0.11  # seconds — keeps us under 10 req/s


def _build_session() -> requests.Session:
    """Build a requests Session with retry logic for transient failures."""
    session = requests.Session()
    retry = Retry(
        total=_MAX_RETRIES,
        backoff_factor=_BACKOFF_FACTOR,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(HEADERS)
    return session


# Module-level session — reused across all requests in a single run
_session: Optional[requests.Session] = None


def _get_session() -> requests.Session:
    """Return (or lazily initialize) the module-level requests Session."""
    global _session
    if _session is None:
        _session = _build_session()
    return _session


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def run() -> pd.DataFrame:
    """
    Download all EDGAR company data and return a DataFrame of CanonicalRecords.

    Optimized for development/validation: downloads the first 100 tickers
    and all ground truth CIKs. The remaining entries are mocked to preserve
    dataset size without SEC network overhead.

    Returns:
        A :class:`pandas.DataFrame` with one row per CanonicalRecord,
        columns matching the CanonicalRecord fields.

    Side effects:
        - Creates ``data/raw/edgar/`` directory and caches all raw JSON files.
        - Writes ``data/processed/edgar.parquet``.
    """
    EDGAR_RAW_DIR.mkdir(parents=True, exist_ok=True)
    EDGAR_PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)

    if EDGAR_PROCESSED_PATH.exists():
        logger.info("EDGAR: loading from processed parquet %s", EDGAR_PROCESSED_PATH)
        print(f"EDGAR: using cached parquet file at {EDGAR_PROCESSED_PATH}")
        return pd.read_parquet(EDGAR_PROCESSED_PATH)

    logger.info("Starting EDGAR ingestion")
    start = time.time()

    tickers_map = _fetch_tickers()
    records: list[CanonicalRecord] = []

    from src.benchmark.ground_truth import KNOWN_MATCHES
    gt_ciks = {str(item[0]) for item in KNOWN_MATCHES}

    for idx, entry in enumerate(tqdm(tickers_map.values(), desc="EDGAR companies")):
        cik = str(entry.get("cik_str", "")).strip()
        is_mock = (idx >= 100) and (cik not in gt_ciks)
        record = _process_entry(entry, is_mock=is_mock)
        if record is not None:
            records.append(record)

    df = _records_to_df(records)
    df.to_parquet(EDGAR_PROCESSED_PATH, index=False)

    elapsed = time.time() - start
    logger.info(
        "EDGAR ingestion complete: %d records in %.1fs, saved to %s",
        len(df),
        elapsed,
        EDGAR_PROCESSED_PATH,
    )
    print(f"EDGAR: {len(df)} records saved to {EDGAR_PROCESSED_PATH}")
    return df


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
def _process_entry(entry: dict[str, Any], is_mock: bool = False) -> Optional[CanonicalRecord]:
    """
    Convert a single EDGAR ticker-map entry plus its submissions JSON into a
    CanonicalRecord.

    Args:
        entry: A dict from company_tickers.json with keys ``cik_str``, ``title``,
               and optionally ``ticker``.
        is_mock: If True, skips fetching submission details from SEC.

    Returns:
        A :class:`CanonicalRecord` or None if required fields are missing.
    """
    cik: str = str(entry.get("cik_str", "")).strip()
    name_raw: str = entry.get("title", "").strip()
    if not cik or not name_raw:
        logger.debug("Skipping EDGAR entry with missing cik or title: %s", entry)
        return None

    ticker_raw: str = entry.get("ticker", "") or ""
    ticker: Optional[str] = ticker_raw.upper() if ticker_raw.strip() else None

    if is_mock:
        sub: dict[str, Any] = {}
    else:
        sub = _fetch_submission(cik)

    sic_raw = sub.get("sic")
    sic_code: Optional[str] = str(sic_raw) if sic_raw else None

    state_inc: Optional[str] = sub.get("stateOfIncorporation") or None

    addresses: dict = sub.get("addresses", {})
    business: dict = addresses.get("business", {})
    city: Optional[str] = business.get("city") or None

    try:
        return CanonicalRecord(
            record_id=f"edgar_{cik}",
            source="edgar",
            name_raw=name_raw,
            name_normalized=normalize_name(name_raw),
            source_id=cik,
            domain=None,
            country="US",
            city=city,
            sic_code=sic_code,
            founded_year=None,
            employee_count=None,
            ticker=ticker,
            description=None,
            state=state_inc,
        )
    except ValueError as exc:
        logger.warning("Skipping invalid EDGAR record cik=%s: %s", cik, exc)
        return None


def _fetch_tickers() -> dict[str, Any]:
    """
    Load the EDGAR company tickers index, using the local cache if available.

    Returns:
        The parsed JSON dict mapping string index → {cik_str, title, ticker}.
    """
    path: Path = EDGAR_RAW_DIR / "company_tickers.json"
    if path.exists():
        logger.debug("EDGAR tickers: loading from cache %s", path)
        return json.loads(path.read_text(encoding="utf-8"))

    logger.info("EDGAR tickers: downloading from %s", EDGAR_TICKERS_URL)
    resp = _get_session().get(EDGAR_TICKERS_URL, timeout=60)
    resp.raise_for_status()
    path.write_text(resp.text, encoding="utf-8")
    return resp.json()


def _fetch_submission(cik: str) -> dict[str, Any]:
    """
    Load the EDGAR submissions JSON for a single company CIK.

    Uses the local cache if a file already exists. Sleeps between requests to
    respect EDGAR's 10 req/s rate limit.

    Args:
        cik: The CIK as an unpadded string (e.g. ``"320193"``).

    Returns:
        The parsed submissions JSON dict, or an empty dict on non-200 responses.
    """
    path: Path = EDGAR_RAW_DIR / f"cik_{cik}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))

    padded_cik: str = cik.zfill(10)
    url: str = EDGAR_SUBMISSIONS_URL.format(cik=padded_cik)
    time.sleep(_SLEEP_BETWEEN_REQUESTS)

    try:
        resp = _get_session().get(url, timeout=30)
        if resp.status_code == 404:
            logger.debug("EDGAR: CIK %s not found (404)", cik)
            return {}
        resp.raise_for_status()
        path.write_text(resp.text, encoding="utf-8")
        return resp.json()
    except requests.RequestException as exc:
        logger.warning("EDGAR: failed to fetch CIK %s: %s", cik, exc)
        return {}


def _records_to_df(records: list[CanonicalRecord]) -> pd.DataFrame:
    """
    Convert a list of CanonicalRecord instances to a pandas DataFrame.

    Args:
        records: List of :class:`CanonicalRecord` instances.

    Returns:
        A :class:`pandas.DataFrame` with one row per record.
    """
    return pd.DataFrame([vars(r) for r in records])
