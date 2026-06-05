import duckdb
from pathlib import Path

def main():
    db_path = "data/er.duckdb"
    conn = duckdb.connect(db_path)
    
    tables_to_drop = ["candidate_pairs", "pair_features", "match_scores", "clusters", "golden_records"]
    
    # also drop any __splink__ temporary tables to be safe
    splink_tables = conn.execute("SHOW TABLES").fetchall()
    for (t,) in splink_tables:
        if t.startswith("__splink__"):
            tables_to_drop.append(t)
            
    dropped = []
    
    for table in tables_to_drop:
        try:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
            dropped.append(table)
        except Exception as e:
            pass
            
    with open("reports/RESET_REPORT.md", "w", encoding="utf-8") as f:
        f.write("# Hard Reset Report\n\n")
        f.write("Removed the following derived artifact tables from DuckDB:\n")
        for d in dropped:
            f.write(f"- {d}\n")
            
if __name__ == "__main__":
    main()
