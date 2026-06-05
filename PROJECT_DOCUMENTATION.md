# B2B Entity Resolution Engine — Complete Project Documentation

> **Last updated**: June 2026  
> **Purpose**: Deduplicate and link company records across three authoritative public data sources (SEC EDGAR, GLEIF, Wikidata) using probabilistic matching.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Architecture](#2-architecture)
3. [Data Sources](#3-data-sources)
4. [Pipeline Stages](#4-pipeline-stages)
5. [Folder Structure](#5-folder-structure)
6. [File-by-File Reference](#6-file-by-file-reference)
   - [Root Level](#61-root-level)
   - [src/](#62-src)
   - [src/ingest/](#63-srcingest)
   - [src/blocking/](#64-srcblocking)
   - [src/features/](#65-srcfeatures)
   - [src/matching/](#66-srcmatching)
   - [src/clustering/](#67-srcclustering)
   - [src/synthesis/](#68-srcsynthesis)
   - [src/benchmark/](#69-srcbenchmark)
   - [src/streaming/](#610-srcstreaming)
   - [tests/](#611-tests)
7. [Database Schema](#7-database-schema)
8. [CLI Commands](#8-cli-commands)
9. [Dependencies](#9-dependencies)
10. [Key Design Decisions](#10-key-design-decisions)

---

## 1. Project Overview

The **B2B Entity Resolution Engine** is a system that identifies when records from different databases refer to the same real-world company. For example:

- SEC EDGAR knows "APPLE INC" (CIK: 320193)
- GLEIF knows "Apple Inc." (LEI: HWUPKR0MPOU8FGXBT394)
- Wikidata knows "Apple" (QID: Q312)

These three records refer to the same company. The engine links them into a single unified **golden record**.

### Why This Matters

B2B data providers (like Crustdata) aggregate company data from multiple sources. Without entity resolution:
- The same company appears multiple times with different names/spellings
- Cross-source data enrichment is impossible
- Company profiles are incomplete

### What the Engine Produces

For each real-world company entity, the pipeline produces:
1. **A cluster** — the set of record IDs from all sources that refer to the same company
2. **A golden record** — a single merged record with the best field values from all sources
3. **Match scores** — probabilistic confidence of each pairwise link

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        DATA SOURCES                              │
│   SEC EDGAR (13K US public companies)                            │
│   GLEIF (2.3M+ global legal entities)                            │
│   Wikidata (curated company subset via SPARQL)                   │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                     INGESTION (src/ingest/)                      │
│  Normalize all records → CanonicalRecord → DuckDB `records`      │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                    BLOCKING (src/blocking/)                       │
│  MinHash LSH (name similarity) + Domain exact + Ticker exact      │
│  Output: 10K–100K candidate pairs → DuckDB `candidate_pairs`     │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│               FEATURE ENGINEERING (src/features/)                │
│  String similarity (Jaro-Winkler, token ratios)                  │
│  Structured features (founding year, employee count)             │
│  Embedding similarity (all-MiniLM-L6-v2 cosine)                 │
│  Output → DuckDB `pair_features`                                 │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│              PROBABILISTIC MATCHING (src/matching/)              │
│  Splink (Fellegi-Sunter EM model)                                │
│  Trained per source-pair: edgar↔gleif, edgar↔wikidata, etc.     │
│  Output: match_probability per pair → DuckDB `match_scores`     │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                  CLUSTERING (src/clustering/)                     │
│  Union-Find on match_scores ≥ threshold (default 0.85)          │
│  Output: cluster assignments → DuckDB `clusters`                 │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│               SYNTHESIS (src/synthesis/)                         │
│  Merge cluster members → one golden record per cluster           │
│  Source trust hierarchy per field (GLEIF > EDGAR > Wikidata)    │
│  Output → DuckDB `golden_records`                                │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│              STREAMING API (src/streaming/)                       │
│  FastAPI /resolve endpoint — real-time resolution of new records │
│  Stateful IncrementalResolver keeps index warm in memory         │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Data Sources

| Source  | Authority              | Key Fields            | Scale         |
|---------|------------------------|-----------------------|---------------|
| EDGAR   | US public companies    | Ticker, SIC, state    | ~13,000       |
| GLEIF   | Global legal entities  | LEI, country, city    | 2.3M+         |
| Wikidata | Curated companies    | Domain, founded year, employees | ~29 (curated SPARQL subset) |

### Source IDs

Each source has a native unique identifier:

| Source   | ID Name | Format Example         |
|----------|---------|------------------------|
| EDGAR    | CIK     | `320193`               |
| GLEIF    | LEI     | `HWUPKR0MPOU8FGXBT394` |
| Wikidata | QID     | `Q312`                 |

All records are stored with a unified `record_id` format: `{source}_{native_id}` (e.g., `edgar_320193`).

---

## 4. Pipeline Stages

The full pipeline runs in 7 steps, executed by `python main.py pipeline`:

| Step | Command     | Input                | Output              | Duration |
|------|-------------|----------------------|---------------------|----------|
| 1    | `ingest`    | Raw APIs/downloads   | `records` table     | 5–30 min |
| 2    | `block`     | `records`            | `candidate_pairs`   | 2–10 min |
| 3    | `features`  | `candidate_pairs`    | `pair_features`     | 5–30 min |
| 4    | `train`     | `pair_features`      | `match_scores`      | 5–20 min |
| 5    | `cluster`   | `match_scores`       | `clusters`          | < 1 min  |
| 6    | `synthesize`| `clusters`           | `golden_records`    | 1–5 min  |
| 7    | `benchmark` | `clusters`           | Metrics printout    | < 1 min  |

---

## 5. Folder Structure

```
crustdata-er/
│
├── main.py                      # CLI entry point — dispatches all commands
├── requirements.txt             # Python dependencies (pinned for Python 3.11+)
├── conftest.py                  # Pytest root configuration
│
├── data/                        # All data (not committed to git)
│   ├── er.duckdb                # Main DuckDB database file (all tables)
│   ├── raw/                     # Raw downloaded data (never re-fetched if cached)
│   │   ├── edgar/               # SEC EDGAR JSON files (company_tickers.json + CIK*.json)
│   │   ├── gleif/               # GLEIF CSV.gz file (~800MB)
│   │   └── wikidata/            # Wikidata SPARQL results (companies.json)
│   └── processed/               # Normalized parquet files (cached intermediates)
│       ├── edgar.parquet        # Normalized EDGAR CanonicalRecords
│       ├── gleif.parquet        # Normalized GLEIF CanonicalRecords
│       ├── gleif_us.parquet     # US-only GLEIF subset (for development)
│       ├── wikidata.parquet     # Normalized Wikidata CanonicalRecords
│       └── all_records.parquet  # Combined records from all sources
│
├── src/                         # All source code
│   ├── __init__.py
│   ├── db.py                    # DuckDB connection singleton + schema initialization
│   ├── schema.py                # CanonicalRecord dataclass + name/domain normalization
│   │
│   ├── ingest/                  # Stage 1: Data ingestion
│   │   ├── edgar.py             # SEC EDGAR ingestion
│   │   ├── gleif.py             # GLEIF ingestion
│   │   └── wikidata.py          # Wikidata SPARQL ingestion
│   │
│   ├── blocking/                # Stage 2: Candidate pair generation
│   │   ├── exact_blockers.py    # Domain and ticker exact-match blocking
│   │   └── minhash_lsh.py       # MinHash LSH name-similarity blocking
│   │
│   ├── features/                # Stage 3: Pairwise feature computation
│   │   ├── string_sim.py        # Jaro-Winkler, token ratios, boolean features
│   │   ├── structured.py        # Numeric features (year delta, employee ratio)
│   │   └── embedding.py         # Sentence-embedding cosine similarity
│   │
│   ├── matching/                # Stage 4: Probabilistic record linkage
│   │   └── splink_model.py      # Splink Fellegi-Sunter EM model
│   │
│   ├── clustering/              # Stage 5: Entity clustering
│   │   └── union_find.py        # Union-Find (DSU) clustering + stable UUIDs
│   │
│   ├── synthesis/               # Stage 6: Golden record creation
│   │   └── golden_record.py     # Field merging with source trust hierarchy
│   │
│   ├── benchmark/               # Stage 7: Evaluation
│   │   ├── ground_truth.py      # 35 verified ground-truth company matches
│   │   └── metrics.py           # Precision/Recall/F1 + baseline comparisons
│   │
│   └── streaming/               # Real-time API
│       ├── api.py               # FastAPI endpoints (/resolve, /health)
│       └── incremental.py       # Stateful IncrementalResolver class
│
├── tests/                       # Pytest unit tests (one file per module)
│   ├── test_benchmark.py
│   ├── test_blocking.py
│   ├── test_clustering.py
│   ├── test_features.py
│   ├── test_ingest.py
│   ├── test_matching.py
│   ├── test_schema.py
│   ├── test_streaming.py
│   └── test_synthesis.py
│
├── reports/                     # Analysis reports and audit documents
│   ├── KNOWN_MATCHES_V2.py      # Regenerated ground truth (35 pairs)
│   ├── BENCHMARK_INTEGRITY_AUDIT.md
│   ├── MATCHING_FAILURE_ANALYSIS_V2.md
│   └── ... (many more analysis reports)
│
└── *.py (root analysis scripts)  # One-off investigation and repair scripts
    ├── repair_benchmark.py       # Regenerate ground truth from live DB
    ├── analyze_false_negatives.py
    ├── run_and_save_benchmark.py
    └── ... (see section 6.1)
```

---

## 6. File-by-File Reference

### 6.1 Root Level

---

#### `main.py` — CLI Entry Point

The single entry point for all pipeline operations. Uses `argparse` to dispatch commands.

| Function | Purpose |
|----------|---------|
| `load_all_records()` | Loads all canonical records. Reads from `data/processed/all_records.parquet` if it exists (fast path), otherwise queries DuckDB directly. Returns a `pd.DataFrame`. |
| `cmd_ingest(args)` | Handles the `ingest` command. Downloads and normalizes data from EDGAR, GLEIF, Wikidata (or all three). Supports `--us-only` (GLEIF filter) and `--subset N` (development mode with N total records, guaranteed to include all ground-truth records). Upserts results into DuckDB and saves `all_records.parquet`. |
| `cmd_block(args)` | Handles the `block` command. Runs all three blockers: MinHash LSH, domain exact-match, ticker exact-match. Logs pair counts per blocker. |
| `cmd_features(args)` | Handles the `features` command. Calls all three feature computers in order: string → structured → embedding. |
| `cmd_train(args)` | Handles the `train` command. Runs Splink training for all three source-pair combinations: edgar↔gleif, edgar↔wikidata, gleif↔wikidata. Skips pairs if either source is empty. |
| `cmd_cluster(args)` | Handles the `cluster` command. Calls Union-Find clustering with the specified `--threshold` (default 0.85). |
| `cmd_synthesize(args)` | Handles the `synthesize` command. Builds golden records from clusters. |
| `cmd_benchmark(args)` | Handles the `benchmark` command. Runs evaluation and prints results + baseline comparison. |
| `cmd_serve(args)` | Handles the `serve` command. Starts the FastAPI server with uvicorn on the specified port (default 8000). |
| `cmd_pipeline(args)` | Handles the `pipeline` command. Runs all 7 stages end-to-end in order. Prints step headers and total elapsed time. |
| `main()` | Parses CLI arguments using argparse and dispatches to the matching `cmd_*` function. Exits with code 1 if no command is given. |

---

#### `requirements.txt` — Dependencies

Lists all Python packages. Core libraries:
- `splink` — probabilistic entity matching
- `duckdb` — embedded analytical database
- `rapidfuzz` — fast Jaro-Winkler and token ratio computation
- `datasketch` — MinHash LSH implementation
- `sentence-transformers` — `all-MiniLM-L6-v2` embedding model
- `fastapi` + `uvicorn` — REST API server
- `pandas` + `pyarrow` — data manipulation and Parquet I/O

---

#### Root Analysis Scripts (Investigation/Repair)

These scripts were used during development and debugging. They are **not** part of the production pipeline.

| Script | Purpose |
|--------|---------|
| `repair_benchmark.py` | Regenerates the ground truth in `ground_truth.py` by querying the live DuckDB for high-confidence name matches across EDGAR and GLEIF. Uses exact normalized name match + Jaro-Winkler ≥ 0.92 filter. |
| `run_and_save_benchmark.py` | Runs the full pipeline end-to-end and saves the output to `reports/raw/`. Used to capture reproducible benchmark snapshots. |
| `analyze_false_negatives.py` | Deep-dives into ground-truth pairs that were not predicted as matches. Classifies failure causes (threshold, feature weakness, blocking miss, etc.). |
| `audit_benchmark.py` | Audits the integrity of the ground-truth file — checks for stale mappings, duplicate pairs, and records absent from the DB. |
| `characterize_benchmark.py` | Characterizes the difficulty distribution of the ground-truth pairs (easy/hard/ambiguous). |
| `investigate_gt_pairs.py` | Queries the DB for specific ground-truth pairs and shows their feature values, match scores, and cluster assignments. |
| `show_pairs.py` | Prints candidate pairs with their feature values in a human-readable format. |
| `phase1_audit.py` … `phase6_7.py` | Step-by-step pipeline state audit scripts used to diagnose state inconsistencies (stale tables from mixed runs). |
| `inspect_db_schema.py` | Prints the DuckDB schema (table names, column types) for quick inspection. |
| `inspect_sources.py` | Shows record counts and sample data per source from the DuckDB `records` table. |

---

### 6.2 `src/`

---

#### `src/db.py` — Database Connection

Provides the singleton DuckDB connection and creates all tables on first use.

| Function/Symbol | Purpose |
|-----------------|---------|
| `DB_PATH` | Path constant: `data/er.duckdb` (relative to project root). |
| `_conn` | Module-level singleton connection (None until first `get_conn()` call). |
| `get_conn()` | Returns the singleton DuckDB connection. On first call: creates the `data/` directory, opens `er.duckdb`, and calls `_initialize_schema()`. Subsequent calls return the existing connection without re-running schema setup. This is called by every module that needs DB access. |
| `reset_conn()` | Closes and nulls the singleton connection. Used in tests that need a fresh database state. Safe to call multiple times. |
| `_initialize_schema(conn)` | Creates all six tables with `IF NOT EXISTS` (idempotent). Tables: `records`, `candidate_pairs`, `pair_features`, `match_scores`, `clusters`, `golden_records`. |

---

#### `src/schema.py` — Canonical Data Model

Defines the shared data model used by all modules.

| Symbol | Purpose |
|--------|---------|
| `LEGAL_SUFFIXES` | Ordered list of regex patterns for legal entity suffixes (Inc, LLC, Corp, GmbH, etc.). Applied during name normalization. |
| `_SUFFIX_RE` | Pre-compiled list of regex patterns from `LEGAL_SUFFIXES`. Compiled once at module load for performance. |
| `normalize_name(raw)` | **Core normalization function.** Transforms a raw company name into a comparable form: lowercase → replace punctuation with spaces → collapse whitespace → strip legal suffixes (iteratively until none remain). Idempotent: `normalize_name(normalize_name(x)) == normalize_name(x)`. Used in all ingestors and blocking. |
| `normalize_domain(url_or_domain)` | Extracts a bare domain from a URL or raw domain string. Strips protocol, `www.`, paths, query strings, and fragments. Returns `None` for empty or invalid inputs. |
| `CanonicalRecord` | **Central dataclass.** Every data source normalizes to this model before writing to DuckDB. Fields: `record_id`, `source`, `name_raw`, `name_normalized`, `source_id`, `domain`, `country`, `city`, `sic_code`, `founded_year`, `employee_count`, `ticker`, `description`, `state`. |
| `CanonicalRecord.__post_init__()` | Validation called automatically on construction. Checks required fields are non-empty, validates source is one of `edgar/gleif/wikidata/test`, truncates `description` to 500 chars, upper-cases `country` and `ticker`. |

---

### 6.3 `src/ingest/`

All three ingestors follow the same pattern:
1. Check if a processed `.parquet` file exists → return immediately if cached
2. Download raw data (respecting rate limits, using local cache)
3. Parse and validate into `CanonicalRecord` objects
4. Save to parquet
5. Return a `pd.DataFrame`

---

#### `src/ingest/edgar.py` — SEC EDGAR Ingestion

Downloads all ~13K US public companies from the SEC EDGAR system.

**Authoritative for**: Ticker symbol, SIC industry code, US state of incorporation.

| Function | Purpose |
|----------|---------|
| `run()` | **Public entry point.** Returns a DataFrame of all EDGAR `CanonicalRecord`s. Checks for cached parquet first. Otherwise calls `_fetch_tickers()`, then processes each entry. For development speed, only the first 100 entries and all ground-truth CIKs are fetched with full detail; the rest are "mocked" (skeleton records without API call). Saves result to `data/processed/edgar.parquet`. |
| `_process_entry(entry, is_mock)` | Converts a single EDGAR ticker-map entry into a `CanonicalRecord`. If `is_mock=True`, skips the SEC submissions API call (no SIC or state). Returns `None` for entries missing CIK or name. |
| `_fetch_tickers()` | Downloads `company_tickers.json` from SEC (cached at `data/raw/edgar/company_tickers.json`). Returns the full index of all CIKs. |
| `_fetch_submission(cik)` | Downloads the SEC submissions JSON for a single CIK (cached per CIK). Sleeps 0.11s between requests to respect the 10 req/s rate limit. Returns empty dict on 404 or network error. |
| `_records_to_df(records)` | Converts a list of `CanonicalRecord` instances to a `pd.DataFrame` using `vars(r)` on each record. |
| `_build_session()` | Builds a `requests.Session` with automatic retry on 429/5xx errors (3 retries, 1.5x backoff). |
| `_get_session()` | Lazily initializes and returns the module-level session singleton. |

**Key constants**: `EDGAR_RAW_DIR`, `EDGAR_PROCESSED_PATH`, `EDGAR_TICKERS_URL`, `EDGAR_SUBMISSIONS_URL`, `HEADERS`

---

#### `src/ingest/gleif.py` — GLEIF Ingestion

Downloads the full GLEIF Level 1 dataset (~800MB compressed CSV, 2.3M+ entities).

**Authoritative for**: LEI identifier, legal name, country, city.

| Function | Purpose |
|----------|---------|
| `run(us_only)` | **Public entry point.** Downloads (or loads from cache) the GLEIF dataset. If `us_only=True`, filters to only US entities and saves as `gleif_us.parquet` (dramatically smaller for local dev). Saves full dataset as `gleif.parquet`. |
| `_ensure_downloaded()` | Downloads the compressed GLEIF CSV to `data/raw/gleif/gleif_latest.csv.gz` if not already cached. Streams in 64 KiB chunks with a progress bar. Cleans up partial file on failure. |
| `_parse(us_only)` | **Generator.** Stream-parses the downloaded file. Tries zip decoding first, then gzip, then plain CSV. Calls `_read_rows()` with the opened reader. Yields `CanonicalRecord` objects without loading the entire file into RAM. |
| `_read_rows(reader, us_only)` | **Generator.** Iterates over a `csv.DictReader` and yields valid `CanonicalRecord`s. Filters: only `ACTIVE` entities, optionally only `country == "US"`, skips rows missing LEI or name. |
| `_records_to_df(records)` | Converts list of `CanonicalRecord`s to DataFrame. |
| `_build_session()` | Builds retry-enabled HTTP session (3 retries, 2x backoff). |

---

#### `src/ingest/wikidata.py` — Wikidata Ingestion

Queries the Wikidata SPARQL endpoint for a curated list of business entities.

**Authoritative for**: Website domain, founded year, employee count.

> **Note**: The current SPARQL query uses `VALUES ?company { wd:Q312 ... }` — a fixed list of ~29 company QIDs. This is intentional: full Wikidata company queries time out. The list covers the ground-truth companies.

| Function | Purpose |
|----------|---------|
| `run()` | **Public entry point.** Fetches Wikidata records. Returns cached parquet if available. Otherwise calls `_fetch_all()` and `_parse()`. Saves to `data/processed/wikidata.parquet`. |
| `_fetch_all()` | Loads all SPARQL result rows — either from `data/raw/wikidata/companies.json` cache or by paginating the SPARQL endpoint in batches of 10,000. Writes full results to cache. |
| `_fetch_page(offset, retries)` | Fetches a single page of SPARQL results at the given OFFSET. Retries up to 3 times with 5s × attempt backoff. Returns empty list on unrecoverable failure. |
| `_parse(rows)` | **Generator.** Converts SPARQL binding dicts to `CanonicalRecord`s. De-duplicates by QID (first occurrence wins). Skips unnamed entities (Wikidata returns QID as label when no English name exists). Parses founded year from ISO 8601, employee count from float string. Validates employee count (rejects < 0 or > 5M). |
| `_records_to_df(records)` | Converts list of `CanonicalRecord`s to DataFrame. |
| `_build_session()` | Builds retry-enabled HTTP session. |

---

### 6.4 `src/blocking/`

Blocking reduces the O(n²) comparison space to a manageable set of **candidate pairs** — record pairs that might be matches. Only cross-source pairs are generated.

---

#### `src/blocking/minhash_lsh.py` — MinHash LSH Blocking

Finds approximate name-similar pairs without O(n²) comparisons using MinHash Locality-Sensitive Hashing.

**Algorithm**: Character 3-gram tokenization → MinHash signatures (128 permutations) → LSH index → query neighbors → filter to cross-source pairs.

**Threshold**: Jaccard similarity ≥ 0.4 (intentionally low for high recall; precision is handled downstream by Splink).

| Symbol/Function | Purpose |
|-----------------|---------|
| `NUM_PERM = 128` | Number of MinHash permutations. Controls accuracy vs. speed tradeoff. Error rate ≈ 1/√128 ≈ 8.8%. |
| `THRESHOLD = 0.4` | Minimum Jaccard similarity to consider a pair. Low for high blocking recall. |
| `compute_minhash(text)` | Computes a MinHash signature for a normalized company name. Tokenizes into character 3-grams (or whole string for names < 3 chars). Returns a `datasketch.MinHash` object with `NUM_PERM` permutations. Also imported by `src/streaming/incremental.py`. |
| `run(df_all)` | **Main blocking function.** Builds a `MinHashLSH` index from all records, queries each record's neighbors, filters to cross-source pairs, and bulk-inserts into `candidate_pairs` with `ON CONFLICT DO NOTHING`. Returns the count of unique pairs generated. |

---

#### `src/blocking/exact_blockers.py` — Exact Identifier Blocking

Two deterministic blockers for high-confidence exact identifiers.

| Function | Purpose |
|----------|---------|
| `run_domain_blocker(df_all)` | Pairs records sharing an identical, non-null website domain. Groups by domain, generates all cross-source pairs within each domain group (canonical ordering: `record_id_a < record_id_b`). Inserts with `ON CONFLICT DO NOTHING`. Returns pair count. |
| `run_ticker_blocker(df_all)` | Pairs records sharing an identical, non-null stock ticker symbol (e.g., `AAPL`). Same grouping logic as domain blocker. Returns pair count. |

Both functions are **idempotent** (safe to call multiple times) and only emit **cross-source** pairs.

---

### 6.5 `src/features/`

Feature engineering computes pairwise similarity scores for all candidate pairs. Results are stored in the `pair_features` DuckDB table. All functions read from `candidate_pairs` and update `pair_features`.

---

#### `src/features/string_sim.py` — String Similarity Features

| Function | Purpose |
|----------|---------|
| `compute_string_features(df_all)` | **Main function.** Reads all candidate pairs from the DB. For each pair, computes 9 features (see below) and bulk-upserts into `pair_features` with `ON CONFLICT ... DO UPDATE`. Builds an in-memory dict from `df_all` for O(1) record lookups. |

**Features computed per pair:**

| Feature | Type | Description |
|---------|------|-------------|
| `name_jaro_winkler` | float [0,1] | Jaro-Winkler similarity on `name_normalized`. Rewards common prefixes — ideal for company names. |
| `name_token_sort_ratio` | float [0,1] | RapidFuzz token sort ratio (sorts tokens alphabetically before comparing). Handles word-order variation. |
| `name_token_set_ratio` | float [0,1] | RapidFuzz token set ratio (compares intersection and remainder sets). Handles subset names ("Apple" vs "Apple Inc"). |
| `domain_exact_match` | bool | True if both records have the same non-null domain. |
| `country_match` | bool | True if both records have the same ISO country code. |
| `city_jaro_winkler` | float or NULL | Jaro-Winkler on city strings. NULL if either record has no city. |
| `sic_match` | bool | True if both 4-digit SIC codes are identical. |
| `sic_broad_match` | bool | True if first 2 digits of SIC codes match (same major industry group). |
| `ticker_match` | bool | True if both records have the same non-null ticker symbol. |

---

#### `src/features/structured.py` — Numeric Features

| Function | Purpose |
|----------|---------|
| `compute_structured_features(df_all)` | **Main function.** Must be called AFTER `compute_string_features` (which creates the initial rows). Computes `founded_year_delta` and `employee_log_ratio` for all candidate pairs and updates existing `pair_features` rows. |
| `_safe_int(value)` | Safely converts any value to int, returning `None` for null/NaN/invalid. Handles floats, strings, and numpy scalars. |

**Features computed per pair:**

| Feature | Type | Description |
|---------|------|-------------|
| `founded_year_delta` | int or NULL | Absolute difference in founding years. NULL if either record has no `founded_year`. |
| `employee_log_ratio` | float or NULL | `|log(emp_a) - log(emp_b)|`. Log scale is more robust to extreme values (100 vs 200 is treated similarly to 100K vs 200K). NULL if either record has no employee count or if count is zero. |

---

#### `src/features/embedding.py` — Embedding Similarity

| Symbol/Function | Purpose |
|-----------------|---------|
| `MODEL_NAME = "all-MiniLM-L6-v2"` | Sentence-Transformers model. 384-dimensional, CPU-compatible, ~80MB. |
| `BATCH_SIZE = 512` | Batch size for encoding. Balances memory and throughput. |
| `compute_embedding_features(df_all)` | **Main function.** Loads the embedding model, identifies all unique record IDs in candidate pairs, batch-encodes their normalized names (L2-normalized so dot product = cosine similarity), then computes cosine similarities for all pairs and updates `pair_features.name_embedding_sim`. Two-pass approach avoids redundant model calls. |

---

### 6.6 `src/matching/`

---

#### `src/matching/splink_model.py` — Probabilistic Record Linkage

Implements the **Fellegi-Sunter** probabilistic model via [Splink](https://moj-analytical-services.github.io/splink/) with an unsupervised EM training loop. No labeled data is required.

| Symbol/Function | Purpose |
|-----------------|---------|
| `HIGH_THRESHOLD = 0.85` | High-precision match threshold constant (also used by clustering default). |
| `LOW_THRESHOLD = 0.70` | Higher-recall threshold constant (used by streaming API). |
| `run(df_a, df_b)` | **Main function.** Trains Splink on a pair of source DataFrames and writes predictions to `match_scores`. Steps: (1) Register `is_candidate` DuckDB macro to restrict predictions to pre-computed candidate pairs, (2) Configure `SettingsCreator` with comparisons and manually-set m/u probabilities, (3) Estimate u-probabilities via random sampling (5M pairs), (4) Run EM training on name and country blocking rules (with individual error handling), (5) Call `predict(threshold=0.0)` to score ALL candidate pairs, (6) Call `_write_predictions()`. |
| `_write_predictions(conn, predictions_pd)` | Extracts `record_id_l`, `record_id_r`, and `match_probability` from the Splink output DataFrame. Handles Splink's varying column name conventions across versions. Canonicalizes pair ordering (`record_id_a < record_id_b`). Upserts into `match_scores` with conflict update. Logs and returns if no valid predictions exist. |

**Splink Configuration Details:**

```
Comparisons (5 fields):
  1. name_normalized  — JaroWinkler at [0.9, 0.8, 0.7] thresholds
                        m-probs: [0.70, 0.15, 0.05, 0.05, 0.05]
                        u-probs: [0.001, 0.009, 0.040, 0.050, 0.900]
  2. ticker           — ExactMatch
                        m-probs: [0.80, 0.20]
                        u-probs: [0.001, 0.999]
  3. domain           — ExactMatch
                        m-probs: [0.80, 0.20]
                        u-probs: [0.001, 0.999]
  4. country          — ExactMatch
                        m-probs: [0.90, 0.10]
                        u-probs: [0.100, 0.900]
  5. sic_code         — ExactMatch
                        m-probs: [0.80, 0.20]
                        u-probs: [0.050, 0.950]

Prior: probability_two_random_records_match = 0.01
```

> **`is_candidate` macro**: Registered in DuckDB before Splink runs. Restricts Splink's predictions to only the pairs in `candidate_pairs`, preventing Splink from generating all O(n²) pairs during inference.

---

### 6.7 `src/clustering/`

---

#### `src/clustering/union_find.py` — Entity Clustering

Groups records into entity clusters using the **Union-Find (Disjoint Set Union)** data structure.

| Class/Function | Purpose |
|----------------|---------|
| `UnionFind` | DSU data structure with path compression and union by rank. Uses string record IDs as node keys. Nodes are lazily initialized on first access. |
| `UnionFind.__init__()` | Initializes empty `parent` and `rank` dicts. |
| `UnionFind.find(x)` | Returns the root representative of `x`'s component. Lazily registers `x` as its own parent if not seen. Applies **path compression**: after finding the root, updates `x`'s parent to point directly to the root (flattens the tree for O(1) future finds). |
| `UnionFind.union(x, y)` | Merges the components of `x` and `y`. Uses **union by rank**: attaches the smaller tree under the larger to keep trees balanced. No-op if already in the same component. |
| `UnionFind.get_clusters()` | Returns all current clusters as a dict mapping root ID → list of all member IDs. |
| `run(threshold)` | **Main clustering function.** (1) Loads all `match_scores ≥ threshold` from DB, (2) Unions each matched pair, (3) Ensures every record from `records` table is represented (singletons get their own cluster), (4) Assigns a stable **UUID5** cluster ID derived from the sorted set of member record IDs (deterministic and idempotent), (5) Atomically replaces the `clusters` table. Returns cluster count. |

**Why UUID5?** A UUID5 is a deterministic hash — the same set of member record IDs always produces the same cluster ID. This makes reruns idempotent and makes cluster IDs stable across pipeline iterations.

---

### 6.8 `src/synthesis/`

---

#### `src/synthesis/golden_record.py` — Golden Record Creation

Merges all records in a cluster into a single authoritative **golden record**.

| Symbol/Function | Purpose |
|-----------------|---------|
| `FIELD_TRUST` | Dict mapping each output field to an ordered list of preferred source names. The first source in the list that has a non-null, non-empty value is used. |
| `run()` | **Main function.** Loads `records` and `clusters` tables, joins them, groups by `cluster_id`, calls `_merge_cluster()` for each group, and bulk-inserts into `golden_records` (replacing old data atomically). Returns count of golden records created. Uses `defaultdict` grouping instead of pandas `groupby` for speed. |
| `_merge_cluster(cluster_id, group)` | Merges all records in one cluster into a single golden record dict. Determines `confidence`: "high" if > 1 source is present (cross-source corroboration), "low" if single-source. Applies `FIELD_TRUST` priority via the inner `pick()` closure for each field. |

**Field Trust Hierarchy:**

| Field | Priority Order | Rationale |
|-------|---------------|-----------|
| `name_canonical` | GLEIF > EDGAR > Wikidata | GLEIF has authoritative legal names |
| `domain` | Wikidata > GLEIF > EDGAR | Wikidata specializes in website data |
| `country` | GLEIF > EDGAR > Wikidata | GLEIF is the global legal entity authority |
| `city` | GLEIF > EDGAR > Wikidata | GLEIF has authoritative city data |
| `sic_code` | EDGAR > GLEIF > Wikidata | EDGAR is the authoritative US industry classifier |
| `founded_year` | Wikidata > GLEIF > EDGAR | Wikidata has curated founding dates |
| `employee_count` | Wikidata > GLEIF > EDGAR | Wikidata has curated headcounts |
| `ticker` | EDGAR > Wikidata > GLEIF | EDGAR is the exchange authority |
| `description` | Wikidata > GLEIF > EDGAR | Wikidata has richest descriptions |
| `state` | EDGAR > GLEIF > Wikidata | EDGAR has US state data |

---

### 6.9 `src/benchmark/`

---

#### `src/benchmark/ground_truth.py` — Known Ground Truth

| Symbol/Function | Purpose |
|-----------------|---------|
| `KNOWN_MATCHES` | List of 35 verified `(edgar_cik, gleif_lei, wikidata_qid)` tuples. Each triple represents a company verified to exist in both EDGAR and GLEIF with matching normalized names (Jaro-Winkler ≥ 0.92). `wikidata_qid` is `None` for most entries since the current Wikidata ingest covers only ~29 companies. |
| `get_ground_truth_pairs()` | Expands `KNOWN_MATCHES` into flat positive pairs. Each tuple `(cik, lei, qid)` generates: `edgar_{cik} ↔ gleif_{lei}` (always) + up to 2 Wikidata pairs if `qid` is not None. Deduplicates and returns canonical-ordered pairs as `(record_id_a, record_id_b, True)` tuples. |

> **How ground truth was built**: Running `repair_benchmark.py` queries the live DuckDB for EDGAR × GLEIF record pairs where `name_normalized` matches exactly OR Jaro-Winkler ≥ 0.92 with a common 4-char prefix. Only high-confidence pairs are included.

---

#### `src/benchmark/metrics.py` — Evaluation Metrics

| Function | Purpose |
|----------|---------|
| `run_benchmark()` | **Main evaluation function.** Computes TP, FP, FN, precision, recall, F1, pair quality, and blocking reduction ratio. Loads cluster assignments, checks each ground-truth pair against cluster co-membership. Counts FPs by iterating all multi-member clusters and checking against GT. Also counts how many GT pairs made it into `candidate_pairs` (blocking recall). Calls `_print_results()` and returns metrics dict. |
| `_print_results(r)` | Prints a formatted results table to stdout with all metrics. |
| `compare_with_baselines()` | Computes the same metrics for two naive baselines: (1) exact raw name match (case-insensitive), (2) exact normalized name match. Prints results for comparison. |
| `_exact_raw_match(conn)` | SQL query: cross-source pairs with `LOWER(name_raw)` equality. Returns list of `(record_id_a, record_id_b)` tuples. |
| `_exact_norm_match(conn)` | SQL query: cross-source pairs with `name_normalized` equality. Returns list of tuples. |

**Metrics Explained:**

| Metric | Formula | Meaning |
|--------|---------|---------|
| Precision | TP / (TP + FP) | What fraction of predicted matches are correct? |
| Recall | TP / (TP + FN) | What fraction of known matches did we find? |
| F1 | 2·P·R / (P+R) | Harmonic mean — balanced measure |
| Pair Quality | TP / candidate_pairs | How informative is blocking? |
| Reduction Ratio | 1 - candidates / total_possible | How much did blocking reduce the search space? |

---

### 6.10 `src/streaming/`

---

#### `src/streaming/api.py` — FastAPI REST API

Exposes the entity resolution engine as a real-time HTTP service.

| Symbol/Function | Purpose |
|-----------------|---------|
| `app` | FastAPI application instance. Title: "B2B Entity Resolution API", version 1.0.0. |
| `RecordInput` | Pydantic request model for `POST /resolve`. Required fields: `source`, `name_raw`. Optional: `domain`, `country`, `city`, `sic_code`, `founded_year`, `employee_count`, `ticker`, `description`, `state`. |
| `ResolveResponse` | Pydantic response model. Fields: `matched` (bool), `cluster_id` (str or null), `match_probability` (float), `latency_ms` (float), `candidate_count` (int). |
| `HealthResponse` | Pydantic response model for `GET /health`. Fields: `status` (str), `records_indexed` (int). |
| `startup()` | FastAPI startup event handler. Loads all records from DuckDB and initializes the `IncrementalResolver` with `match_threshold=0.72`. If no records exist, initializes with an empty index. |
| `resolve_record(record)` | `POST /resolve` endpoint. Normalizes input, builds a `CanonicalRecord` with a random `record_id`, delegates to `_resolver.resolve()`, and returns a `ResolveResponse`. Raises HTTP 503 if resolver not initialized. |
| `health()` | `GET /health` endpoint. Returns `{"status": "ok", "records_indexed": N}`. |

**Usage:**
```bash
python main.py serve --port 8000
# Then:
curl -X POST http://localhost:8000/resolve \
  -H "Content-Type: application/json" \
  -d '{"source": "test", "name_raw": "Apple Inc", "country": "US"}'
```

---

#### `src/streaming/incremental.py` — Real-Time Resolver

The production-critical component for sub-500ms real-time entity resolution.

| Class/Function | Purpose |
|----------------|---------|
| `IncrementalResolver` | Stateful resolver class. Keeps LSH index, embedding map, name cache, and Union-Find warm in memory. |
| `IncrementalResolver.__init__(df_all, match_threshold)` | Initializes the resolver. (1) Loads `all-MiniLM-L6-v2` model, (2) Builds `MinHashLSH` index from all existing records, (3) Pre-computes and L2-normalizes embeddings for all records in batches of 512, (4) Reconstructs `UnionFind` from existing `clusters` table. Initialization time: 10–30s. |
| `IncrementalResolver.resolve(record)` | **Core resolution method.** Given a new `CanonicalRecord`: (1) Computes MinHash and queries LSH for candidates, (2) Encodes the new record's name with the embedding model, (3) For each candidate, computes weighted score: 40% Jaro-Winkler + 30% token sort ratio + 30% cosine embedding similarity, (4) If best score ≥ threshold → links record to winner's cluster via `uf.union()`, (5) Inserts new record into LSH index for future queries. Returns result dict with match details and latency. |

**Resolution Scoring Formula:**
```
score = 0.4 × jaro_winkler(name_a, name_b)
      + 0.3 × token_sort_ratio(name_a, name_b)
      + 0.3 × cosine_similarity(embed_a, embed_b)
```

---

### 6.11 `tests/`

One test file per module. All tests use an **in-memory DuckDB** (via `conftest.py`) so they don't pollute the production database.

| Test File | Tests |
|-----------|-------|
| `test_schema.py` | `normalize_name`, `normalize_domain`, `CanonicalRecord` construction and validation |
| `test_ingest.py` | EDGAR/GLEIF/Wikidata ingestors (mocked HTTP responses) |
| `test_blocking.py` | MinHash LSH, domain blocker, ticker blocker |
| `test_features.py` | String similarity, structured features, embedding similarity |
| `test_matching.py` | Splink model initialization and score writing |
| `test_clustering.py` | `UnionFind` find/union/get_clusters, `run()` function |
| `test_synthesis.py` | `_merge_cluster()` field trust logic, `run()` function |
| `test_benchmark.py` | `get_ground_truth_pairs()`, `run_benchmark()`, baseline comparisons |
| `test_streaming.py` | `IncrementalResolver` initialization, `resolve()` method, FastAPI endpoints |

**Run tests:**
```bash
pytest tests/ -v
```

---

## 7. Database Schema

All data is stored in a single DuckDB file: `data/er.duckdb`.

### `records` — Canonical Company Records
| Column | Type | Description |
|--------|------|-------------|
| `record_id` | VARCHAR PK | Format: `{source}_{native_id}` e.g. `edgar_320193` |
| `source` | VARCHAR | `edgar`, `gleif`, or `wikidata` |
| `name_raw` | VARCHAR | Original company name (never modified) |
| `name_normalized` | VARCHAR | Result of `normalize_name()` |
| `source_id` | VARCHAR | Native ID (CIK / LEI / QID) |
| `domain` | VARCHAR | Bare domain e.g. `apple.com` |
| `country` | VARCHAR | ISO 3166-1 alpha-2 e.g. `US` |
| `city` | VARCHAR | City name |
| `sic_code` | VARCHAR | SIC industry code e.g. `3571` |
| `founded_year` | INTEGER | 4-digit year |
| `employee_count` | INTEGER | Most recent headcount |
| `ticker` | VARCHAR | Stock ticker (upper-cased) |
| `description` | VARCHAR | Max 500 chars |
| `state` | VARCHAR | US state abbreviation |

### `candidate_pairs` — Blocking Output
| Column | Type | Description |
|--------|------|-------------|
| `record_id_a` | VARCHAR | First record (always < record_id_b) |
| `record_id_b` | VARCHAR | Second record |
| `blocker` | VARCHAR | Source: `minhash`, `domain`, or `ticker` |

### `pair_features` — Similarity Features
| Column | Type | Description |
|--------|------|-------------|
| `record_id_a`, `record_id_b` | VARCHAR | Pair identifiers |
| `name_jaro_winkler` | FLOAT | Jaro-Winkler [0,1] |
| `name_token_sort_ratio` | FLOAT | Token sort ratio [0,1] |
| `name_token_set_ratio` | FLOAT | Token set ratio [0,1] |
| `name_embedding_sim` | FLOAT | Cosine similarity [0,1] |
| `domain_exact_match` | BOOLEAN | |
| `country_match` | BOOLEAN | |
| `city_jaro_winkler` | FLOAT | Nullable |
| `sic_match` | BOOLEAN | 4-digit exact |
| `sic_broad_match` | BOOLEAN | 2-digit prefix |
| `ticker_match` | BOOLEAN | |
| `founded_year_delta` | INTEGER | Nullable |
| `employee_log_ratio` | FLOAT | Nullable |

### `match_scores` — Splink Predictions
| Column | Type | Description |
|--------|------|-------------|
| `record_id_a`, `record_id_b` | VARCHAR | Pair identifiers |
| `match_probability` | FLOAT | Splink predicted probability [0,1] |

### `clusters` — Entity Cluster Assignments
| Column | Type | Description |
|--------|------|-------------|
| `record_id` | VARCHAR PK | |
| `cluster_id` | VARCHAR | UUID5-based stable cluster identifier |

### `golden_records` — Final Merged Entities
| Column | Type | Description |
|--------|------|-------------|
| `cluster_id` | VARCHAR PK | |
| `name_canonical` | VARCHAR | Best name from trust hierarchy |
| `domain`, `country`, `city`, `sic_code` | VARCHAR | Best values from trust hierarchy |
| `founded_year`, `employee_count` | INTEGER | |
| `ticker`, `description`, `state` | VARCHAR | |
| `source_record_ids` | VARCHAR | JSON array of member record IDs |
| `sources_present` | VARCHAR | JSON array of contributing sources |
| `confidence` | VARCHAR | `high` (multi-source) or `low` (single-source) |

---

## 8. CLI Commands

```bash
# Ingest data from all sources
python main.py ingest all

# Ingest with US-only GLEIF (faster for development)
python main.py ingest all --us-only

# Ingest with subset of N records (guarantees ground-truth records are included)
python main.py ingest all --subset 10000

# Run blocking (generates candidate pairs)
python main.py block

# Compute pairwise features
python main.py features

# Train Splink probabilistic model
python main.py train

# Cluster with custom threshold
python main.py cluster --threshold 0.80

# Synthesize golden records
python main.py synthesize

# Evaluate against ground truth
python main.py benchmark

# Start the real-time API server
python main.py serve --port 8000

# Run full pipeline end-to-end
python main.py pipeline --us-only --threshold 0.85
```

---

## 9. Dependencies

| Library | Version | Role |
|---------|---------|------|
| `splink` | ≥ 3.9.15 | Fellegi-Sunter probabilistic matching + EM training |
| `duckdb` | ≥ 0.10.3 | Embedded column-store database for all pipeline tables |
| `rapidfuzz` | ≥ 3.9.3 | Fast Jaro-Winkler and fuzzy string matching |
| `datasketch` | ≥ 1.6.5 | MinHash and LSH implementation |
| `sentence-transformers` | ≥ 2.7.0 | `all-MiniLM-L6-v2` embedding model |
| `pandas` | ≥ 2.2.2 | DataFrames throughout the pipeline |
| `pyarrow` | ≥ 15.0.2 | Parquet I/O for cached intermediates |
| `fastapi` | ≥ 0.111.0 | REST API framework |
| `uvicorn` | ≥ 0.30.1 | ASGI server for FastAPI |
| `requests` | ≥ 2.32.3 | HTTP client for data downloads |
| `tqdm` | ≥ 4.66.4 | Progress bars during long operations |
| `lxml` | ≥ 5.2.2 | XML parsing (SEC EDGAR responses) |
| `pytest` | ≥ 8.2.2 | Unit testing framework |
| `httpx` | ≥ 0.27.0 | Async HTTP client for FastAPI test client |
| `pydantic` | ≥ 2.0.0 | Request/response validation in FastAPI |

---

## 10. Key Design Decisions

### Why DuckDB?
DuckDB is an embedded analytical database — no server required. It's fast for the aggregations and joins used in this pipeline (e.g., counting pairs, joining records to clusters). The single-file format makes it easy to share and debug.

### Why Splink?
Splink implements the Fellegi-Sunter model, which is the standard probabilistic approach for entity resolution. It requires **no labeled training data** — it learns match/non-match parameters from the data distribution using EM. This is critical for a domain where ground truth is expensive to create.

### Why MinHash LSH?
At 200K+ records, the full O(n²) comparison space is ~20 billion pairs — impossible to score. MinHash LSH reduces this to tens of thousands of candidates while maintaining high recall (by using a low Jaccard threshold of 0.4). Precision is recovered by Splink in the next stage.

### Why Union-Find for Clustering?
Match scores form a graph where nodes are records and edges are high-confidence matches. Entity clusters are the **connected components** of this graph. Union-Find (DSU) computes connected components in nearly linear time — the most efficient algorithm for this task.

### Why UUID5 for Cluster IDs?
UUID5 is a deterministic hash of a namespace + a string. By hashing the sorted set of member record IDs, we guarantee that the same set of records always produces the same cluster ID. This makes the pipeline idempotent and cluster IDs stable across reruns.

### Why Separate Blocking and Matching?
Blocking (stage 2) and matching (stage 4) serve different purposes:
- **Blocking**: maximize recall (don't miss any true matches) at the cost of precision — it's fast and cheap
- **Matching**: maximize precision (only confirm true matches) using expensive features and probabilistic scoring

This two-stage design is the industry standard for scalable entity resolution.

### Source Trust Hierarchy
Each field is assigned a "trusted source" order. This reflects domain expertise:
- **GLEIF** is the authoritative global legal entity register → best for legal name, country
- **EDGAR** is the SEC's authoritative register → best for ticker, SIC code, US state
- **Wikidata** is community-curated → best for website, founded year, employee count

### `is_candidate` DuckDB Macro
Splink normally generates all cross-source pairs during inference. For large datasets this would be O(n²). The `is_candidate` macro restricts Splink to only score pairs that are already in `candidate_pairs`, effectively decoupling blocking from matching and preventing the quadratic explosion.
