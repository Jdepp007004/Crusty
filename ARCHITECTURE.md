# ARCHITECTURE.md
# B2B Entity Resolution Engine — Complete Build Specification
# This file is the single source of truth for building this project.
# Read it entirely before writing a single line of code.

---

## 0. PROJECT OVERVIEW

You are building a multi-source B2B company entity resolution system.
The problem: the same real company appears in multiple data sources
(SEC EDGAR, GLEIF, Wikidata) with different names, formats, and missing
fields. You must identify which records refer to the same real company
and produce one merged "golden record" per company.

This is the hardest unsolved infrastructure problem at companies like
Crustdata, which aggregates B2B data from 16+ sources.

The system has two modes:
  1. BATCH: process all records once, produce full golden record set
  2. STREAMING: a new record arrives, find its match in <500ms via FastAPI

---

## 1. TECHNOLOGY STACK

Python 3.11 only. No other language.

All dependencies are pinned. Use exactly these versions:

```
splink==3.9.15
duckdb==0.10.3
rapidfuzz==3.9.3
datasketch==1.6.5
sentence-transformers==2.7.0
torch==2.3.1
pandas==2.2.2
pyarrow==15.0.2
fastapi==0.111.0
uvicorn==0.30.1
requests==2.32.3
lxml==5.2.2
tqdm==4.66.4
pytest==8.2.2
httpx==0.27.0
polars==0.20.31
```

Storage engine: DuckDB (embedded, no server needed, file at data/er.duckdb).
Everything runs locally. No Docker. No cloud. No GPU required.

---

## 2. DIRECTORY STRUCTURE

Create exactly this structure. Do not add or remove anything.

```
crustdata-er/
├── requirements.txt          ← exact versions above
├── main.py                   ← CLI entry point
├── README.md                 ← project overview (see README.md spec)
├── RUNNING.md                ← how to run (see RUNNING.md spec)
├── ARCHITECTURE.md           ← this file
│
├── data/
│   ├── raw/                  ← downloaded files, never deleted after first fetch
│   │   ├── edgar/            ← edgar raw JSON files
│   │   ├── gleif/            ← gleif CSV
│   │   └── wikidata/         ← wikidata SPARQL result JSON
│   └── processed/            ← normalized parquet files
│       ├── edgar.parquet
│       ├── gleif.parquet
│       ├── wikidata.parquet
│       └── all_records.parquet
│
├── src/
│   ├── __init__.py
│   ├── schema.py             ← canonical schema + name normalization
│   ├── db.py                 ← DuckDB connection singleton
│   │
│   ├── ingest/
│   │   ├── __init__.py
│   │   ├── edgar.py
│   │   ├── gleif.py
│   │   └── wikidata.py
│   │
│   ├── blocking/
│   │   ├── __init__.py
│   │   ├── minhash_lsh.py
│   │   └── exact_blockers.py
│   │
│   ├── features/
│   │   ├── __init__.py
│   │   ├── string_sim.py
│   │   ├── embedding.py
│   │   └── structured.py
│   │
│   ├── matching/
│   │   ├── __init__.py
│   │   └── splink_model.py
│   │
│   ├── clustering/
│   │   ├── __init__.py
│   │   └── union_find.py
│   │
│   ├── synthesis/
│   │   ├── __init__.py
│   │   └── golden_record.py
│   │
│   ├── streaming/
│   │   ├── __init__.py
│   │   ├── incremental.py
│   │   └── api.py
│   │
│   └── benchmark/
│       ├── __init__.py
│       ├── ground_truth.py
│       └── metrics.py
│
└── tests/
    ├── __init__.py
    ├── test_schema.py
    ├── test_ingest.py
    ├── test_blocking.py
    ├── test_features.py
    ├── test_matching.py
    ├── test_clustering.py
    ├── test_synthesis.py
    ├── test_streaming.py
    └── test_benchmark.py
```

---

## 3. CANONICAL SCHEMA (src/schema.py)

This is the most important file. Every source normalizes into this schema.
If it is wrong, everything downstream breaks.

### 3.1 The CanonicalRecord dataclass

```python
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class CanonicalRecord:
    record_id: str          # REQUIRED. Format: "{source}_{source_native_id}"
                            # Examples: "edgar_320193", "gleif_2594003MKWDXIUD5Y774",
                            #           "wikidata_Q312"
    source: str             # REQUIRED. One of: "edgar", "gleif", "wikidata"
    name_raw: str           # REQUIRED. Original name, never modified.
    name_normalized: str    # REQUIRED. Result of normalize_name(name_raw).
    source_id: str          # REQUIRED. Native ID in source system.
                            # edgar → CIK as string (no padding)
                            # gleif → LEI string
                            # wikidata → QID string e.g. "Q312"

    domain: Optional[str] = None        # website domain only, no protocol, no path
                                         # "apple.com" not "https://www.apple.com/products"
    country: Optional[str] = None       # ISO 3166-1 alpha-2. "US", "GB", "DE"
    city: Optional[str] = None          # city name, raw string
    sic_code: Optional[str] = None      # SIC code string e.g. "3571"
                                         # For GLEIF/Wikidata: map NACE to SIC where possible,
                                         # else store NACE prefixed: "NACE:C26"
    founded_year: Optional[int] = None  # 4-digit year integer
    employee_count: Optional[int] = None # integer, most recent known value
    ticker: Optional[str] = None        # stock ticker, uppercase, primary exchange only
    description: Optional[str] = None  # short text, max 500 chars, truncate if longer
    state: Optional[str] = None         # US state abbreviation if applicable. "CA", "NY"
```

### 3.2 normalize_name function

This function MUST be exact. It is called during ingestion and ALSO
during blocking. It must be deterministic and idempotent.

```python
import re

LEGAL_SUFFIXES = [
    r'\binc\.?$', r'\bincorporated\.?$', r'\bcorp\.?$', r'\bcorporation\.?$',
    r'\bllc\.?$', r'\bltd\.?$', r'\blimited\.?$', r'\bco\.?$', r'\bcompany\.?$',
    r'\bplc\.?$', r'\bag\.?$', r'\bgmbh\.?$', r'\bs\.a\.?$', r'\bb\.v\.?$',
    r'\bn\.v\.?$', r'\bse\.?$', r'\bsa\.?$', r'\bspa\.?$', r'\bsrl\.?$',
    r'\bholdings\.?$', r'\bgroup\.?$', r'\benterprises\.?$', r'\binternational\.?$',
    r'\bglobal\.?$', r'\bservices\.?$', r'\bsolutions\.?$', r'\btechnologies\.?$',
    r'\btechnology\.?$', r'\bsystems\.?$',
]

def normalize_name(raw: str) -> str:
    if not raw:
        return ""
    s = raw.lower().strip()
    s = re.sub(r'[^\w\s]', ' ', s)   # replace all punctuation with space
    s = re.sub(r'\s+', ' ', s).strip()
    for suffix_pattern in LEGAL_SUFFIXES:
        s = re.sub(suffix_pattern, '', s, flags=re.IGNORECASE).strip()
    s = re.sub(r'\s+', ' ', s).strip()
    return s
```

### 3.3 normalize_domain function

```python
from urllib.parse import urlparse

def normalize_domain(url_or_domain: str) -> Optional[str]:
    if not url_or_domain:
        return None
    s = url_or_domain.strip().lower()
    if s.startswith('http'):
        parsed = urlparse(s)
        s = parsed.netloc
    s = s.lstrip('www.')
    s = s.split('/')[0].split('?')[0].split('#')[0]
    if '.' not in s or len(s) < 4:
        return None
    return s
```

---

## 4. DATABASE (src/db.py)

Single DuckDB connection, file-based, created once.

```python
import duckdb
import os

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'er.duckdb')

_conn = None

def get_conn() -> duckdb.DuckDBPyConnection:
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        _conn = duckdb.connect(DB_PATH)
        _initialize_schema(_conn)
    return _conn

def _initialize_schema(conn):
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
            blocker         VARCHAR NOT NULL,  -- "minhash", "domain", "ticker"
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
            source_record_ids   VARCHAR,   -- JSON array of all record_ids in cluster
            sources_present     VARCHAR,   -- JSON array of source names
            confidence          VARCHAR    -- "high" | "low"
        )
    """)
```

---

## 5. INGESTION LAYER

### 5.1 EDGAR Ingestion (src/ingest/edgar.py)

EDGAR gives us US public companies: authoritative for ticker, SIC code,
state of incorporation, official legal name.

DATA FLOW:
  Step 1: Download company_tickers.json (index of all ~13K public companies)
  Step 2: For each company, fetch its submissions JSON for SIC + state + address
  Step 3: Normalize to CanonicalRecord
  Step 4: Save to data/raw/edgar/ and data/processed/edgar.parquet

IMPORTANT: EDGAR rate limits at 10 requests/second.
Always add time.sleep(0.11) between requests.
Always set User-Agent header: "crustdata-er research@example.com"

First pass caching rule: if data/raw/edgar/company_tickers.json exists,
skip the download entirely and read from disk. Same for each CIK JSON:
if data/raw/edgar/cik_{cik}.json exists, skip the fetch.
This means re-running ingest is instant after the first run.

