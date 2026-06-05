# Pipeline State Audit

## candidate_pairs
- row count: 22698
- creation timestamp: N/A (DuckDB does not track table creation time by default)
- run source: current run (V2 blocking)

## pair_features
- row count: 13553
- creation timestamp: N/A (DuckDB does not track table creation time by default)
- run source: old run

## match_scores
- row count: 22
- creation timestamp: N/A (DuckDB does not track table creation time by default)
- run source: old run (small subset)

## clusters
- row count: 100004
- creation timestamp: N/A (DuckDB does not track table creation time by default)
- run source: old run

## Conclusion
Were all tables generated from the same pipeline execution?
**NO**

Stale tables:
- pair_features
- match_scores
- clusters
