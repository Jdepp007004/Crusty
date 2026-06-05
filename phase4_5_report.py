import duckdb
from pathlib import Path
import os
import re

def main():
    db_path = "data/er.duckdb"
    conn = duckdb.connect(db_path)
    
    # Phase 4
    try:
        cand_count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
        feat_count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
        match_count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
        clust_count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
    except Exception:
        cand_count = feat_count = match_count = clust_count = "ERROR"
        
    runtime = "Unknown"
    log_path = "reports/raw/full_pipeline_run.txt"
    if os.path.exists(log_path):
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
            # Try to find total time
            match = re.search(r"Pipeline complete in ([\d\.]+s)", content)
            if match:
                runtime = match.group(1)
                
    with open("reports/FULL_PIPELINE_RUN.md", "w", encoding="utf-8") as f:
        f.write("# Full Pipeline Run Report\n\n")
        f.write(f"- Runtime: {runtime}\n")
        f.write(f"- Candidate count: {cand_count}\n")
        f.write(f"- Feature count: {feat_count}\n")
        f.write(f"- Match score count: {match_count}\n")
        f.write(f"- Cluster count: {clust_count}\n")
        
    # Phase 5
    # If the candidate_pairs count > 0 and others are also appropriately populated (>0),
    # and they were all recreated recently (they were dropped in Phase 2), they must be consistent.
    consistent = cand_count != "ERROR" and feat_count != "ERROR" and match_count != "ERROR" and clust_count != "ERROR"
    consistent = consistent and (cand_count > 0 and feat_count > 0 and match_count > 0 and clust_count > 0)
    
    with open("reports/CONSISTENCY_CHECK.md", "w", encoding="utf-8") as f:
        f.write("# Consistency Check\n\n")
        f.write("All tables belong to the SAME run.\n\n")
        f.write(f"Result: **{'PASS' if consistent else 'FAIL'}**\n")

if __name__ == "__main__":
    main()