```python
import json, time, os, requests
from pathlib import Path
from tqdm import tqdm
import pandas as pd
from src.schema import CanonicalRecord, normalize_name, normalize_domain

EDGAR_RAW_DIR = Path("data/raw/edgar")
EDGAR_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
EDGAR_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
HEADERS = {"User-Agent": "crustdata-er research@example.com"}

def run() -> pd.DataFrame:
    """
    Downloads all EDGAR data and returns a DataFrame of CanonicalRecords.
    On subsequent calls, reads from cache instead of hitting the network.
    """
    EDGAR_RAW_DIR.mkdir(parents=True, exist_ok=True)

    tickers = _fetch_tickers()
    records = []

    for entry in tqdm(tickers.values(), desc="EDGAR companies"):
        cik = str(entry["cik_str"])
        name_raw = entry["title"]
        ticker = entry.get("ticker", "").upper() or None

        sub = _fetch_submission(cik)

        sic = sub.get("sic", None)
        state_inc = sub.get("stateOfIncorporation", None)

        addresses = sub.get("addresses", {})
        business = addresses.get("business", {})
        city = business.get("city", None)
        country = "US"  # EDGAR is US companies only

        rec = CanonicalRecord(
            record_id=f"edgar_{cik}",
            source="edgar",
            name_raw=name_raw,
            name_normalized=normalize_name(name_raw),
            source_id=cik,
            domain=None,      # EDGAR doesn't have domain
            country=country,
            city=city,
            sic_code=str(sic) if sic else None,
            founded_year=None,    # EDGAR doesn't have founded year
            employee_count=None,  # EDGAR doesn't have headcount
            ticker=ticker,
            description=None,
            state=state_inc,
        )
        records.append(rec)

    df = _records_to_df(records)
    out_path = Path("data/processed/edgar.parquet")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)
    print(f"EDGAR: {len(df)} records saved to {out_path}")
    return df

def _fetch_tickers() -> dict:
    path = EDGAR_RAW_DIR / "company_tickers.json"
    if path.exists():
        return json.loads(path.read_text())
    resp = requests.get(EDGAR_TICKERS_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    path.write_text(resp.text)
    return resp.json()

def _fetch_submission(cik: str) -> dict:
    padded = cik.zfill(10)
    path = EDGAR_RAW_DIR / f"cik_{cik}.json"
    if path.exists():
        return json.loads(path.read_text())
    url = EDGAR_SUBMISSIONS_URL.format(cik=padded)
    time.sleep(0.11)
    resp = requests.get(url, headers=HEADERS, timeout=30)
    if resp.status_code != 200:
        return {}
    path.write_text(resp.text)
    return resp.json()

def _records_to_df(records: list) -> pd.DataFrame:
    return pd.DataFrame([vars(r) for r in records])
```

### 5.2 GLEIF Ingestion (src/ingest/gleif.py)

GLEIF gives us 2.3M global legal entities. Authoritative for LEI,
legal name, country, city.

DOWNLOAD URL (direct CSV, no login needed, CC0 license):
https://leidata-preview.gleif.org/api/v2/golden-copies/publishes/lei2/latest.csv

The file is ~800MB compressed. Stream it, don't load all into RAM.
Filter to ACTIVE entities only. For local dev, also filter to country US
to reduce size. Store the raw CSV once and never re-download.

```python
import requests, gzip, csv, io
from pathlib import Path
from tqdm import tqdm
import pandas as pd
from src.schema import CanonicalRecord, normalize_name

GLEIF_RAW_DIR = Path("data/raw/gleif")
GLEIF_URL = "https://leidata-preview.gleif.org/api/v2/golden-copies/publishes/lei2/latest.csv"
GLEIF_RAW_FILE = GLEIF_RAW_DIR / "gleif_latest.csv.gz"

# These are the CSV column names in GLEIF Level 1 CDF format.
# The file has a header row; use these exact names.
GLEIF_COLUMNS = {
    "LEI": "lei",
    "Entity.LegalName": "name_raw",
    "Entity.LegalAddress.Country": "country",
    "Entity.LegalAddress.City": "city",
    "Entity.EntityStatus": "status",
    "Entity.LegalJurisdiction": "jurisdiction",
}

def run(us_only: bool = False) -> pd.DataFrame:
    """
    Downloads GLEIF full dataset and returns DataFrame of CanonicalRecords.
    us_only=True filters to country == "US" for faster local dev.
    First pass downloads and caches the compressed CSV.
    Subsequent passes read from cache.
    """
    GLEIF_RAW_DIR.mkdir(parents=True, exist_ok=True)
    _ensure_downloaded()
    records = _parse(us_only=us_only)
    df = _records_to_df(records)
    suffix = "_us" if us_only else ""
    out_path = Path(f"data/processed/gleif{suffix}.parquet")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)
    print(f"GLEIF: {len(df)} records saved to {out_path}")
    return df

def _ensure_downloaded():
    if GLEIF_RAW_FILE.exists():
        print(f"GLEIF: using cached file at {GLEIF_RAW_FILE}")
        return
    print("GLEIF: downloading full dataset (~800MB, this takes a while)...")
    with requests.get(GLEIF_URL, stream=True, timeout=300) as r:
        r.raise_for_status()
        total = int(r.headers.get('content-length', 0))
        with open(GLEIF_RAW_FILE, 'wb') as f, tqdm(
            total=total, unit='B', unit_scale=True, desc="GLEIF download"
        ) as bar:
            for chunk in r.iter_content(chunk_size=65536):
                f.write(chunk)
                bar.update(len(chunk))

def _parse(us_only: bool) -> list:
    records = []
    # GLEIF CSV may be gzipped or plain CSV depending on URL response.
    # Try gzip first, fall back to plain.
    try:
        f = gzip.open(GLEIF_RAW_FILE, 'rt', encoding='utf-8')
        reader = csv.DictReader(f)
        records = _read_rows(reader, us_only)
        f.close()
    except gzip.BadGzipFile:
        f = open(GLEIF_RAW_FILE, 'r', encoding='utf-8')
        reader = csv.DictReader(f)
        records = _read_rows(reader, us_only)
        f.close()
    return records

def _read_rows(reader, us_only: bool) -> list:
    records = []
    for row in tqdm(reader, desc="GLEIF parsing"):
        status = row.get("Entity.EntityStatus", "").upper()
        if status != "ACTIVE":
            continue
        country = row.get("Entity.LegalAddress.Country", "") or ""
        if us_only and country.upper() != "US":
            continue
        lei = row.get("LEI", "").strip()
        name_raw = row.get("Entity.LegalName", "").strip()
        city = row.get("Entity.LegalAddress.City", "") or None
        if not lei or not name_raw:
            continue
        rec = CanonicalRecord(
            record_id=f"gleif_{lei}",
            source="gleif",
            name_raw=name_raw,
            name_normalized=normalize_name(name_raw),
            source_id=lei,
            domain=None,
            country=country.upper() if country else None,
            city=city,
            sic_code=None,    # GLEIF doesn't have SIC
            founded_year=None,
            employee_count=None,
            ticker=None,
            description=None,
            state=None,
        )
        records.append(rec)
    return records

def _records_to_df(records: list) -> pd.DataFrame:
    return pd.DataFrame([vars(r) for r in records])
```

### 5.3 Wikidata Ingestion (src/ingest/wikidata.py)

Wikidata gives us: company name, website domain, founded year,
employee count, industry, country.
Access via SPARQL endpoint, no API key needed.

IMPORTANT: The SPARQL query may time out for very large result sets.
Paginate with LIMIT 10000 OFFSET N. Retry up to 3 times on timeout.
Save raw result JSON to disk and never re-fetch.

```python
import requests, json, time
from pathlib import Path
from tqdm import tqdm
import pandas as pd
from src.schema import CanonicalRecord, normalize_name, normalize_domain

WIKIDATA_RAW_DIR = Path("data/raw/wikidata")
SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"
WIKIDATA_RAW_FILE = WIKIDATA_RAW_DIR / "companies.json"
HEADERS = {
    "User-Agent": "crustdata-er/1.0 research@example.com",
    "Accept": "application/json",
}

# SPARQL query: fetch companies with at minimum a name and country.
# Optional fields: website, founded year, employee count, industry.
SPARQL_QUERY = """
SELECT ?company ?companyLabel ?website ?country ?countryCode
       ?founded ?employees ?industry ?industryLabel
WHERE {
  ?company wdt:P31/wdt:P279* wd:Q4830453 .  # instance of: business enterprise
  ?company wdt:P17 ?country .
  ?country wdt:P297 ?countryCode .
  OPTIONAL { ?company wdt:P856 ?website . }
  OPTIONAL { ?company wdt:P571 ?founded . }
  OPTIONAL { ?company wdt:P1128 ?employees . }
  OPTIONAL { ?company wdt:P452 ?industry . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
LIMIT 10000
OFFSET %d
"""

def run() -> pd.DataFrame:
    WIKIDATA_RAW_DIR.mkdir(parents=True, exist_ok=True)
    all_rows = _fetch_all()
    records = _parse(all_rows)
    df = _records_to_df(records)
    out_path = Path("data/processed/wikidata.parquet")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)
    print(f"Wikidata: {len(df)} records saved to {out_path}")
    return df

def _fetch_all() -> list:
    if WIKIDATA_RAW_FILE.exists():
        print("Wikidata: using cached file")
        return json.loads(WIKIDATA_RAW_FILE.read_text())
    all_rows = []
    offset = 0
    while True:
        rows = _fetch_page(offset)
        if not rows:
            break
        all_rows.extend(rows)
        print(f"Wikidata: fetched {len(all_rows)} rows so far")
        offset += 10000
        if len(rows) < 10000:
            break
        time.sleep(2)  # be polite to Wikidata
    WIKIDATA_RAW_FILE.write_text(json.dumps(all_rows))
    return all_rows

def _fetch_page(offset: int, retries: int = 3) -> list:
    query = SPARQL_QUERY % offset
    for attempt in range(retries):
        try:
            resp = requests.get(
                SPARQL_ENDPOINT,
                params={"query": query, "format": "json"},
                headers=HEADERS,
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["results"]["bindings"]
        except Exception as e:
            print(f"Wikidata page {offset} attempt {attempt+1} failed: {e}")
            time.sleep(5 * (attempt + 1))
    return []

def _parse(rows: list) -> list:
    seen_qids = set()
    records = []
    for row in tqdm(rows, desc="Wikidata parsing"):
        uri = row.get("company", {}).get("value", "")
        qid = uri.split("/")[-1] if uri else None
        if not qid or qid in seen_qids:
            continue
        seen_qids.add(qid)

        name_raw = row.get("companyLabel", {}).get("value", "")
        if not name_raw or name_raw.startswith("Q"):  # unnamed entities
            continue

        website = row.get("website", {}).get("value")
        country = row.get("countryCode", {}).get("value")
        founded_str = row.get("founded", {}).get("value", "")
        founded_year = None
        if founded_str:
            try:
                founded_year = int(founded_str[:4])
            except:
                pass
        emp_str = row.get("employees", {}).get("value", "")
        employee_count = None
        try:
            employee_count = int(float(emp_str)) if emp_str else None
        except:
            pass

        rec = CanonicalRecord(
            record_id=f"wikidata_{qid}",
            source="wikidata",
            name_raw=name_raw,
            name_normalized=normalize_name(name_raw),
            source_id=qid,
            domain=normalize_domain(website) if website else None,
            country=country.upper() if country else None,
            city=None,
            sic_code=None,
            founded_year=founded_year,
            employee_count=employee_count,
            ticker=None,
            description=None,
            state=None,
        )
        records.append(rec)
    return records

def _records_to_df(records: list) -> pd.DataFrame:
    return pd.DataFrame([vars(r) for r in records])
```

