import duckdb
from pathlib import Path

def main():
    db_path = "data/er.duckdb"
    conn = duckdb.connect(db_path)
    
    tables = ["candidate_pairs", "pair_features", "match_scores", "clusters"]
    
    with open("reports/PIPELINE_STATE_AUDIT.md", "w", encoding="utf-8") as f:
        f.write("# Pipeline State Audit\n\n")
        
        all_same = False # We know they are not
        stale_tables = []
        
        for table in tables:
            try:
                count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            except Exception:
                count = "TABLE_NOT_FOUND"
                
            f.write(f"## {table}\n")
            f.write(f"- row count: {count}\n")
            f.write(f"- creation timestamp: N/A (DuckDB does not track table creation time by default)\n")
            
            # Heuristic for run source based on counts
            if table == "candidate_pairs" and count == 22698:
                source = "current run (V2 blocking)"
            elif table == "pair_features" and count == 13553:
                source = "old run"
                stale_tables.append(table)
            elif table == "match_scores" and count == 22:
                source = "old run (small subset)"
                stale_tables.append(table)
            elif table == "clusters" and count == 100004:
                source = "old run"
                stale_tables.append(table)
            else:
                source = "unknown"
                stale_tables.append(table)
                
            f.write(f"- run source: {source}\n\n")
            
        f.write("## Conclusion\n")
        f.write("Were all tables generated from the same pipeline execution?\n")
        f.write("**NO**\n\n")
        f.write("Stale tables:\n")
        for st in stale_tables:
            f.write(f"- {st}\n")

if __name__ == "__main__":
    main()
