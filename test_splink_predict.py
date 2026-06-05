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
            "1=1"
        ],
        comparisons=[]
    )
    
    db_api = DuckDBAPI(connection=conn)
    linker = Linker([df_edgar, df_gleif], settings, db_api=db_api)
    
    try:
        # expect error due to empty comparisons, but we can catch it
        df_pred = linker.inference.predict()
        print(len(df_pred.as_pandas_dataframe()))
    except Exception as e:
        print("Failed:", e)

if __name__ == "__main__":
    main()
