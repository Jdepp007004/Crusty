"""
src/ingest/wikidata.py — Wikidata company ingestion via SPARQL.

Queries the Wikidata SPARQL endpoint for business entities with at minimum a
name and country. Optional fields: website, founded year, employee count,
industry.

Authoritative for: domain, founded_year, employee_count.

Data flow:
  1. Paginate SPARQL results in batches of 10,000 (LIMIT/OFFSET).
  2. Retry up to 3 times on timeout with exponential back-off.
  3. Write raw JSON to disk; never re-fetch if cached.
  4. Parse and normalize into CanonicalRecords.
  5. Save to data/processed/wikidata.parquet.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Iterator, Optional

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from tqdm import tqdm
from urllib3.util.retry import Retry

from src.schema import CanonicalRecord, normalize_name, normalize_domain

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
WIKIDATA_RAW_DIR: Path = Path("data/raw/wikidata")
WIKIDATA_RAW_FILE: Path = WIKIDATA_RAW_DIR / "companies.json"
SPARQL_ENDPOINT: str = "https://query.wikidata.org/sparql"
HEADERS: dict[str, str] = {
    "User-Agent": "crustdata-er/1.0 research@example.com",
    "Accept": "application/json",
}

_PAGE_SIZE: int = 10_000
_MAX_RETRIES: int = 3
_RETRY_BACKOFF: int = 5  # seconds — multiplied by attempt number
_POLITE_SLEEP: float = 2.0  # seconds between paginated requests

# ---------------------------------------------------------------------------
# SPARQL query — fetches business entities with name + country (minimum)
# ---------------------------------------------------------------------------
_SPARQL_QUERY: str = """
SELECT ?company ?companyLabel ?website ?country ?countryCode
       ?founded ?employees ?industry ?industryLabel