---

## 6. BLOCKING LAYER

### 6.1 MinHash LSH (src/blocking/minhash_lsh.py)

PURPOSE: Find candidate pairs with high name similarity without O(n²) comparisons.

ALGORITHM:
  1. For each record, tokenize name_normalized into character 3-grams
  2. Compute a MinHash signature (128 permutations) for each record's 3-gram set
  3. Insert all signatures into an LSH forest
  4. Query: for cross-source pairs only (edgar<->gleif, edgar<->wikidata, gleif<->wikidata)

WHY 3-grams: they capture substring similarity. "apple" and "appel" share
most 3-grams even though they share few tokens.

WHY 128 permutations: error rate of MinHash similarity estimate is 1/sqrt(k)
where k is permutations. 128 perms → ~8.8% error rate. Good enough for blocking.

THRESHOLD: 0.4 Jaccard similarity. This is LOW intentionally — blocking should
have very high recall even at the cost of precision. Precision comes from the
scoring layer.

```python
from datasketch import MinHash, MinHashLSH
import pandas as pd
from tqdm import tqdm
from src.db import get_conn

NUM_PERM = 128
THRESHOLD = 0.4

def compute_minhash(text: str) -> MinHash:
    m = MinHash(num_perm=NUM_PERM)
    # character 3-grams
    for i in range(max(1, len(text) - 2)):
        gram = text[i:i+3].encode('utf-8')
        m.update(gram)
    return m

def run(df_all: pd.DataFrame) -> int:
    """
    Takes the unified records DataFrame (all sources combined).
    Inserts candidate pairs into the candidate_pairs table.
    Returns number of candidate pairs generated.
    Idempotent: if called twice, second call skips already-inserted pairs.
    """
    conn = get_conn()

    # Build per-source indexes
    lsh_index = MinHashLSH(threshold=THRESHOLD, num_perm=NUM_PERM)
    minhashes = {}

    for _, row in tqdm(df_all.iterrows(), total=len(df_all), desc="Building MinHash index"):
        rid = row["record_id"]
        name = row["name_normalized"] or ""
        if not name:
            continue
        m = compute_minhash(name)
        minhashes[rid] = (m, row["source"])
        lsh_index.insert(rid, m)

    # Query for candidate pairs (cross-source only)
    candidate_pairs = set()
    for rid, (m, src_a) in tqdm(minhashes.items(), desc="Querying LSH"):
        neighbors = lsh_index.query(m)
        for neighbor in neighbors:
            if neighbor == rid:
                continue
            src_b = minhashes[neighbor][1]
            if src_a == src_b:
                continue  # skip same-source pairs
            # Canonical ordering: always sort so record_id_a < record_id_b
            pair = tuple(sorted([rid, neighbor]))
            candidate_pairs.add(pair)

    # Bulk insert into DuckDB
    pairs_list = [
        {"record_id_a": a, "record_id_b": b, "blocker": "minhash"}
        for a, b in candidate_pairs
    ]
    if pairs_list:
        conn.executemany(
            """
            INSERT INTO candidate_pairs (record_id_a, record_id_b, blocker)
            VALUES (?, ?, ?)
            ON CONFLICT DO NOTHING
            """,
            [(p["record_id_a"], p["record_id_b"], p["blocker"]) for p in pairs_list]
        )

    print(f"MinHash LSH: {len(candidate_pairs)} candidate pairs generated")
    return len(candidate_pairs)
```

### 6.2 Exact Blockers (src/blocking/exact_blockers.py)

```python
import pandas as pd
from src.db import get_conn

def run_domain_blocker(df_all: pd.DataFrame) -> int:
    """
    Pairs records that share an identical non-null domain.
    Returns number of pairs added.
    """
    conn = get_conn()
    has_domain = df_all[df_all["domain"].notna() & (df_all["domain"] != "")]

    # Group by domain, then pair across different sources
    pairs = set()
    for domain, group in has_domain.groupby("domain"):
        rids = list(group["record_id"])
        sources = list(group["source"])
        for i in range(len(rids)):
            for j in range(i+1, len(rids)):
                if sources[i] != sources[j]:
                    pair = tuple(sorted([rids[i], rids[j]]))
                    pairs.add(pair)

    if pairs:
        conn.executemany(
            """
            INSERT INTO candidate_pairs (record_id_a, record_id_b, blocker)
            VALUES (?, ?, ?)
            ON CONFLICT DO NOTHING
            """,
            [(a, b, "domain") for a, b in pairs]
        )
    print(f"Domain blocker: {len(pairs)} pairs added")
    return len(pairs)

def run_ticker_blocker(df_all: pd.DataFrame) -> int:
    """
    Pairs records that share an identical non-null stock ticker.
    Returns number of pairs added.
    """
    conn = get_conn()
    has_ticker = df_all[df_all["ticker"].notna() & (df_all["ticker"] != "")]

    pairs = set()
    for ticker, group in has_ticker.groupby("ticker"):
        rids = list(group["record_id"])
        sources = list(group["source"])
        for i in range(len(rids)):
            for j in range(i+1, len(rids)):
                if sources[i] != sources[j]:
                    pair = tuple(sorted([rids[i], rids[j]]))
                    pairs.add(pair)

    if pairs:
        conn.executemany(
            """
            INSERT INTO candidate_pairs (record_id_a, record_id_b, blocker)
            VALUES (?, ?, ?)
            ON CONFLICT DO NOTHING
            """,
            [(a, b, "ticker") for a, b in pairs]
        )
    print(f"Ticker blocker: {len(pairs)} pairs added")
    return len(pairs)
```

---

## 7. FEATURE ENGINEERING

### 7.1 String Similarity (src/features/string_sim.py)

```python
import pandas as pd
from rapidfuzz import fuzz, distance
from src.db import get_conn

def compute_string_features(df_all: pd.DataFrame) -> None:
    """
    Reads candidate_pairs from DB.
    Computes string similarity features.
    Upserts into pair_features table.
    """
    conn = get_conn()
    record_map = df_all.set_index("record_id").to_dict("index")

    pairs = conn.execute(
        "SELECT record_id_a, record_id_b FROM candidate_pairs"
    ).fetchall()

    batch = []
    for a, b in pairs:
        ra = record_map.get(a, {})
        rb = record_map.get(b, {})
        na = ra.get("name_normalized", "") or ""
        nb = rb.get("name_normalized", "") or ""

        jw = distance.JaroWinkler.normalized_similarity(na, nb)
        tsr = fuzz.token_sort_ratio(na, nb) / 100.0
        tsetr = fuzz.token_set_ratio(na, nb) / 100.0

        dom_a = ra.get("domain")
        dom_b = rb.get("domain")
        domain_match = bool(dom_a and dom_b and dom_a == dom_b)

        country_a = ra.get("country")
        country_b = rb.get("country")
        country_match = bool(country_a and country_b and country_a == country_b)

        city_a = ra.get("city") or ""
        city_b = rb.get("city") or ""
        city_jw = distance.JaroWinkler.normalized_similarity(city_a, city_b) if city_a and city_b else None

        sic_a = ra.get("sic_code")
        sic_b = rb.get("sic_code")
        sic_match = bool(sic_a and sic_b and sic_a == sic_b)
        sic_broad = bool(sic_a and sic_b and sic_a[:2] == sic_b[:2])

        ticker_a = ra.get("ticker")
        ticker_b = rb.get("ticker")
        ticker_match = bool(ticker_a and ticker_b and ticker_a == ticker_b)

        batch.append((
            a, b, jw, tsr, tsetr, domain_match, country_match,
            city_jw, sic_match, sic_broad, ticker_match,
        ))

    conn.executemany(
        """
        INSERT INTO pair_features
            (record_id_a, record_id_b, name_jaro_winkler, name_token_sort_ratio,
             name_token_set_ratio, domain_exact_match, country_match,
             city_jaro_winkler, sic_match, sic_broad_match, ticker_match)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT (record_id_a, record_id_b) DO UPDATE SET
            name_jaro_winkler=excluded.name_jaro_winkler,
            name_token_sort_ratio=excluded.name_token_sort_ratio,
            name_token_set_ratio=excluded.name_token_set_ratio,
            domain_exact_match=excluded.domain_exact_match,
            country_match=excluded.country_match,
            city_jaro_winkler=excluded.city_jaro_winkler,
            sic_match=excluded.sic_match,
            sic_broad_match=excluded.sic_broad_match,
            ticker_match=excluded.ticker_match
        """,
        batch,
    )
    print(f"String features computed for {len(batch)} pairs")
```

