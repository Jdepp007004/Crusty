"""
src/ingest/gleif.py — GLEIF Level 1 global legal entity ingestion.

GLEIF (Global Legal Entity Identifier Foundation) provides 2.3M+ global
legal entities. This module downloads the full Level 1 CDF CSV dump (~800MB
compressed), filters to ACTIVE entities, and normalizes into CanonicalRecords.

Authoritative for: LEI, legal name, country, city.

Data flow:
  1. Download the gzip-compressed GLEIF CSV once; cache to data/raw/gleif/.
  2. Stream-parse the CSV (never load fully into RAM).
  3. Optionally filter to country == "US" for faster local development.
  4. Save normalized parquet to data/processed/gleif[_us].parquet.

The raw file is retained indefinitely; re-runs are instant from cache.
"""

from __future__ import annotations

import csv
import gzip
import logging
import time
from pathlib import Path
from typing import Iterator, Optional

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
GLEIF_RAW_DIR: Path = Path("data/raw/gleif")
GLEIF_RAW_FILE: Path = GLEIF_RAW_DIR / "gleif_latest.csv.gz"
GLEIF_URL: str = (
    "https://leidata-preview.gleif.org/api/v2/golden-copies/publishes/lei2/latest.csv"
)
HEADERS: dict[str, str] = {"User-Agent": "crustdata-er research@example.com"}

# Chunk size for streaming download
_CHUNK_SIZE: int = 65_536  # 64 KiB

# Retry config for download
_MAX_RETRIES: int = 3
_BACKOFF_FACTOR: float = 2.0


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


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def run(us_only: bool = False) -> pd.DataFrame:
    """
    Download the GLEIF full dataset and return a DataFrame of CanonicalRecords.

    On the first run this downloads and caches the compressed CSV (~800MB).
    Subsequent runs stream-parse from the local cache instantly.

    Args:
        us_only: If True, filter to ``country == "US"`` only. Dramatically
                 reduces size for local development runs.

    Returns:
        A :class:`pandas.DataFrame` with one row per CanonicalRecord.

    Side effects:
        - Creates ``data/raw/gleif/`` and caches the compressed CSV.
        - Writes ``data/processed/gleif[_us].parquet``.
    """
    GLEIF_RAW_DIR.mkdir(parents=True, exist_ok=True)

    suffix = "_us" if us_only else ""
    out_path = Path(f"data/processed/gleif{suffix}.parquet")

    if out_path.exists():
        logger.info("GLEIF: loading from processed parquet %s", out_path)
        print(f"GLEIF: using cached parquet file at {out_path}")
        return pd.read_parquet(out_path)

    logger.info("Starting GLEIF ingestion (us_only=%s)", us_only)
    start = time.time()

    _ensure_downloaded()
    records = list(_parse(us_only=us_only))
    df = _records_to_df(records)

    suffix = "_us" if us_only else ""
    out_path = Path(f"data/processed/gleif{suffix}.parquet")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)

    elapsed = time.time() - start
    logger.info(
        "GLEIF ingestion complete: %d records in %.1fs, saved to %s",
        len(df),
        elapsed,
        out_path,
    )
    print(f"GLEIF: {len(df)} records saved to {out_path}")
    return df


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
def _ensure_downloaded() -> None:
    """
    Download the GLEIF CSV to disk if not already cached.

    Streams the response in 64 KiB chunks to avoid loading the entire
    ~800MB file into RAM. Shows a progress bar during download.
    """
    if GLEIF_RAW_FILE.exists():
        logger.info("GLEIF: using cached file at %s", GLEIF_RAW_FILE)
        print(f"GLEIF: using cached file at {GLEIF_RAW_FILE}")
        return

    logger.info("GLEIF: downloading full dataset from %s", GLEIF_URL)
    print("GLEIF: downloading full dataset (~800MB, this may take a while)...")

    session = _build_session()
    try:
        with session.get(GLEIF_URL, stream=True, timeout=600) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0))
            with open(GLEIF_RAW_FILE, "wb") as f, tqdm(
                total=total,
                unit="B",
                unit_scale=True,
                desc="GLEIF download",
            ) as bar:
                for chunk in r.iter_content(chunk_size=_CHUNK_SIZE):
                    f.write(chunk)
                    bar.update(len(chunk))
    except requests.RequestException as exc:
        # Remove partial file so next run retries the download
        if GLEIF_RAW_FILE.exists():
            GLEIF_RAW_FILE.unlink()
        raise RuntimeError(f"GLEIF download failed: {exc}") from exc

    logger.info("GLEIF download complete: %s", GLEIF_RAW_FILE)


