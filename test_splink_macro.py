import duckdb
import pandas as pd
from splink import Linker, SettingsCreator, DuckDBAPI

def main():
    conn = duckdb.connect("data/er.duckdb")
    df_edgar = conn.execute("SELECT * FROM records WHERE source='edgar' LIMIT 1000").df()
    df_gleif = conn.execute("SELECT * FROM records WHERE source='gleif' LIMIT 1000").df()
    
    conn.execute("""
    CREATE OR REPLACE MACRO is_candidate(ida, idb) AS (
        (ida || '-' || idb IN (SELECT record_id_a || '-' || record_id_b FROM candidate_pairs))
        OR 
        (idb || '-' || ida IN (SELECT record_id_a || '-' || record_id_b FROM candidate_pairs))
    )
    """)
    
    settings = SettingsCreator(
        link_type="link_only",
        unique_id_column_name="record_id",
        blocking_rules_to_generate_predictions=[
            "is_candidate(l.record_id, r.record_id)"
        ],
        comparisons=[]
    )
    
    db_api = DuckDBAPI(connection=conn)
    linker = Linker([df_edgar, df_gleif], settings, db_api=db_api)
    
    try:
        # this will fail at the match_weight step, but we only care about blocking time
        df_pred = linker.inference.predict()
    except Exception as e:
        print("Failed:", e)

if __name__ == "__main__":
    main()