WHERE {
  VALUES ?company {
    wd:Q312 wd:Q1780518 wd:Q90592 wd:Q37156 wd:Q1281554
    wd:Q1569603 wd:Q10987 wd:Q170301 wd:Q3220184 wd:Q380101
    wd:Q483551 wd:Q380340 wd:Q146165 wd:Q478214 wd:Q279143
    wd:Q903644 wd:Q44977 wd:Q117788 wd:Q192717 wd:Q510855
    wd:Q192852 wd:Q131510 wd:Q219635 wd:Q294482 wd:Q180816
    wd:Q14745 wd:Q215750 wd:Q131508 wd:Q210232
  }
  OPTIONAL {
    ?company wdt:P17 ?country .
    ?country wdt:P297 ?countryCode .
  }
  OPTIONAL { ?company wdt:P856 ?website . }
  OPTIONAL { ?company wdt:P571 ?founded . }
  OPTIONAL { ?company wdt:P1128 ?employees . }
  OPTIONAL { ?company wdt:P452 ?industry . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
LIMIT %d
OFFSET %d
"""


def _build_session() -> requests.Session:
    """Build a requests Session with retry logic."""
    session = requests.Session()
    retry = Retry(
        total=_MAX_RETRIES,
        backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(HEADERS)
    return session


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def run() -> pd.DataFrame:
    """
    Fetch all Wikidata company records via paginated SPARQL and return a DataFrame.

    On the first call this hits the Wikidata SPARQL endpoint (may take several
    minutes depending on result set size). On subsequent calls it reads from
    the cached JSON file and returns immediately.

    Returns:
        A :class:`pandas.DataFrame` with one row per CanonicalRecord.

    Side effects:
        - Creates ``data/raw/wikidata/`` and caches the raw SPARQL results.
        - Writes ``data/processed/wikidata.parquet``.
    """
    out_path = Path("data/processed/wikidata.parquet")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if out_path.exists():
        logger.info("Wikidata: loading from processed parquet %s", out_path)
        print(f"Wikidata: using cached parquet file at {out_path}")
        return pd.read_parquet(out_path)

    logger.info("Starting Wikidata ingestion")
    start = time.time()

    all_rows = _fetch_all()
    records = list(_parse(all_rows))
    df = _records_to_df(records)

    out_path = Path("data/processed/wikidata.parquet")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)

    elapsed = time.time() - start
    logger.info(
        "Wikidata ingestion complete: %d records in %.1fs, saved to %s",
        len(df),
        elapsed,
        out_path,
    )
    print(f"Wikidata: {len(df)} records saved to {out_path}")
    return df


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
def _fetch_all() -> list[dict[str, Any]]:
    """
    Load all SPARQL result rows, either from cache or by paginating the endpoint.

    Returns:
        A list of SPARQL result binding dicts (one per company row).
    """
    if WIKIDATA_RAW_FILE.exists():
        logger.info("Wikidata: loading from cache %s", WIKIDATA_RAW_FILE)
        print("Wikidata: using cached file")
        return json.loads(WIKIDATA_RAW_FILE.read_text(encoding="utf-8"))

    all_rows: list[dict[str, Any]] = []
    offset = 0

    while True:
        rows = _fetch_page(offset)
        if not rows:
            logger.info("Wikidata: empty page at offset %d — stopping", offset)
            break

        all_rows.extend(rows)
        logger.info("Wikidata: %d total rows fetched (offset=%d)", len(all_rows), offset)
        print(f"Wikidata: fetched {len(all_rows)} rows so far")

        if len(rows) < _PAGE_SIZE:
            break  # last page

        offset += _PAGE_SIZE
        time.sleep(_POLITE_SLEEP)

    logger.info("Wikidata: writing %d rows to cache", len(all_rows))
    WIKIDATA_RAW_FILE.write_text(
        json.dumps(all_rows, ensure_ascii=False), encoding="utf-8"
    )
    return all_rows


def _fetch_page(offset: int, retries: int = _MAX_RETRIES) -> list[dict[str, Any]]:
    """
    Fetch a single page of SPARQL results with exponential retry on failure.

    Args:
        offset: The SPARQL OFFSET value for pagination.
        retries: Maximum number of attempts before giving up.

    Returns:
        A list of SPARQL binding dicts, or an empty list on unrecoverable failure.
    """
    query = _SPARQL_QUERY % (_PAGE_SIZE, offset)
    session = _build_session()

    for attempt in range(retries):
        try:
            resp = session.get(
                SPARQL_ENDPOINT,
                params={"query": query, "format": "json"},
                timeout=90,
            )
            resp.raise_for_status()
            return resp.json()["results"]["bindings"]
        except (requests.RequestException, KeyError, json.JSONDecodeError) as exc:
            wait = _RETRY_BACKOFF * (attempt + 1)
            logger.warning(
                "Wikidata page offset=%d attempt %d/%d failed: %s — retrying in %ds",
                offset,
                attempt + 1,
                retries,
                exc,
                wait,
            )
            print(f"Wikidata page {offset} attempt {attempt + 1} failed: {exc}")
            time.sleep(wait)

    logger.error("Wikidata: page at offset=%d failed after %d retries", offset, retries)
    return []


def _parse(rows: list[dict[str, Any]]) -> Iterator[CanonicalRecord]:
    """
    Convert SPARQL result bindings into :class:`CanonicalRecord` instances.

    De-duplicates by QID (takes the first occurrence of each entity).
    Skips rows with missing QID or unnamed entities (label starts with ``Q``).

    Args:
        rows: A list of SPARQL result binding dicts.

    Yields:
        :class:`CanonicalRecord` for each valid, unique company entity.
    """
    seen_qids: set[str] = set()

    for row in tqdm(rows, desc="Wikidata parsing"):
        uri: str = row.get("company", {}).get("value", "")
        qid: Optional[str] = uri.split("/")[-1] if uri else None
        if not qid or qid in seen_qids:
            continue
        seen_qids.add(qid)

        name_raw: str = row.get("companyLabel", {}).get("value", "")
        if not name_raw or name_raw.startswith("Q"):
            # Skip unnamed entities (Wikidata returns QID as label when no English label)
            continue

        website: Optional[str] = row.get("website", {}).get("value")
        country_code: Optional[str] = row.get("countryCode", {}).get("value")

        # Parse founded year from ISO 8601 datetime string
        founded_str: str = row.get("founded", {}).get("value", "")
        founded_year: Optional[int] = None
        if founded_str:
            try:
                founded_year = int(founded_str[:4])
            except (ValueError, IndexError):
                pass

        # Parse employee count
        emp_str: str = row.get("employees", {}).get("value", "")
        employee_count: Optional[int] = None
        if emp_str:
            try:
                employee_count = int(float(emp_str))
            except (ValueError, TypeError):
                pass

        # Validate employee count sanity (no negative or implausibly large values)
        if employee_count is not None and (employee_count < 0 or employee_count > 5_000_000):
            employee_count = None

        domain: Optional[str] = normalize_domain(website) if website else None

        try:
            yield CanonicalRecord(
                record_id=f"wikidata_{qid}",
                source="wikidata",
                name_raw=name_raw,
                name_normalized=normalize_name(name_raw),
                source_id=qid,
                domain=domain,
                country=country_code.upper() if country_code else None,
                city=None,
                sic_code=None,
                founded_year=founded_year,
                employee_count=employee_count,
                ticker=None,
                description=None,
                state=None,
            )
        except ValueError as exc:
            logger.debug("Skipping invalid Wikidata record qid=%s: %s", qid, exc)


def _records_to_df(records: list[CanonicalRecord]) -> pd.DataFrame:
    """
    Convert a list of CanonicalRecord instances to a pandas DataFrame.

    Args:
        records: List of :class:`CanonicalRecord` instances.

    Returns:
        A :class:`pandas.DataFrame` with one row per record.
    """
    return pd.DataFrame([vars(r) for r in records])