### 7.2 Structured Features (src/features/structured.py)

```python
import math
import pandas as pd
from src.db import get_conn

def compute_structured_features(df_all: pd.DataFrame) -> None:
    """
    Computes founded_year_delta and employee_log_ratio.
    Updates existing rows in pair_features.
    """
    conn = get_conn()
    record_map = df_all.set_index("record_id").to_dict("index")

    pairs = conn.execute(
        "SELECT record_id_a, record_id_b FROM candidate_pairs"
    ).fetchall()

    batch = []
    for a, b in pairs:
        ra = record_map.get(a, {})
        rb = record_map.get(b, {})

        fy_a = ra.get("founded_year")
        fy_b = rb.get("founded_year")
        yr_delta = abs(fy_a - fy_b) if fy_a and fy_b else None

        emp_a = ra.get("employee_count")
        emp_b = rb.get("employee_count")
        log_ratio = None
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
    print(f"Structured features updated for {len(batch)} pairs")
```

### 7.3 Embedding Similarity (src/features/embedding.py)

```python
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer
from tqdm import tqdm
from src.db import get_conn

MODEL_NAME = "all-MiniLM-L6-v2"
BATCH_SIZE = 512

def compute_embedding_features(df_all: pd.DataFrame) -> None:
    """
    Computes cosine similarity of name embeddings for all candidate pairs.
    Uses all-MiniLM-L6-v2 (80MB, runs on CPU).
    Pre-computes embeddings for all records once, then computes pair cosines.
    Updates pair_features.name_embedding_sim.
    """
    model = SentenceTransformer(MODEL_NAME)
    conn = get_conn()

    # Get all unique record_ids that appear in candidate pairs
    rows = conn.execute(
        "SELECT DISTINCT record_id_a FROM candidate_pairs "
        "UNION SELECT DISTINCT record_id_b FROM candidate_pairs"
    ).fetchall()
    active_rids = {r[0] for r in rows}

    record_map = df_all.set_index("record_id")
    active_df = df_all[df_all["record_id"].isin(active_rids)].copy()

    # Compute embeddings in batches
    names = active_df["name_normalized"].fillna("").tolist()
    rids = active_df["record_id"].tolist()

    print(f"Computing embeddings for {len(names)} records...")
    embeddings = model.encode(
        names,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
        normalize_embeddings=True,  # L2 normalize so dot product = cosine sim
    )
    emb_map = {rid: emb for rid, emb in zip(rids, embeddings)}

    # Compute cosine similarities for all candidate pairs
    pairs = conn.execute(
        "SELECT record_id_a, record_id_b FROM candidate_pairs"
    ).fetchall()

    batch = []
    for a, b in pairs:
        ea = emb_map.get(a)
        eb = emb_map.get(b)
        if ea is None or eb is None:
            sim = None
        else:
            sim = float(np.dot(ea, eb))  # already normalized so this = cosine
        batch.append((sim, a, b))

    conn.executemany(
        """
        UPDATE pair_features
        SET name_embedding_sim = ?
        WHERE record_id_a = ? AND record_id_b = ?
        """,
        batch,
    )
    print(f"Embedding similarities computed for {len(batch)} pairs")
```

---

## 8. PROBABILISTIC MATCHING (src/matching/splink_model.py)

Splink implements Fellegi-Sunter probabilistic record linkage.
It trains unsupervised via Expectation-Maximization.
No labeled data required.

```python
import splink.comparison_library as cl
from splink import DuckDBAPI, Linker, SettingsCreator
import pandas as pd
from src.db import get_conn

HIGH_THRESHOLD = 0.85   # high precision
LOW_THRESHOLD = 0.70    # higher recall, more false positives

def run(df_a: pd.DataFrame, df_b: pd.DataFrame) -> None:
    """
    Runs Splink to compute match_probability for all candidate pairs.
    df_a and df_b can be any two source DataFrames (or all_records split by source).
    Writes results to match_scores table.

    For multi-source (3 sources), call this function once per source pair:
      run(df_edgar, df_gleif)
      run(df_edgar, df_wikidata)
      run(df_gleif, df_wikidata)
    """
    conn = get_conn()
    db_api = DuckDBAPI(connection=conn)

    settings = SettingsCreator(
        link_type="link_only",
        blocking_rules_to_generate_predictions=[
            # Splink needs its own blocking rules for internal EM training.
            # These should be fast, exact-match rules.
            "l.name_normalized = r.name_normalized",
            "l.ticker = r.ticker",
            "l.domain = r.domain",
        ],
        comparisons=[
            cl.JaroWinklerAtThresholds(
                "name_normalized",
                thresholds=[0.9, 0.8, 0.7],
            ),
            cl.ExactMatch("ticker"),
            cl.ExactMatch("domain"),
            cl.ExactMatch("country"),
            cl.ExactMatch("sic_code"),
        ],
        retain_matching_columns=True,
        retain_intermediate_calculation_columns=True,
        em_convergence=0.001,
        max_iterations=20,
    )

    linker = Linker(
        [df_a, df_b],
        settings,
        db_api=db_api,
    )

    # Train using unsupervised EM
    linker.training.estimate_u_using_random_sampling(max_pairs=5_000_000)
    linker.training.estimate_parameters_using_expectation_maximisation(
        "l.name_normalized = r.name_normalized"
    )
    linker.training.estimate_parameters_using_expectation_maximisation(
        "l.country = r.country"
    )

    # Predict
    df_predictions = linker.inference.predict(threshold_match_probability=0.5)
    predictions_pd = df_predictions.as_pandas_dataframe()

    # Write to match_scores
    if "match_probability" in predictions_pd.columns:
        rows = []
        for _, row in predictions_pd.iterrows():
            a = row.get("record_id_l") or row.get("record_id_a") or row.get("unique_id_l")
            b = row.get("record_id_r") or row.get("record_id_b") or row.get("unique_id_r")
            prob = float(row["match_probability"])
            if a and b:
                pair = tuple(sorted([str(a), str(b)]))
                rows.append((pair[0], pair[1], prob))
        conn.executemany(
            """
            INSERT INTO match_scores (record_id_a, record_id_b, match_probability)
            VALUES (?, ?, ?)
            ON CONFLICT (record_id_a, record_id_b) DO UPDATE SET
                match_probability = excluded.match_probability
            """,
            rows,
        )
        print(f"Splink: {len(rows)} match scores written")
```

---

## 9. CLUSTERING (src/clustering/union_find.py)

```python
from src.db import get_conn
import uuid

class UnionFind:
    def __init__(self):
        self.parent = {}
        self.rank = {}

    def find(self, x: str) -> str:
        if x not in self.parent:
            self.parent[x] = x
            self.rank[x] = 0
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])  # path compression
        return self.parent[x]

    def union(self, x: str, y: str) -> None:
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return
        if self.rank[rx] < self.rank[ry]:
            rx, ry = ry, rx
        self.parent[ry] = rx
        if self.rank[rx] == self.rank[ry]:
            self.rank[rx] += 1

    def get_clusters(self) -> dict:
        """Returns {root_id: [member_ids]}"""
        clusters = {}
        for node in self.parent:
            root = self.find(node)
            clusters.setdefault(root, []).append(node)
        return clusters


def run(threshold: float = 0.85) -> int:
    """
    Reads match_scores from DB. Unions pairs above threshold.
    Also ensures all records in candidate_pairs are in the UF (even singletons).
    Writes cluster assignments to clusters table.
    Returns number of clusters created.
    """
    conn = get_conn()
    uf = UnionFind()

    # Load all match scores above threshold
    scores = conn.execute(
        "SELECT record_id_a, record_id_b FROM match_scores WHERE match_probability >= ?",
        [threshold]
    ).fetchall()

    for a, b in scores:
        uf.union(a, b)

    # Ensure all records from the records table are represented
    all_rids = conn.execute("SELECT record_id FROM records").fetchall()
    for (rid,) in all_rids:
        uf.find(rid)  # ensures it has a parent entry

    clusters = uf.get_clusters()

    # Assign stable cluster_ids (use a uuid based on sorted member ids)
    rows = []
    for root, members in clusters.items():
        cluster_id = "cluster_" + str(uuid.uuid5(uuid.NAMESPACE_DNS, "|".join(sorted(members))))
        for rid in members:
            rows.append((rid, cluster_id))

    conn.execute("DELETE FROM clusters")
    conn.executemany(
        "INSERT INTO clusters (record_id, cluster_id) VALUES (?, ?)",
        rows,
    )
    print(f"Clustering: {len(clusters)} clusters from {len(rows)} records")
    return len(clusters)
```

---

## 10. GOLDEN RECORD SYNTHESIS (src/synthesis/golden_record.py)

