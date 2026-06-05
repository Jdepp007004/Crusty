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
  python main.py pipeline [--us-only]   ← runs all steps end-to-end

The pipeline command executes:
  ingest → block → features → train → cluster → synthesize → benchmark
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import pandas as pd

# Configure structured logging before any imports that use it
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("main")


def load_all_records() -> pd.DataFrame:
    """
    Load all records from parquet cache if available, otherwise query DuckDB.

    Returns:
        A :class:`pandas.DataFrame` with all canonical records.
    """
    p = Path("data/processed/all_records.parquet")
    if p.exists():
        logger.info("Loading records from %s", p)
        return pd.read_parquet(p)
    logger.info("all_records.parquet not found — querying DuckDB")
    from src.db import get_conn
    return get_conn().execute("SELECT * FROM records").df()


def cmd_ingest(args: argparse.Namespace) -> None:
    """
    Run ingestion for one or all data sources.

    Downloads raw data, normalizes to CanonicalRecord, upserts into DuckDB,
    and saves the combined all_records.parquet.

    Args:
        args: Parsed CLI arguments. Uses ``args.source`` and ``args.us_only``.
    """
    from src.db import get_conn
    from src.ingest import edgar, gleif, wikidata

    us_only: bool = getattr(args, "us_only", False)
    source: str = getattr(args, "source", "all")
    dfs: dict[str, pd.DataFrame] = {}

    if source in ("edgar", "all"):
        logger.info("Ingesting EDGAR")
        dfs["edgar"] = edgar.run()

    if source in ("gleif", "all"):
        logger.info("Ingesting GLEIF (us_only=%s)", us_only)
        dfs["gleif"] = gleif.run(us_only=us_only)

    if source in ("wikidata", "all"):
        logger.info("Ingesting Wikidata")
        dfs["wikidata"] = wikidata.run()

    if dfs:
        subset = getattr(args, "subset", None)
        if subset:
            from src.benchmark.ground_truth import KNOWN_MATCHES
            gt_ids = {"edgar": set(), "gleif": set(), "wikidata": set()}
            for cik, lei, qid in KNOWN_MATCHES:
                gt_ids["edgar"].add(cik)
                gt_ids["gleif"].add(lei)
                gt_ids["wikidata"].add(qid)

            total_len = sum(len(df) for df in dfs.values())
            subset_sizes = {}
            for src_name, df in dfs.items():
                subset_sizes[src_name] = int(round(len(df) / total_len * subset))
            
            diff = subset - sum(subset_sizes.values())
            if diff != 0 and subset_sizes:
                largest_src = max(subset_sizes, key=subset_sizes.get)
                subset_sizes[largest_src] += diff
                
            for src_name in list(dfs.keys()):
                target = subset_sizes[src_name]
                df = dfs[src_name]
                
                gt_mask = df["source_id"].isin(gt_ids.get(src_name, set()))
                df_gt = df[gt_mask]
                df_rest = df[~gt_mask]
                
                target_rest = max(0, target - len(df_gt))
                
                if target < len(df):
                    df_rest_sampled = df_rest.sample(n=min(target_rest, len(df_rest)), random_state=42)
                    dfs[src_name] = pd.concat([df_gt, df_rest_sampled], ignore_index=True)

        conn = get_conn()
        for source_name, df in dfs.items():
            logger.info("Upserting %d %s records into DB", len(df), source_name)
            df = df.drop_duplicates(subset=["record_id"])
            conn.execute(f"DELETE FROM records WHERE source = '{source_name}'")
            conn.register("_df_tmp", df)
            conn.execute("INSERT INTO records SELECT * FROM _df_tmp")
            conn.unregister("_df_tmp")

        all_df = conn.execute("SELECT * FROM records").df()
        out_path = Path("data/processed/all_records.parquet")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        all_df.to_parquet(out_path, index=False)
        logger.info("Total records in DB: %d, saved to %s", len(all_df), out_path)
        print(f"Total records in DB: {len(all_df)}")


