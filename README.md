# B2B Entity Resolution Engine

> **Portfolio-grade infrastructure project** demonstrating production expertise in
> Information Retrieval, Entity Resolution, Search Systems, Data Infrastructure,
> Record Linkage, and Knowledge Graph Foundations.

---

## Project Overview

The **B2B Entity Resolution Engine** solves a fundamental problem in B2B data aggregation:
*the same real company appears in multiple data sources with different names, formats, and missing fields.*

This system identifies which records across [SEC EDGAR](https://www.sec.gov/), [GLEIF](https://www.gleif.org/), and [Wikidata](https://www.wikidata.org/) refer to the same real company, and produces a single merged "golden record" per entity.

### The Problem

| Source | Strengths | Weaknesses |
|--------|-----------|------------|
| EDGAR  | Ticker, SIC code, state of incorporation | No domain, no founding year |
| GLEIF  | LEI, authoritative legal name, country | No ticker, no SIC |
| Wikidata | Domain, founding year, employee count | Names can be informal/inconsistent |

A record for "Apple Inc." in EDGAR (`CIK=320193`), "APPLE INC." in GLEIF (`LEI=2594003MKWDXIUD5Y774`), and "Apple" in Wikidata (`QID=Q312`) all refer to the same company — but no shared key exists to join them directly.

### The Solution

```
EDGAR + GLEIF + Wikidata
         │
         ▼
    Name Normalization
         │
         ▼
  MinHash LSH Blocking  ←── Reduces O(n²) to O(n·k) comparisons
         │
         ▼
  Feature Engineering   ←── String sim + Embeddings + Structured
         │
         ▼
  Splink EM Matching    ←── Unsupervised Fellegi-Sunter
         │
         ▼
  Union-Find Clusters   ←── Transitive closure
         │
         ▼
  Golden Record Merge   ←── Source-trust field selection
         │
         ▼
  FastAPI /resolve      ←── <500ms real-time resolution
```

---

## Architecture Diagram

```
crustdata-er/
├── src/
│   ├── schema.py            ← Canonical schema + normalization
│   ├── db.py                ← DuckDB singleton
│   ├── ingest/
│   │   ├── edgar.py         ← SEC EDGAR ingestion (~13K companies)
│   │   ├── gleif.py         ← GLEIF LEI database (~2.3M entities)
│   │   └── wikidata.py      ← Wikidata SPARQL ingestion
│   ├── blocking/
│   │   ├── minhash_lsh.py   ← MinHash LSH (0.4 Jaccard, 128 perms)
│   │   └── exact_blockers.py← Domain + ticker exact match
│   ├── features/
│   │   ├── string_sim.py    ← Jaro-Winkler, token sort/set ratio
│   │   ├── structured.py    ← Founded year delta, employee log ratio
│   │   └── embedding.py     ← all-MiniLM-L6-v2 cosine similarity
│   ├── matching/
│   │   └── splink_model.py  ← Splink Fellegi-Sunter EM
│   ├── clustering/
│   │   └── union_find.py    ← Union-Find with path compression
│   ├── synthesis/
│   │   └── golden_record.py ← Source-trust field merging
│   ├── streaming/
│   │   ├── incremental.py   ← Stateful IncrementalResolver
│   │   └── api.py           ← FastAPI /resolve endpoint
│   └── benchmark/
│       ├── ground_truth.py  ← 29 known public company matches
│       └── metrics.py       ← Precision/Recall/F1/PQ/RR
├── tests/                   ← pytest test suite
├── data/
│   ├── raw/                 ← Cached raw downloads (never deleted)
│   └── processed/           ← Normalized parquet files
└── main.py                  ← CLI entry point
```

---

## Technical Decisions

### Why DuckDB?
- Embedded — no server to manage
- Columnar — fast analytical queries over millions of records
- Native Arrow/Parquet integration
- SQL interface familiar to any engineer

### Why MinHash LSH at threshold 0.4?
- Blocking must have **very high recall** — missing a true match is worse than comparing extra pairs
- 0.4 Jaccard on 3-grams captures "Apple" ↔ "Apple Inc" ↔ "APPLE INCORPORATED"
- 128 permutations gives ~8.8% error rate on Jaccard estimates
- Result: >99% reduction ratio while preserving recall

### Why Splink (Fellegi-Sunter)?
- Unsupervised — no labeled training data needed
- EM training learns field weights from data distribution
- Principled probabilistic model with interpretable outputs
- Production-tested at scale by UK government data labs

### Why Union-Find for clustering?
- Match scores produce a graph; entity clusters = connected components
- Union-Find runs in O(n·α(n)) — nearly linear
- Path compression + union by rank give near-optimal performance

### Why all-MiniLM-L6-v2?
- 80MB model, CPU-compatible
- 384 dimensions — compact and fast
- Trained for semantic similarity (ideal for company name variations)
- ~512 sentences/second on modern CPU

### Name Normalization Design
- Strips legal suffixes iteratively (handles "Holdings Inc." → "holdings" → base name)
- Replaces punctuation with spaces (handles "J.P. Morgan" → "j p morgan")
- Deterministic and idempotent
- Called during **both ingestion and blocking** to ensure consistency

---

## Performance Benchmarks

| Metric | Target | Description |
|--------|--------|-------------|
| EDGAR ingest (first run) | ~25 min | 13K companies, 10 req/s rate limit |
| GLEIF ingest US-only | ~5 min | Stream + filter from 800MB CSV |
| Wikidata ingest | ~5 min | Paginated SPARQL |
| All cached ingests | <5 sec | File-based caching |
| Blocking (200K records) | <10 min | MinHash LSH + exact |
| Feature computation | <25 min | CPU embedding |
| Splink training | <10 min | EM convergence |
| Clustering | <1 min | Union-Find |
| Golden record synthesis | <2 min | Field merging |
| `/resolve` latency | <500ms p95 | Real-time resolution |
| Precision (Method 1 GT) | ≥0.88 | Known public companies |
| Recall (Method 1 GT) | ≥0.75 | Known public companies |
| Reduction Ratio | ≥99.9% | Blocking efficiency |

---

## Usage Examples

### CLI Usage

```bash
# Install dependencies
pip install -r requirements.txt

# Ingest all sources (us_only for faster GLEIF)
python main.py ingest all --us-only

# Run blocking
python main.py block

# Compute features
python main.py features

# Train Splink
python main.py train

# Cluster
python main.py cluster --threshold 0.85

# Synthesize golden records
python main.py synthesize

# Run benchmark
python main.py benchmark

# Or run everything at once:
python main.py pipeline --us-only
```

### API Usage

```bash
# Start the server
python main.py serve --port 8000

# Health check
curl http://localhost:8000/health

# Resolve a company
curl -X POST http://localhost:8000/resolve \
  -H "Content-Type: application/json" \
  -d '{
    "source": "crawler",
    "name_raw": "Apple Inc.",
    "country": "US",
    "ticker": "AAPL",
    "domain": "apple.com"
  }'
```

### API Response Example

```json
{
  "matched": true,
  "cluster_id": "cluster_a3f2b1d4-...",
  "match_probability": 0.9732,
  "latency_ms": 142.7,
  "candidate_count": 3
}
```

---

## Running Tests

```bash
# All tests
pytest tests/ -v

# Unit tests only (no DB required)
pytest tests/test_schema.py tests/test_benchmark.py -v

# With coverage
pytest tests/ -v --cov=src --cov-report=term-missing
```

---

## Data Sources

| Source | URL | License | Coverage |
|--------|-----|---------|----------|
| SEC EDGAR | https://www.sec.gov/files/company_tickers.json | Public Domain | ~13K US public companies |
| GLEIF LEI | https://leidata-preview.gleif.org/ | CC0 | ~2.3M global entities |
| Wikidata | https://query.wikidata.org/sparql | CC0 | ~1M+ business entities |

---

## Project Status

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the current implementation state.
See [RUNNING.md](RUNNING.md) for detailed setup and execution instructions.