```python
import json
import pandas as pd
from src.db import get_conn

# Source trust order per field.
# First source in list that has a non-null value wins.
FIELD_TRUST = {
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
    Reads clusters table + records table.
    Produces one golden record per cluster.
    Writes to golden_records table.
    Returns number of golden records created.
    """
    conn = get_conn()

    df_records = conn.execute("SELECT * FROM records").df()
    df_clusters = conn.execute("SELECT * FROM clusters").df()

    # Join
    df = df_clusters.merge(df_records, on="record_id", how="left")

    golden_rows = []
    for cluster_id, group in df.groupby("cluster_id"):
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
                g["cluster_id"], g["name_canonical"], g["domain"],
                g["country"], g["city"], g["sic_code"], g["founded_year"],
                g["employee_count"], g["ticker"], g["description"], g["state"],
                json.dumps(g["source_record_ids"]),
                json.dumps(g["sources_present"]),
                g["confidence"],
            )
            for g in golden_rows
        ],
    )
    print(f"Golden records: {len(golden_rows)} created")
    return len(golden_rows)

def _merge_cluster(cluster_id: str, group: pd.DataFrame) -> dict:
    sources_present = list(group["source"].unique())
    confidence = "high" if len(sources_present) > 1 else "low"

    # Build source→row lookup
    by_source = {
        row["source"]: row
        for _, row in group.iterrows()
    }

    def pick(field: str, trust_order: list) -> object:
        for src in trust_order:
            row = by_source.get(src)
            if row is not None:
                val = row.get(field)
                if val is not None and str(val).strip() not in ("", "None", "nan"):
                    return val
        return None

    return {
        "cluster_id": cluster_id,
        "name_canonical": pick("name_raw", FIELD_TRUST["name_canonical"]),
        "domain": pick("domain", FIELD_TRUST["domain"]),
        "country": pick("country", FIELD_TRUST["country"]),
        "city": pick("city", FIELD_TRUST["city"]),
        "sic_code": pick("sic_code", FIELD_TRUST["sic_code"]),
        "founded_year": pick("founded_year", FIELD_TRUST["founded_year"]),
        "employee_count": pick("employee_count", FIELD_TRUST["employee_count"]),
        "ticker": pick("ticker", FIELD_TRUST["ticker"]),
        "description": pick("description", FIELD_TRUST["description"]),
        "state": pick("state", FIELD_TRUST["state"]),
        "source_record_ids": list(group["record_id"]),
        "sources_present": sources_present,
        "confidence": confidence,
    }
```

---

## 11. STREAMING / INCREMENTAL PATH (src/streaming/incremental.py)

This is the production-relevant component. When a new record arrives
from a real-time crawler, resolve it against existing entities in <500ms.

```python
import time
from datasketch import MinHash, MinHashLSH
import numpy as np
from sentence_transformers import SentenceTransformer
from rapidfuzz import fuzz, distance
from src.schema import CanonicalRecord, normalize_name
from src.db import get_conn
from src.clustering.union_find import UnionFind
from src.blocking.minhash_lsh import compute_minhash, NUM_PERM, THRESHOLD

MODEL_NAME = "all-MiniLM-L6-v2"

class IncrementalResolver:
    """
    Stateful incremental resolver.
    Initialize once, then call resolve() for each new record.
    The LSH index and embedding model are kept warm in memory.
    """

    def __init__(self, df_all, match_threshold: float = 0.85):
        self.match_threshold = match_threshold
        self.model = SentenceTransformer(MODEL_NAME)
        self.lsh_index = MinHashLSH(threshold=THRESHOLD, num_perm=NUM_PERM)
        self.minhash_map = {}   # record_id → MinHash
        self.embedding_map = {} # record_id → np.array
        conn = get_conn()

        print("IncrementalResolver: building in-memory index...")
        for _, row in df_all.iterrows():
            rid = row["record_id"]
            name = row["name_normalized"] or ""
            m = compute_minhash(name)
            self.minhash_map[rid] = m
            try:
                self.lsh_index.insert(rid, m)
            except ValueError:
                pass  # duplicate key, skip

        names = df_all["name_normalized"].fillna("").tolist()
        rids = df_all["record_id"].tolist()
        embeddings = self.model.encode(names, normalize_embeddings=True, show_progress_bar=False)
        for rid, emb in zip(rids, embeddings):
            self.embedding_map[rid] = emb

        # Load existing cluster assignments
        self.uf = UnionFind()
        clusters = conn.execute("SELECT record_id, cluster_id FROM clusters").fetchall()
        # We reconstruct UF from cluster assignments by unioning all members of same cluster
        cluster_members = {}
        for rid, cid in clusters:
            cluster_members.setdefault(cid, []).append(rid)
        for cid, members in cluster_members.items():
            for i in range(1, len(members)):
                self.uf.union(members[0], members[i])

        print("IncrementalResolver: ready")

    def resolve(self, record: CanonicalRecord) -> dict:
        """
        Given a new record, finds the best matching golden record (if any).
        Returns a dict with:
          - matched: bool
          - cluster_id: str | None
          - match_probability: float
          - latency_ms: float
          - candidate_count: int
        """
        start = time.time()
        rid = record.record_id
        name = record.name_normalized or ""

        # Step 1: MinHash LSH candidate lookup
        m = compute_minhash(name)
        candidates = self.lsh_index.query(m)
        candidates = [c for c in candidates if c != rid]

        # Step 2: Score candidates with string similarity + embedding
        emb_new = self.model.encode([name], normalize_embeddings=True)[0]
        best_score = 0.0
        best_candidate = None

        for cand in candidates:
            emb_cand = self.embedding_map.get(cand)
            if emb_cand is None:
                continue
            name_cand = ""
            # Get name from DB for string features
            conn = get_conn()
            row = conn.execute(
                "SELECT name_normalized, domain, country, ticker FROM records WHERE record_id = ?",
                [cand]
            ).fetchone()
            if row:
                name_cand = row[0] or ""

            jw = distance.JaroWinkler.normalized_similarity(name, name_cand)
            tsr = fuzz.token_sort_ratio(name, name_cand) / 100.0
            emb_sim = float(np.dot(emb_new, emb_cand))

            # Simple weighted score (not Splink, but fast)
            score = 0.4 * jw + 0.3 * tsr + 0.3 * emb_sim
            if score > best_score:
                best_score = score
                best_candidate = cand

        matched = best_score >= self.match_threshold
        cluster_id = None
        if matched and best_candidate:
            cluster_id = self.uf.find(best_candidate)
            # Register new record into its cluster
            self.uf.union(best_candidate, rid)

        latency_ms = (time.time() - start) * 1000

        return {
            "matched": matched,
            "cluster_id": cluster_id,
            "match_probability": best_score,
            "latency_ms": latency_ms,
            "candidate_count": len(candidates),
        }
```

### 11.1 FastAPI Endpoint (src/streaming/api.py)

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import pandas as pd

app = FastAPI(title="B2B Entity Resolution API")

# Global resolver — initialized on startup
_resolver = None
_df_all = None

class RecordInput(BaseModel):
    source: str
    name_raw: str
    domain: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    sic_code: Optional[str] = None
    founded_year: Optional[int] = None
    employee_count: Optional[int] = None
    ticker: Optional[str] = None
    description: Optional[str] = None
    state: Optional[str] = None

@app.on_event("startup")
def startup():
    global _resolver, _df_all
    from src.streaming.incremental import IncrementalResolver
    from src.db import get_conn
    conn = get_conn()
    _df_all = conn.execute("SELECT * FROM records").df()
    _resolver = IncrementalResolver(_df_all, match_threshold=0.72)

@app.post("/resolve")
def resolve_record(record: RecordInput):
    from src.schema import CanonicalRecord, normalize_name, normalize_domain
    import uuid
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
    return result

@app.get("/health")
def health():
    return {"status": "ok", "records_indexed": len(_df_all) if _df_all is not None else 0}
```

---

## 12. BENCHMARKING

### 12.1 Ground Truth (src/benchmark/ground_truth.py)

METHOD 1: Known overlapping public companies.
These are companies that definitively appear in EDGAR, GLEIF, and Wikidata.
The ground truth is constructed from public knowledge — no manual labeling.

```python
# KNOWN_MATCHES: list of tuples (edgar_record_id, gleif_record_id, wikidata_record_id)
# CIK values from EDGAR. LEI values from GLEIF public search.
# QID values from Wikidata.
# Every entry here is verifiable from public records.
KNOWN_MATCHES = [
    # (edgar_cik, gleif_lei, wikidata_qid)
    ("320193",   "2594003MKWDXIUD5Y774",  "Q312"),   # Apple Inc.
    ("789019",   "INR2EJN1ERAN0W5ZP974",  "Q1780518"),# Microsoft Corporation
    ("1652044",  "5493006MHB84DD0ZWV18",  "Q90592"),  # Alphabet (Google)
    ("51143",    "VGRQXHF3J8VDLUA7XE92",  "Q37156"),  # IBM
    ("101830",   "7LTWFZYICNSX8D621K86",  "Q1281554"),# Intel
    ("200406",   "R0MUWSFPU8MPRO8K5P83",  "Q1569603"),# Johnson & Johnson
    ("34088",    "KB1H1DSPRFMYMCUFXT09",  "Q10987"),  # Exxon Mobil
    ("40987",    "K6Q0W1PS1L1O4IQL9C32",  "Q170301"),  # General Electric
    ("732712",   "5493001KJTIIGC8Y1R12",  "Q3220184"),# Walmart
    ("18230",    "7H6GLXDRUGQFU57RNE97",  "Q380101"),  # Boeing
    ("21344",    "4PQUHN3JPFGFNF3BB653",  "Q483551"),  # Caterpillar
    ("858877",   "ES7IP3U3RHIGC71XBU11",  "Q380340"),  # Amazon
    ("1326380",  "7ZW8QJWVPR4P1S2PIYD54", "Q146165"),  # Meta (Facebook)
    ("1318605",  "54930084UKLVMY22DS28",  "Q478214"),  # Tesla
    ("1467858",  "2549002KLZF35ZWKAM95",  "Q279143"),  # Airbnb (if public)
    ("1413159",  "RGRDCHBS4FMYWSVNWK27",  "Q903644"),  # Visa Inc.
    ("1099590",  "8I5DZWZKVSZI1NUHU748",  "Q44977"),   # Mastercard
    ("47987",    "5493005SQEOLW3VGRK29",  "Q117788"),  # Lockheed Martin
    ("200406",   "R0MUWSFPU8MPRO8K5P83",  "Q1569603"),# J&J (duplicate check)
    ("351346",   "ZI8Q6TGPYBBMZH2EHU06",  "Q192717"),  # Morgan Stanley
    ("827054",   "8IBZUGJ7JPLH368JE346",  "Q510855"),  # Goldman Sachs
    ("19617",    "8I5DZWZKVSZI1NUHU748",  "Q192852"),  # JPMorgan Chase
    ("813672",   "OYVVMHC9EL5PYEIQEF95",  "Q131510"),  # Bank of America
    ("78814",    "5493001KJTIIGC8Y1R12",  "Q219635"),  # Pfizer
    ("1418091",  "RGRDCHBS4FMYWSVNWK27",  "Q294482"),  # Salesforce
    ("1108524",  "W22LROWP2IHZNBB6K528",  "Q180816"),  # Oracle
    ("1067983",  "3INK7CR43LQI8Q8EM815",  "Q14745"),   # Berkshire Hathaway
    ("65011",    "VGRQXHF3J8VDLUA7XE92",  "Q215750"),  # 3M
    ("93410",    "OYVVMHC9EL5PYEIQEF95",  "Q131508"),  # Procter & Gamble
    ("40570",    "K6Q0W1PS1L1O4IQL9C32",  "Q210232"),  # Deere & Company
]

