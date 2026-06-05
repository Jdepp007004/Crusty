import duckdb
import pandas as pd
from splink import Linker, SettingsCreator, DuckDBAPI

def main():
    conn = duckdb.connect("data/er.duckdb")
    df_edgar = conn.execute("SELECT * FROM records WHERE source='edgar' LIMIT 10").df()
    df_gleif = conn.execute("SELECT * FROM records WHERE source='gleif' LIMIT 10").df()
    
    settings = SettingsCreator(
        link_type="link_only",
        unique_id_column_name="record_id",
        blocking_rules_to_generate_predictions=[
            "EXISTS (SELECT 1 FROM candidate_pairs cp WHERE (cp.record_id_a = l.record_id AND cp.record_id_b = r.record_id) OR (cp.record_id_a = r.record_id AND cp.record_id_b = l.record_id))"
        ]
    )
    
    db_api = DuckDBAPI(connection=conn)
    linker = Linker([df_edgar, df_gleif], settings, db_api=db_api)
    
    try:
        df_pred = linker.inference.predict()
        print("Success! Pairs predicted:", len(df_pred.as_pandas_dataframe()))
    except Exception as e:
        print("Failed:", e)

if __name__ == "__main__":
    main()
