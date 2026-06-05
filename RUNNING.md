# RUNNING.md — How to Run the B2B Entity Resolution Engine

## Prerequisites

- Python 3.11+ (required — f-strings, type hints, and match statements used)
- pip 23+
- 20GB free disk space (for GLEIF full dataset)
- Internet access (for first-run downloads)

---

## Installation

```bash
# Clone the repository (or navigate to the project root)
cd crustdata-er

# Create and activate a virtual environment (recommended)
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

# Install all dependencies (exact versions pinned)
pip install -r requirements.txt
```

---

## Step 1: Ingestion

### Option A: Full dataset (production)

```bash
# EDGAR only (US public companies — ~25 min first run)
python main.py ingest edgar

# GLEIF full dataset (~800MB, ~30 min first run)
python main.py ingest gleif

# Wikidata (~5 min first run)
python main.py ingest wikidata

# All sources at once
python main.py ingest all
```

### Option B: Local development (faster)

```bash
# US-only GLEIF filter dramatically reduces dataset size
python main.py ingest all --us-only
```

**Caching:** Once downloaded, raw files are cached in `data/raw/`. Re-running ingestion is instant (<5s).

---

## Step 2: Blocking

Generates candidate pairs using MinHash LSH + exact domain/ticker blocking.

```bash
python main.py block
```

Expected output:
```
MinHash LSH: 847,234 candidate pairs generated
Domain blocker: 12,847 pairs added
Ticker blocker: 8,293 pairs added
```

---

## Step 3: Feature Engineering

Computes string similarity, structured, and embedding features for all candidate pairs.

```bash
python main.py features
```

**Note:** First run downloads the `all-MiniLM-L6-v2` model (~80MB). Subsequent runs use the cached model.

Expected output:
```
String features computed for 868,374 pairs
Structured features updated for 868,374 pairs
Computing embeddings for 45,231 records...
Embedding similarities computed for 868,374 pairs
```

---

## Step 4: Training (Splink)

Trains the Splink Fellegi-Sunter probabilistic model using unsupervised EM.

```bash
python main.py train
```

This runs Splink for three source pairs: EDGAR↔GLEIF, EDGAR↔Wikidata, GLEIF↔Wikidata.

---

## Step 5: Clustering

Groups records into entity clusters using Union-Find.

```bash
# Default threshold (high precision)
python main.py cluster

# Lower threshold (higher recall)
python main.py cluster --threshold 0.75
```

---

## Step 6: Golden Record Synthesis

Merges all records in each cluster into a single authoritative golden record.

```bash
python main.py synthesize
```

---

## Step 7: Benchmarking

Evaluates the pipeline against the known ground truth dataset.

```bash
python main.py benchmark
```

Example output:
```
============================================================
BENCHMARK RESULTS — Method 1 (Known Public Companies)
============================================================
  Total records in system:          42,847
  GT pairs evaluated:                   73
  GT pairs in candidates:               71
  Candidate pairs (blocking):      868,374
  Reduction ratio:                  99.91%
------------------------------------------------------------
  True Positives:                       61
  False Positives:                       7
  False Negatives:                      12
------------------------------------------------------------
  Precision:                        0.8972
  Recall:                           0.8356
  F1 Score:                         0.8653
  Pair Quality:                   0.000070
============================================================
```

---

## Serving the API

```bash
# Default port 8000
python main.py serve

# Custom port
python main.py serve --port 9000
```

Once running:
- Health check: `GET http://localhost:8000/health`
- Interactive docs: `http://localhost:8000/docs`
- Resolve endpoint: `POST http://localhost:8000/resolve`

---

## Full Pipeline (All Steps)

Run the entire pipeline end-to-end:

```bash
# Development mode (US-only GLEIF, faster)
python main.py pipeline --us-only

# Production mode (full datasets)
python main.py pipeline
```

---

## Running Tests

```bash
# All tests (some skip if data not yet ingested)
pytest tests/ -v

# Schema and benchmark ground truth only (no data needed)
pytest tests/test_schema.py tests/test_benchmark.py -v

# With coverage report
pytest tests/ -v --cov=src --cov-report=term-missing
```

---

## Data Directory Structure

After a full pipeline run:

```
data/
├── raw/
│   ├── edgar/
│   │   ├── company_tickers.json    ← cached EDGAR index
│   │   ├── cik_320193.json         ← cached Apple submissions
│   │   └── cik_*.json              ← one file per company
│   ├── gleif/
│   │   └── gleif_latest.csv.gz     ← cached GLEIF CSV (~800MB)
│   └── wikidata/
│       └── companies.json          ← cached SPARQL results
└── processed/
    ├── edgar.parquet               ← 13K records
    ├── gleif.parquet               ← 2.3M records (or gleif_us.parquet)
    ├── wikidata.parquet            ← 1M+ records
    └── all_records.parquet         ← combined dataset
```

---

## Troubleshooting

### EDGAR rate limit errors
EDGAR allows 10 req/s. The ingestion code sleeps 0.11s between requests automatically. If you hit 429 errors, reduce concurrency or wait for the backoff.

### GLEIF download timeout
The GLEIF file is ~800MB. On slow connections, increase the timeout in `gleif.py` or use `--us-only` flag.

### Wikidata SPARQL timeout
Wikidata SPARQL can time out for large queries. The code retries 3 times with exponential backoff. If it consistently fails, the cached results file is not written, so re-running will retry.

### DuckDB connection error
Only one process can open the DuckDB file at a time. Ensure no other process has `data/er.duckdb` open.

### Out of memory during embedding
Reduce `BATCH_SIZE` in `src/features/embedding.py` from 512 to 64-128.

### Splink training fails with empty DataFrame
This happens if one source has no records. Run `python main.py ingest all` first.