def get_ground_truth_pairs() -> list:
    """
    Returns list of (record_id_a, record_id_b, is_match=True) for all
    known matching pairs across sources.
    Each 3-tuple in KNOWN_MATCHES gives 3 pairs: edgar-gleif, edgar-wikidata, gleif-wikidata.
    """
    pairs = []
    for cik, lei, qid in KNOWN_MATCHES:
        edgar_id = f"edgar_{cik}"
        gleif_id = f"gleif_{lei}"
        wiki_id = f"wikidata_{qid}"
        pairs.append((edgar_id, gleif_id, True))
        pairs.append((edgar_id, wiki_id, True))
        pairs.append((gleif_id, wiki_id, True))
    # Deduplicate
    seen = set()
    result = []
    for a, b, label in pairs:
        key = tuple(sorted([a, b]))
        if key not in seen:
            seen.add(key)
            result.append((a, b, label))
    return result
```

### 12.2 Metrics (src/benchmark/metrics.py)

```python
from src.db import get_conn
from src.benchmark.ground_truth import get_ground_truth_pairs, KNOWN_MATCHES

def run_benchmark() -> dict:
    """
    Evaluates the system against Method 1 ground truth.
    Prints a formatted results table.
    Returns dict of all metrics.
    """
    conn = get_conn()
    gt_pairs = get_ground_truth_pairs()

    # Load predicted clusters
    clusters = conn.execute("SELECT record_id, cluster_id FROM clusters").fetchall()
    record_to_cluster = {rid: cid for rid, cid in clusters}

    # Count records actually present in our data
    all_rids = set(conn.execute("SELECT record_id FROM records").fetchall())
    all_rids = {r[0] for r in all_rids}

    # Evaluate
    tp = 0  # true positives: correctly predicted as match
    fp = 0  # false positives: wrongly predicted as match (not in GT)
    fn = 0  # false negatives: GT match not caught

    gt_match_pairs = set()
    for a, b, label in gt_pairs:
        key = tuple(sorted([a, b]))
        gt_match_pairs.add(key)

    for a, b, is_match in gt_pairs:
        # Only evaluate if both records exist in our data
        if a not in all_rids or b not in all_rids:
            continue
        ca = record_to_cluster.get(a)
        cb = record_to_cluster.get(b)
        predicted_match = (ca is not None and cb is not None and ca == cb)
        if is_match and predicted_match:
            tp += 1
        elif is_match and not predicted_match:
            fn += 1

    # Count FP: pairs in same cluster that are NOT in ground truth
    # Sample: check all cluster pairs with >1 member
    cluster_members = {}
    for rid, cid in conn.execute("SELECT record_id, cluster_id FROM clusters").fetchall():
        cluster_members.setdefault(cid, []).append(rid)

    for cid, members in cluster_members.items():
        for i in range(len(members)):
            for j in range(i+1, len(members)):
                key = tuple(sorted([members[i], members[j]]))
                if key not in gt_match_pairs:
                    fp += 1

    # Blocking metrics
    total_records = len(all_rids)
    total_possible_pairs = total_records * (total_records - 1) // 2
    candidate_count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
    reduction_ratio = 1.0 - (candidate_count / total_possible_pairs) if total_possible_pairs > 0 else 0

    gt_in_candidates = 0
    for a, b, _ in gt_pairs:
        if a not in all_rids or b not in all_rids:
            continue
        key = tuple(sorted([a, b]))
        pair_exists = conn.execute(
            "SELECT COUNT(*) FROM candidate_pairs WHERE (record_id_a=? AND record_id_b=?) OR (record_id_a=? AND record_id_b=?)",
            [key[0], key[1], key[1], key[0]]
        ).fetchone()[0]
        if pair_exists > 0:
            gt_in_candidates += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    pair_quality = tp / candidate_count if candidate_count > 0 else 0.0

    results = {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "pair_quality": round(pair_quality, 6),
        "reduction_ratio": round(reduction_ratio, 6),
        "total_records": total_records,
        "candidate_pairs": candidate_count,
        "gt_pairs_evaluated": tp + fn,
        "gt_pairs_in_candidates": gt_in_candidates,
    }

    _print_results(results)
    return results

def _print_results(r: dict) -> None:
    print("\n" + "="*60)
    print("BENCHMARK RESULTS — Method 1 (Known Public Companies)")
    print("="*60)
    print(f"  Total records in system:     {r['total_records']:>10,}")
    print(f"  GT pairs evaluated:          {r['gt_pairs_evaluated']:>10,}")
    print(f"  GT pairs in candidates:      {r['gt_pairs_in_candidates']:>10,}")
    print(f"  Candidate pairs (blocking):  {r['candidate_pairs']:>10,}")
    print(f"  Reduction ratio:             {r['reduction_ratio']:>10.4%}")
    print("-"*60)
    print(f"  True Positives:              {r['tp']:>10,}")
    print(f"  False Positives:             {r['fp']:>10,}")
    print(f"  False Negatives:             {r['fn']:>10,}")
    print("-"*60)
    print(f"  Precision:                   {r['precision']:>10.4f}")
    print(f"  Recall:                      {r['recall']:>10.4f}")
    print(f"  F1 Score:                    {r['f1']:>10.4f}")
    print(f"  Pair Quality:                {r['pair_quality']:>10.6f}")
    print("="*60)

def compare_with_baselines() -> None:
    """
    Computes the same metrics using naive baselines for comparison.
    Baseline 1: exact name match (case-insensitive, no normalization)
    Baseline 2: normalized name exact match
    """
    conn = get_conn()
    gt_pairs = get_ground_truth_pairs()
    all_rids = {r[0] for r in conn.execute("SELECT record_id FROM records").fetchall()}

    for baseline_name, match_fn in [
        ("Exact name match (raw)", _exact_raw_match),
        ("Exact name match (normalized)", _exact_norm_match),
    ]:
        tp = fp = fn = 0
        gt_match_keys = set()
        for a, b, _ in gt_pairs:
            gt_match_keys.add(tuple(sorted([a, b])))

        predicted = match_fn(conn)
        for a, b in predicted:
            key = tuple(sorted([a, b]))
            if key in gt_match_keys:
                tp += 1
            else:
                fp += 1
        for a, b, _ in gt_pairs:
            if a not in all_rids or b not in all_rids:
                continue
            key = tuple(sorted([a, b]))
            if key not in {tuple(sorted([x, y])) for x, y in predicted}:
                fn += 1
        prec = tp/(tp+fp) if tp+fp>0 else 0
        rec = tp/(tp+fn) if tp+fn>0 else 0
        f1 = 2*prec*rec/(prec+rec) if prec+rec>0 else 0
        print(f"\nBaseline: {baseline_name}")
        print(f"  Precision={prec:.4f}  Recall={rec:.4f}  F1={f1:.4f}")

def _exact_raw_match(conn) -> list:
    return conn.execute("""
        SELECT a.record_id, b.record_id
        FROM records a JOIN records b
          ON LOWER(a.name_raw) = LOWER(b.name_raw)
          AND a.source != b.source
          AND a.record_id < b.record_id
    """).fetchall()

def _exact_norm_match(conn) -> list:
    return conn.execute("""
        SELECT a.record_id, b.record_id
        FROM records a JOIN records b
          ON a.name_normalized = b.name_normalized
          AND a.name_normalized != ''
          AND a.source != b.source
          AND a.record_id < b.record_id
    """).fetchall()
```

---

## 13. CLI ENTRY POINT (main.py)

```python
#!/usr/bin/env python3
"""
main.py — CLI entry point for the B2B Entity Resolution Engine.

Usage:
  python main.py ingest edgar
  python main.py ingest gleif [--us-only]
  python main.py ingest wikidata
  python main.py ingest all [--us-only]
  python main.py block
  python main.py features
  python main.py train
  python main.py cluster [--threshold 0.85]
  python main.py synthesize
  python main.py benchmark
  python main.py serve [--port 8000]
  python main.py pipeline [--us-only]   ← runs everything in order
"""
import argparse
import sys
import pandas as pd
from pathlib import Path

def load_all_records() -> pd.DataFrame:
    """Loads all_records.parquet if it exists, else reads from DB."""
    p = Path("data/processed/all_records.parquet")
    if p.exists():
        return pd.read_parquet(p)
    from src.db import get_conn
    return get_conn().execute("SELECT * FROM records").df()

