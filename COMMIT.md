# COMMIT.md — Conventional Commit Log

This file documents the commit sequence for building the B2B Entity Resolution Engine.
Each commit represents one milestone. Run the listed tests before committing.

---

## Milestone 1 — Repository Scaffolding

```
feat(scaffold): initialize crustdata-er project structure

- Create directory structure per ARCHITECTURE.md
- Add requirements.txt with pinned dependencies
- Initialize all package __init__.py files
- Add .gitignore
```

**Tests to run before commit:** None (no logic yet)

---

## Milestone 2 — Schema Layer

```
feat(schema): implement canonical record schema and name normalization

- Add CanonicalRecord dataclass with required and optional fields
- Implement normalize_name() with iterative legal suffix stripping
- Implement normalize_domain() with URL parsing and www stripping
- Add post-init validation for source, record_id, and description truncation
- Add full test coverage in tests/test_schema.py
```

**Tests to run before commit:**
```bash
pytest tests/test_schema.py -v
```

---

## Milestone 3 — Database Layer

```
feat(db): implement DuckDB singleton and schema initialization

- Add get_conn() singleton with file-based DuckDB
- Create all 6 tables: records, candidate_pairs, pair_features,
  match_scores, clusters, golden_records
- Use IF NOT EXISTS for idempotent initialization
- Add reset_conn() for test isolation
- Use pathlib for cross-platform DB path resolution
```

**Tests to run before commit:**
```bash
python -c "from src.db import get_conn; conn = get_conn(); print('DB OK')"
```

---

## Milestone 4 — Ingestion Layer

```
feat(ingest): implement edgar, gleif, and wikidata ingestion

- EDGAR: fetch company_tickers.json + per-CIK submissions with caching
- EDGAR: respect 10 req/s rate limit with 0.11s sleep
- EDGAR: retry logic via requests.adapters.HTTPAdapter
- GLEIF: streaming download of 800MB gzip CSV
- GLEIF: us_only filter for faster local development
- Wikidata: paginated SPARQL with LIMIT/OFFSET and retry
- All: file-based caching (never re-fetch if cached)
- All: normalize to CanonicalRecord and save as parquet
```

**Tests to run before commit:**
```bash
pytest tests/test_ingest.py -v  # (after running ingest)
```

---

## Milestone 5 — Blocking Layer

```
feat(blocking): implement minhash lsh and exact blockers

- MinHash LSH with 128 permutations, 0.4 Jaccard threshold
- Character 3-gram tokenization for MinHash
- Cross-source pair generation only (no same-source pairs)
- Canonical pair ordering (a < b) for deduplication
- Domain exact-match blocker
- Ticker exact-match blocker
- Idempotent: ON CONFLICT DO NOTHING
```

**Tests to run before commit:**
```bash
pytest tests/test_blocking.py -v
```

---

## Milestone 6 — Feature Engineering

```
feat(features): implement string, structured, and embedding features

- String features: Jaro-Winkler, token sort ratio, token set ratio
- Domain, country, city, SIC, ticker comparison features
- Structured: founded year delta, employee log ratio
- Embedding: all-MiniLM-L6-v2 cosine similarity
- Two-pass approach: pre-compute embeddings once, compute pair cosines
- Upsert-safe with ON CONFLICT DO UPDATE
```

**Tests to run before commit:**
```bash
pytest tests/test_features.py -v
```

---

## Milestone 7 — Matching Layer

```
feat(matching): implement splink fellegi-sunter probabilistic matching

- Splink 3.x with DuckDB backend
- EM training on name_normalized and country blocking rules
- u-probability estimation via random sampling (5M pairs)
- JaroWinklerAtThresholds + ExactMatch comparisons
- Multi-source pair training (edgar↔gleif, edgar↔wikidata, gleif↔wikidata)
- Upsert into match_scores table
```

**Tests to run before commit:**
```bash
pytest tests/test_matching.py -v
```

---

## Milestone 8 — Clustering Layer

```
feat(clustering): implement union-find clustering with stable cluster ids

- UnionFind with path compression and union by rank
- Loads match_scores above configurable threshold
- Ensures all records have cluster assignment (singletons included)
- UUID5-based stable cluster IDs (deterministic across runs)
- Atomic cluster table replacement
```

**Tests to run before commit:**
```bash
pytest tests/test_clustering.py -v
```

---

## Milestone 9 — Golden Record Synthesis

```
feat(synthesis): implement source-trust golden record merging

- FIELD_TRUST priority order per field (gleif/edgar/wikidata)
- Iterates cluster members, picks best value per field
- Sets confidence=high for multi-source clusters
- JSON-serializes source_record_ids and sources_present
- Atomic replacement of golden_records table
```

**Tests to run before commit:**
```bash
pytest tests/test_synthesis.py -v
```

---

## Milestone 10 — Streaming Resolver

```
feat(streaming): implement stateful incremental entity resolver

- IncrementalResolver: warm MinHash LSH + embedding map + Union-Find
- Weighted similarity score: 40% Jaro-Winkler + 30% TSR + 30% cosine
- Registers new records in index after resolution
- Target: <500ms p95 resolution latency
```

**Tests to run before commit:**
```bash
pytest tests/test_streaming.py -v
```

---

## Milestone 11 — FastAPI Service

```
feat(api): implement fastapi resolution endpoint

- POST /resolve: normalize input, resolve, return match result
- GET /health: server status and indexed record count
- Pydantic v2 request/response models
- On-startup IncrementalResolver initialization
- Structured logging throughout
```

**Tests to run before commit:**
```bash
python main.py serve &
pytest tests/test_streaming.py -v -k "api"
kill %1
```

---

## Milestone 12 — Benchmarking

```
feat(benchmark): implement precision-recall-f1 evaluation pipeline

- Ground truth: 29 known public companies across EDGAR/GLEIF/Wikidata
- Metrics: TP/FP/FN, precision, recall, F1, pair quality, reduction ratio
- Baseline comparison: exact name match (raw) and (normalized)
- Formatted results table output
```

**Tests to run before commit:**
```bash
pytest tests/test_benchmark.py -v
```

---

## Milestone 13 — Documentation

```
docs(project): add readme, running guide, and commit log

- README.md: overview, architecture diagram, technical decisions, benchmarks
- RUNNING.md: installation, ingestion, training, serving, troubleshooting
- COMMIT.md: this file
```

---

## Milestone 14 — Tests Complete

```
test(all): complete test suite with schema, ingest, blocking, features,
           matching, clustering, synthesis, streaming, and benchmark tests

- 60+ test cases across 9 test files
- Unit tests for pure functions (no DB required)
- Integration tests skip gracefully when data not yet available
- Coverage targets: schema, blocking, clustering, synthesis
```

**Tests to run before commit:**
```bash
pytest tests/ -v
```

---

## Milestone 15 — End-to-End Validation

```
chore(e2e): validate full pipeline end-to-end

- Run: python main.py pipeline --us-only
- Verified: all 15 pipeline steps complete without error
- Verified: benchmark metrics meet minimums (P≥0.88, R≥0.75, RR≥99.9%)
- Verified: /resolve endpoint responds in <500ms
- Update PROJECT_STATUS.md with final results
```

---

## Recommended Next Commit

```bash
git add .
git commit -m "feat(scaffold): initialize crustdata-er with complete project structure"
```

Then proceed milestone by milestone, running tests before each commit.