def cmd_block(args: argparse.Namespace) -> None:
    """
    Run all blockers (MinHash LSH + domain + ticker) on the full record set.

    Args:
        args: Parsed CLI arguments (unused, included for dispatch compatibility).
    """
    from src.blocking import exact_blockers, minhash_lsh

    df_all = load_all_records()
    start = time.time()
    logger.info("Blocking: starting with %d records", len(df_all))

    n_minhash = minhash_lsh.run(df_all)
    n_domain = exact_blockers.run_domain_blocker(df_all)
    n_ticker = exact_blockers.run_ticker_blocker(df_all)

    elapsed = time.time() - start
    logger.info(
        "Blocking complete: minhash=%d domain=%d ticker=%d total_time=%.1fs",
        n_minhash, n_domain, n_ticker, elapsed,
    )


def cmd_features(args: argparse.Namespace) -> None:
    """
    Compute all pairwise features (string, structured, embedding) for candidate pairs.

    Args:
        args: Parsed CLI arguments (unused).
    """
    from src.features import embedding, string_sim, structured

    df_all = load_all_records()
    start = time.time()
    logger.info("Feature engineering: starting for %d records", len(df_all))

    string_sim.compute_string_features(df_all)
    structured.compute_structured_features(df_all)
    embedding.compute_embedding_features(df_all)

    elapsed = time.time() - start
    logger.info("Feature engineering complete in %.1fs", elapsed)


def cmd_train(args: argparse.Namespace) -> None:
    """
    Train Splink probabilistic matching for all source pairs.

    Runs Splink EM training for edgar↔gleif, edgar↔wikidata, and gleif↔wikidata.

    Args:
        args: Parsed CLI arguments (unused).
    """
    from src.matching.splink_model import run as splink_run

    df_all = load_all_records()
    start = time.time()
    logger.info("Training: starting Splink for all source pairs")

    for src_a, src_b in [("edgar", "gleif"), ("edgar", "wikidata"), ("gleif", "wikidata")]:
        df_a = df_all[df_all["source"] == src_a].copy()
        df_b = df_all[df_all["source"] == src_b].copy()
        if df_a.empty or df_b.empty:
            logger.warning("Skipping %s<->%s: one source is empty", src_a, src_b)
            print(f"Skipping {src_a}<->{src_b}: one source is empty")
            continue
        logger.info("Running Splink: %s (%d) <-> %s (%d)", src_a, len(df_a), src_b, len(df_b))
        print(f"Running Splink: {src_a} <-> {src_b}")
        splink_run(df_a, df_b)

    elapsed = time.time() - start
    logger.info("Training complete in %.1fs", elapsed)


def cmd_cluster(args: argparse.Namespace) -> None:
    """
    Cluster records using Union-Find over high-confidence match scores.

    Args:
        args: Parsed CLI arguments. Uses ``args.threshold``.
    """
    from src.clustering.union_find import run as cluster_run

    threshold: float = getattr(args, "threshold", 0.85)
    logger.info("Clustering: threshold=%.2f", threshold)
    cluster_run(threshold=threshold)


def cmd_synthesize(args: argparse.Namespace) -> None:
    """
    Synthesize golden records from cluster assignments.

    Args:
        args: Parsed CLI arguments (unused).
    """
    from src.synthesis.golden_record import run as synth_run

    logger.info("Synthesizing golden records")
    synth_run()


def cmd_benchmark(args: argparse.Namespace) -> None:
    """
    Run benchmark evaluation and compare with baselines.

    Args:
        args: Parsed CLI arguments (unused).
    """
    from src.benchmark.metrics import compare_with_baselines, run_benchmark

    logger.info("Running benchmark evaluation")
    run_benchmark()
    compare_with_baselines()


def cmd_serve(args: argparse.Namespace) -> None:
    """
    Start the FastAPI server with uvicorn.

    Args:
        args: Parsed CLI arguments. Uses ``args.port``.
    """
    import uvicorn

    port: int = getattr(args, "port", 8000)
    logger.info("Starting API server on port %d", port)
    print(f"Starting API server at http://0.0.0.0:{port}")
    uvicorn.run("src.streaming.api:app", host="0.0.0.0", port=port, reload=False)