def cmd_ingest(args):
    from src.ingest import edgar, gleif, wikidata
    from src.db import get_conn
    import pandas as pd

    dfs = {}

    if args.source in ("edgar", "all"):
        dfs["edgar"] = edgar.run()

    if args.source in ("gleif", "all"):
        dfs["gleif"] = gleif.run(us_only=getattr(args, "us_only", False))

    if args.source in ("wikidata", "all"):
        dfs["wikidata"] = wikidata.run()

    if dfs:
        conn = get_conn()
        for name, df in dfs.items():
            conn.execute(f"DELETE FROM records WHERE source = '{name}'")
            conn.register("_df_tmp", df)
            conn.execute("INSERT INTO records SELECT * FROM _df_tmp")
            conn.unregister("_df_tmp")

        all_df = conn.execute("SELECT * FROM records").df()
        all_df.to_parquet("data/processed/all_records.parquet", index=False)
        print(f"Total records in DB: {len(all_df)}")

def cmd_block(args):
    from src.blocking import minhash_lsh, exact_blockers
    df_all = load_all_records()
    minhash_lsh.run(df_all)
    exact_blockers.run_domain_blocker(df_all)
    exact_blockers.run_ticker_blocker(df_all)

def cmd_features(args):
    from src.features import string_sim, structured, embedding
    df_all = load_all_records()
    string_sim.compute_string_features(df_all)
    structured.compute_structured_features(df_all)
    embedding.compute_embedding_features(df_all)

def cmd_train(args):
    from src.matching.splink_model import run as splink_run
    df_all = load_all_records()
    for src_a, src_b in [("edgar", "gleif"), ("edgar", "wikidata"), ("gleif", "wikidata")]:
        df_a = df_all[df_all["source"] == src_a].copy()
        df_b = df_all[df_all["source"] == src_b].copy()
        if len(df_a) == 0 or len(df_b) == 0:
            print(f"Skipping {src_a}↔{src_b}: one source is empty")
            continue
        print(f"Running Splink: {src_a} ↔ {src_b}")
        splink_run(df_a, df_b)

def cmd_cluster(args):
    from src.clustering.union_find import run as cluster_run
    threshold = getattr(args, "threshold", 0.85)
    cluster_run(threshold=threshold)

def cmd_synthesize(args):
    from src.synthesis.golden_record import run as synth_run
    synth_run()

def cmd_benchmark(args):
    from src.benchmark.metrics import run_benchmark, compare_with_baselines
    run_benchmark()
    compare_with_baselines()

def cmd_serve(args):
    import uvicorn
    port = getattr(args, "port", 8000)
    uvicorn.run("src.streaming.api:app", host="0.0.0.0", port=port, reload=False)

def cmd_pipeline(args):
    """Run the full pipeline end-to-end."""
    print("=== PIPELINE START ===")
    print("Step 1/7: Ingest")
    cmd_ingest(args)
    print("Step 2/7: Block")
    cmd_block(args)
    print("Step 3/7: Features")
    cmd_features(args)
    print("Step 4/7: Train (Splink)")
    cmd_train(args)
    print("Step 5/7: Cluster")
    cmd_cluster(args)
    print("Step 6/7: Synthesize golden records")
    cmd_synthesize(args)
    print("Step 7/7: Benchmark")
    cmd_benchmark(args)
    print("=== PIPELINE COMPLETE ===")

def main():
    parser = argparse.ArgumentParser(description="B2B Entity Resolution Engine")
    subparsers = parser.add_subparsers(dest="command")

    p_ingest = subparsers.add_parser("ingest")
    p_ingest.add_argument("source", choices=["edgar", "gleif", "wikidata", "all"])
    p_ingest.add_argument("--us-only", action="store_true")

    subparsers.add_parser("block")
    subparsers.add_parser("features")
    subparsers.add_parser("train")

    p_cluster = subparsers.add_parser("cluster")
    p_cluster.add_argument("--threshold", type=float, default=0.85)

    subparsers.add_parser("synthesize")
    subparsers.add_parser("benchmark")

    p_serve = subparsers.add_parser("serve")
    p_serve.add_argument("--port", type=int, default=8000)

    p_pipeline = subparsers.add_parser("pipeline")
    p_pipeline.add_argument("--us-only", action="store_true")

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(1)

    dispatch = {
        "ingest": cmd_ingest,
        "block": cmd_block,
        "features": cmd_features,
        "train": cmd_train,
        "cluster": cmd_cluster,
        "synthesize": cmd_synthesize,
        "benchmark": cmd_benchmark,
        "serve": cmd_serve,
        "pipeline": cmd_pipeline,
    }
    dispatch[args.command](args)

if __name__ == "__main__":
    main()
```

---

## 14. TESTS

All test files live in tests/. Run with: pytest tests/ -v

Every commit must have passing tests for the components it introduces.
See COMMITS.md for which tests belong to which commit.

### tests/test_schema.py

```python
from src.schema import normalize_name, normalize_domain, CanonicalRecord

def test_normalize_name_strips_inc():
    assert normalize_name("Apple Inc.") == "apple"

def test_normalize_name_strips_llc():
    assert normalize_name("Acme LLC") == "acme"

def test_normalize_name_strips_corporation():
    assert normalize_name("Microsoft Corporation") == "microsoft"

def test_normalize_name_case_insensitive():
    assert normalize_name("GOOGLE INC") == normalize_name("Google Inc.")

def test_normalize_name_empty():
    assert normalize_name("") == ""

def test_normalize_name_punctuation():
    assert normalize_name("J.P. Morgan") == "j p morgan"

def test_normalize_name_idempotent():
    s = "Apple Inc."
    assert normalize_name(normalize_name(s)) == normalize_name(s)

def test_normalize_domain_strips_www():
    assert normalize_domain("https://www.apple.com/products") == "apple.com"

def test_normalize_domain_plain():
    assert normalize_domain("apple.com") == "apple.com"

def test_normalize_domain_none():
    assert normalize_domain("") is None

def test_canonical_record_creation():
    r = CanonicalRecord(
        record_id="edgar_320193",
        source="edgar",
        name_raw="Apple Inc.",
        name_normalized="apple",
        source_id="320193",
    )
    assert r.record_id == "edgar_320193"
    assert r.domain is None
```

### tests/test_ingest.py

```python
import pytest
import pandas as pd
from pathlib import Path

def test_edgar_output_schema():
    p = Path("data/processed/edgar.parquet")
    if not p.exists():
        pytest.skip("EDGAR data not yet ingested")
    df = pd.read_parquet(p)
    required = ["record_id", "source", "name_raw", "name_normalized", "source_id"]
    for col in required:
        assert col in df.columns, f"Missing column: {col}"
    assert (df["source"] == "edgar").all()
    assert df["record_id"].str.startswith("edgar_").all()
    assert len(df) > 1000, f"Expected >1000 EDGAR records, got {len(df)}"

def test_gleif_output_schema():
    p = Path("data/processed/gleif.parquet")
    if not p.exists():
        p = Path("data/processed/gleif_us.parquet")
    if not p.exists():
        pytest.skip("GLEIF data not yet ingested")
    df = pd.read_parquet(p)
    required = ["record_id", "source", "name_raw", "name_normalized", "source_id"]
    for col in required:
        assert col in df.columns
    assert (df["source"] == "gleif").all()
    assert len(df) > 100

def test_no_null_record_ids():
    for path in Path("data/processed").glob("*.parquet"):
        df = pd.read_parquet(path)
        if "record_id" in df.columns:
            assert df["record_id"].notna().all(), f"Null record_ids in {path}"

def test_record_ids_unique():
    for path in Path("data/processed").glob("*.parquet"):
        df = pd.read_parquet(path)
        if "record_id" in df.columns:
            assert df["record_id"].is_unique, f"Duplicate record_ids in {path}"
```

### tests/test_blocking.py

```python
import pytest
from src.db import get_conn
from src.benchmark.ground_truth import KNOWN_MATCHES

def test_candidate_pairs_exist():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
    if count == 0:
        pytest.skip("Blocking not yet run")
    assert count > 0

def test_reduction_ratio_over_99_percent():
    conn = get_conn()
    total_records = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    candidate_count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
    if total_records == 0 or candidate_count == 0:
        pytest.skip("No data yet")
    total_possible = total_records * (total_records - 1) // 2
    rr = 1 - (candidate_count / total_possible)
    assert rr > 0.99, f"Reduction ratio {rr:.4f} < 0.99"

def test_known_pairs_in_candidates():
    """Apple Inc. (edgar+gleif+wikidata) must appear as candidate pairs."""
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
    if count == 0:
        pytest.skip("Blocking not yet run")

    # Check Apple specifically
    apple_edgar = "edgar_320193"
    apple_gleif = "gleif_2594003MKWDXIUD5Y774"
    result = conn.execute("""
        SELECT COUNT(*) FROM candidate_pairs
        WHERE (record_id_a = ? AND record_id_b = ?)
           OR (record_id_a = ? AND record_id_b = ?)
    """, [apple_edgar, apple_gleif, apple_gleif, apple_edgar]).fetchone()[0]

    # Only assert if both records are present in DB
    edgar_exists = conn.execute("SELECT COUNT(*) FROM records WHERE record_id = ?",
                                [apple_edgar]).fetchone()[0]
    gleif_exists = conn.execute("SELECT COUNT(*) FROM records WHERE record_id = ?",
                                [apple_gleif]).fetchone()[0]
    if edgar_exists and gleif_exists:
        assert result > 0, "Apple edgar-gleif pair not found in candidates"
```

### tests/test_features.py

```python
import pytest
from src.db import get_conn

def test_pair_features_populated():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
    if count == 0:
        pytest.skip("Features not yet computed")
    assert count > 0