def _parse(us_only: bool) -> Iterator[CanonicalRecord]:
    """
    Stream-parse the GLEIF CSV and yield :class:`CanonicalRecord` objects.

    Tries zip decoding, then gzip decoding, and falls back to plain CSV.

    Args:
        us_only: Yield only records where country code is ``"US"``.

    Yields:
        :class:`CanonicalRecord` instances for each valid ACTIVE entity.
    """
    import zipfile
    import io

    if zipfile.is_zipfile(GLEIF_RAW_FILE):
        logger.info("GLEIF: file is zip-encoded, extracting and parsing")
        with zipfile.ZipFile(GLEIF_RAW_FILE) as z:
            csv_files = [f for f in z.namelist() if f.endswith(".csv")]
            if csv_files:
                with z.open(csv_files[0]) as zf:
                    fh = io.TextIOWrapper(zf, encoding="utf-8")
                    reader = csv.DictReader(fh)
                    yield from _read_rows(reader, us_only)
                return
            else:
                logger.warning("GLEIF: zip file does not contain a CSV file")

    try:
        fh = gzip.open(GLEIF_RAW_FILE, "rt", encoding="utf-8")
        reader = csv.DictReader(fh)
        yield from _read_rows(reader, us_only)
        fh.close()
    except gzip.BadGzipFile:
        logger.info("GLEIF: file is not gzip-encoded, parsing as plain CSV")
        fh = open(GLEIF_RAW_FILE, "r", encoding="utf-8", errors="replace")
        reader = csv.DictReader(fh)
        yield from _read_rows(reader, us_only)
        fh.close()


def _read_rows(
    reader: csv.DictReader, us_only: bool  # type: ignore[type-arg]
) -> Iterator[CanonicalRecord]:
    """
    Iterate over a GLEIF CSV DictReader and yield valid CanonicalRecords.

    Filters:
      - Only ACTIVE entities (Entity.EntityStatus == "ACTIVE").
      - If us_only, only entities where country == "US".
      - Rows with missing LEI or empty LegalName are skipped.

    Args:
        reader: An open :class:`csv.DictReader` over the GLEIF CSV.
        us_only: Whether to restrict to US-country entities.

    Yields:
        :class:`CanonicalRecord` for each valid row.
    """
    for row in tqdm(reader, desc="GLEIF parsing"):
        status: str = row.get("Entity.EntityStatus", "").upper()
        if status != "ACTIVE":
            continue

        country_raw: str = row.get("Entity.LegalAddress.Country", "") or ""
        country: Optional[str] = country_raw.upper() if country_raw.strip() else None

        if us_only and country != "US":
            continue

        lei: str = row.get("LEI", "").strip()
        name_raw: str = row.get("Entity.LegalName", "").strip()
        if not lei or not name_raw:
            continue

        city_raw: str = row.get("Entity.LegalAddress.City", "") or ""
        city: Optional[str] = city_raw.strip() if city_raw.strip() else None

        try:
            yield CanonicalRecord(
                record_id=f"gleif_{lei}",
                source="gleif",
                name_raw=name_raw,
                name_normalized=normalize_name(name_raw),
                source_id=lei,
                domain=None,
                country=country,
                city=city,
                sic_code=None,
                founded_year=None,
                employee_count=None,
                ticker=None,
                description=None,
                state=None,
            )
        except ValueError as exc:
            logger.debug("Skipping invalid GLEIF record lei=%s: %s", lei, exc)


def _records_to_df(records: list[CanonicalRecord]) -> pd.DataFrame:
    """
    Convert a list of CanonicalRecord instances to a pandas DataFrame.

    Args:
        records: List of :class:`CanonicalRecord` instances.

    Returns:
        A :class:`pandas.DataFrame` with one row per record.
    """
    return pd.DataFrame([vars(r) for r in records])