def cmd_pipeline(args: argparse.Namespace) -> None:
    """
    Run the full pipeline end-to-end.

    Steps: ingest → block → features → train → cluster → synthesize → benchmark.

    Args:
        args: Parsed CLI arguments. Forwards ``us_only`` and ``threshold``.
    """
    total_start = time.time()
    print("=== PIPELINE START ===")

    print("\nStep 1/7: Ingest")
    cmd_ingest(args)

    print("\nStep 2/7: Block")
    cmd_block(args)

    print("\nStep 3/7: Features")
    cmd_features(args)

    print("\nStep 4/7: Train (Splink)")
    cmd_train(args)

    print("\nStep 5/7: Cluster")
    cmd_cluster(args)

    print("\nStep 6/7: Synthesize golden records")
    cmd_synthesize(args)

    print("\nStep 7/7: Benchmark")
    cmd_benchmark(args)

    total_elapsed = time.time() - total_start
    print(f"\n=== PIPELINE COMPLETE in {total_elapsed/60:.1f} minutes ===")
    logger.info("Full pipeline completed in %.1fs", total_elapsed)


def main() -> None:
    """
    Parse CLI arguments and dispatch to the appropriate command handler.

    Exits with code 1 if no command is provided.
    """
    parser = argparse.ArgumentParser(
        description="B2B Entity Resolution Engine — CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # ingest
    p_ingest = subparsers.add_parser("ingest", help="Ingest data from a source")
    p_ingest.add_argument(
        "source",
        choices=["edgar", "gleif", "wikidata", "all"],
        help="Which source to ingest",
    )
    p_ingest.add_argument(
        "--us-only",
        action="store_true",
        default=False,
        help="For GLEIF: filter to US entities only (faster for local dev)",
    )
    p_ingest.add_argument(
        "--subset",
        type=int,
        choices=[10000, 50000, 100000],
        help="Validation subset mode (10k, 50k, 100k)",
    )

    # block
    subparsers.add_parser("block", help="Run all blocking strategies")

    # features
    subparsers.add_parser("features", help="Compute pairwise similarity features")

    # train
    subparsers.add_parser("train", help="Train Splink probabilistic model")

    # cluster
    p_cluster = subparsers.add_parser("cluster", help="Cluster records via Union-Find")
    p_cluster.add_argument(
        "--threshold",
        type=float,
        default=0.85,
        help="Minimum match probability to link records (default: 0.85)",
    )

    # synthesize
    subparsers.add_parser("synthesize", help="Synthesize golden records from clusters")

    # benchmark
    subparsers.add_parser("benchmark", help="Evaluate pipeline against ground truth")

    # serve
    p_serve = subparsers.add_parser("serve", help="Start the FastAPI resolution server")
    p_serve.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port number (default: 8000)",
    )

    # pipeline
    p_pipeline = subparsers.add_parser("pipeline", help="Run all steps end-to-end")
    p_pipeline.add_argument(
        "--us-only",
        action="store_true",
        default=False,
        help="For GLEIF: filter to US entities only",
    )
    p_pipeline.add_argument(
        "--threshold",
        type=float,
        default=0.85,
        help="Clustering match probability threshold (default: 0.85)",
    )
    p_pipeline.add_argument(
        "--subset",
        type=int,
        choices=[10000, 50000, 100000],
        help="Validation subset mode (10k, 50k, 100k)",
    )

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(1)

    dispatch = {
        "ingest":     cmd_ingest,
        "block":      cmd_block,
        "features":   cmd_features,
        "train":      cmd_train,
        "cluster":    cmd_cluster,
        "synthesize": cmd_synthesize,
        "benchmark":  cmd_benchmark,
        "serve":      cmd_serve,
        "pipeline":   cmd_pipeline,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