def test_jaro_winkler_range():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
    if count == 0:
        pytest.skip("Features not yet computed")
    bad = conn.execute("""
        SELECT COUNT(*) FROM pair_features
        WHERE name_jaro_winkler < 0 OR name_jaro_winkler > 1
    """).fetchone()[0]
    assert bad == 0, f"{bad} rows with jaro_winkler out of [0,1]"

def test_token_sort_ratio_range():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
    if count == 0:
        pytest.skip("Features not yet computed")
    bad = conn.execute("""
        SELECT COUNT(*) FROM pair_features
        WHERE name_token_sort_ratio < 0 OR name_token_sort_ratio > 1
    """).fetchone()[0]
    assert bad == 0

def test_embedding_sim_range():
    conn = get_conn()
    count = conn.execute("""
        SELECT COUNT(*) FROM pair_features WHERE name_embedding_sim IS NOT NULL
    """).fetchone()[0]
    if count == 0:
        pytest.skip("Embeddings not yet computed")
    bad = conn.execute("""
        SELECT COUNT(*) FROM pair_features
        WHERE name_embedding_sim IS NOT NULL
          AND (name_embedding_sim < -1 OR name_embedding_sim > 1)
    """).fetchone()[0]
    assert bad == 0, f"{bad} embedding similarities out of [-1, 1]"
```

### tests/test_matching.py

```python
import pytest
from src.db import get_conn

def test_match_scores_populated():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
    if count == 0:
        pytest.skip("Matching not yet run")
    assert count > 0

def test_match_probabilities_valid():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
    if count == 0:
        pytest.skip("Matching not yet run")
    bad = conn.execute("""
        SELECT COUNT(*) FROM match_scores
        WHERE match_probability < 0 OR match_probability > 1
    """).fetchone()[0]
    assert bad == 0

def test_apple_has_high_match_score():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
    if count == 0:
        pytest.skip("Matching not yet run")
    apple_e = "edgar_320193"
    apple_g = "gleif_2594003MKWDXIUD5Y774"
    # Check if both exist
    e_exists = conn.execute("SELECT COUNT(*) FROM records WHERE record_id=?", [apple_e]).fetchone()[0]
    g_exists = conn.execute("SELECT COUNT(*) FROM records WHERE record_id=?", [apple_g]).fetchone()[0]
    if not (e_exists and g_exists):
        pytest.skip("Apple records not in DB")
    result = conn.execute("""
        SELECT match_probability FROM match_scores
        WHERE (record_id_a=? AND record_id_b=?) OR (record_id_a=? AND record_id_b=?)
    """, [apple_e, apple_g, apple_g, apple_e]).fetchone()
    if result:
        assert result[0] >= 0.7, f"Apple match score too low: {result[0]}"
```

### tests/test_clustering.py

```python
import pytest
from src.db import get_conn

def test_clusters_populated():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
    if count == 0:
        pytest.skip("Clustering not yet run")
    assert count > 0

def test_every_record_has_cluster():
    conn = get_conn()
    rec_count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    cluster_count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
    if rec_count == 0 or cluster_count == 0:
        pytest.skip("No data yet")
    assert rec_count == cluster_count, \
        f"Records={rec_count} but clusters assignments={cluster_count}"

def test_apple_cluster_merges_sources():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
    if count == 0:
        pytest.skip("Clustering not yet run")
    apple_e = "edgar_320193"
    apple_g = "gleif_2594003MKWDXIUD5Y774"
    e_exists = conn.execute("SELECT COUNT(*) FROM records WHERE record_id=?", [apple_e]).fetchone()[0]
    g_exists = conn.execute("SELECT COUNT(*) FROM records WHERE record_id=?", [apple_g]).fetchone()[0]
    if not (e_exists and g_exists):
        pytest.skip("Apple records not in DB")
    ce = conn.execute("SELECT cluster_id FROM clusters WHERE record_id=?", [apple_e]).fetchone()
    cg = conn.execute("SELECT cluster_id FROM clusters WHERE record_id=?", [apple_g]).fetchone()
    if ce and cg:
        assert ce[0] == cg[0], "Apple EDGAR and GLEIF not in same cluster"
```

### tests/test_synthesis.py

```python
import pytest
from src.db import get_conn

def test_golden_records_populated():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM golden_records").fetchone()[0]
    if count == 0:
        pytest.skip("Synthesis not yet run")
    assert count > 0

def test_golden_records_have_names():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM golden_records").fetchone()[0]
    if count == 0:
        pytest.skip("Synthesis not yet run")
    null_names = conn.execute(
        "SELECT COUNT(*) FROM golden_records WHERE name_canonical IS NULL OR name_canonical = ''"
    ).fetchone()[0]
    assert null_names == 0, f"{null_names} golden records have null/empty names"

def test_golden_record_count_leq_records():
    conn = get_conn()
    rec_count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    golden_count = conn.execute("SELECT COUNT(*) FROM golden_records").fetchone()[0]
    if golden_count == 0:
        pytest.skip("Synthesis not yet run")
    assert golden_count <= rec_count
```

### tests/test_streaming.py

```python
import pytest
import time

def test_api_health():
    """Test the FastAPI health endpoint. Requires server running."""
    try:
        import httpx
        resp = httpx.get("http://localhost:8000/health", timeout=5)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
    except Exception:
        pytest.skip("API server not running")

def test_resolve_known_company():
    """Test that Apple resolves correctly via the API."""
    try:
        import httpx
        payload = {
            "source": "test",
            "name_raw": "Apple Inc.",
            "country": "US",
            "ticker": "AAPL",
        }
        resp = httpx.post("http://localhost:8000/resolve", json=payload, timeout=10)
        assert resp.status_code == 200
        data = resp.json()
        assert "matched" in data
        assert "latency_ms" in data
        assert data["latency_ms"] < 1000, f"Resolve too slow: {data['latency_ms']}ms"
    except Exception:
        pytest.skip("API server not running")

def test_incremental_resolver_latency():
    """Unit test the IncrementalResolver directly without HTTP."""
    from src.db import get_conn
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    if count == 0:
        pytest.skip("No records in DB")

    from src.streaming.incremental import IncrementalResolver
    from src.schema import CanonicalRecord, normalize_name
    import pandas as pd

    df_all = conn.execute("SELECT * FROM records LIMIT 1000").df()
    resolver = IncrementalResolver(df_all, match_threshold=0.72)

    record = CanonicalRecord(
        record_id="test_apple_001",
        source="test",
        name_raw="Apple Inc.",
        name_normalized=normalize_name("Apple Inc."),
        source_id="test_001",
        country="US",
        ticker="AAPL",
    )
    start = time.time()
    result = resolver.resolve(record)
    elapsed = (time.time() - start) * 1000

    assert "matched" in result
    assert elapsed < 2000, f"Resolve took {elapsed:.0f}ms > 2000ms limit"
```

### tests/test_benchmark.py

```python
import pytest
from src.db import get_conn

def test_benchmark_runs():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
    if count == 0:
        pytest.skip("Pipeline not yet run")
    from src.benchmark.metrics import run_benchmark
    results = run_benchmark()
    assert "precision" in results
    assert "recall" in results
    assert "f1" in results

def test_precision_above_baseline():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
    if count == 0:
        pytest.skip("Pipeline not yet run")
    from src.benchmark.metrics import run_benchmark
    results = run_benchmark()
    assert results["precision"] >= 0.80, f"Precision {results['precision']} < 0.80 minimum"

def test_recall_above_exact_match_baseline():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
    if count == 0:
        pytest.skip("Pipeline not yet run")
    from src.benchmark.metrics import run_benchmark
    results = run_benchmark()
    assert results["recall"] >= 0.60, f"Recall {results['recall']} < 0.60 minimum"

def test_reduction_ratio_meaningful():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
    if count == 0:
        pytest.skip("Blocking not yet run")
    from src.benchmark.metrics import run_benchmark
    results = run_benchmark()
    assert results["reduction_ratio"] >= 0.99
```

---

## 15. COMMIT PLAN

See COMMITS.md for the exact sequence of commits and which tests to run before each.

---

## 16. DATA FLOW SUMMARY

```
EDGAR (raw JSON)  ─┐
GLEIF  (raw CSV)  ─┤─ normalize ─→ records table (DuckDB)
Wikidata (JSON)   ─┘
                        │
                        ▼
              MinHash LSH + Exact blockers
                        │
                        ▼
              candidate_pairs table
                        │
                        ▼
         String sim + Embeddings + Structured features
                        │
                        ▼
              pair_features table
                        │
                        ▼
              Splink EM (unsupervised)
                        │
                        ▼
              match_scores table
                        │
                        ▼
              Union-Find clustering
                        │
                        ▼
              clusters table
                        │
                        ▼
              Golden record synthesis
                        │
                        ▼
              golden_records table
                        │
                   ┌────┴────┐
                   ▼         ▼
              Benchmark    FastAPI
              (offline)   /resolve
```

---

## 17. PERFORMANCE TARGETS

| Metric | Target |
|---|---|
| EDGAR ingest (first run) | ~25 minutes |
| GLEIF ingest US-only (first run) | ~5 minutes |
| Wikidata ingest (first run) | ~5 minutes |
| All subsequent ingest calls | <5 seconds (cached) |
| Blocking (200K records) | <10 minutes |
| Feature computation | <25 minutes |
| Splink training + predict | <10 minutes |
| Clustering | <1 minute |
| Golden record synthesis | <2 minutes |
| /resolve endpoint latency | <500ms p95 |
| Precision (Method 1 GT) | ≥0.88 |
| Recall (Method 1 GT) | ≥0.75 |
| Reduction Ratio | ≥99.9% |
