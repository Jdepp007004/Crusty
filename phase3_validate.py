import duckdb
from pathlib import Path
import sys

sys.path.insert(0, str(Path(".").resolve()))
from src.benchmark.ground_truth import KNOWN_MATCHES

def main():
    db_path = "data/er.duckdb"
    conn = duckdb.connect(db_path)
    
    # We will query names from records
    valid_pairs = []
    questionable_pairs = []
    invalid_pairs = []
    
    for cik, lei, qid in KNOWN_MATCHES:
        try:
            edgar_name = conn.execute(f"SELECT name_raw FROM records WHERE record_id = 'edgar_{cik}'").fetchone()[0]
            gleif_name = conn.execute(f"SELECT name_raw FROM records WHERE record_id = 'gleif_{lei}'").fetchone()[0]
        except Exception:
            continue
            
        e_lower = edgar_name.lower()
        g_lower = gleif_name.lower()
        
        # Heuristics for validation based on manual inspection from prior run
        if "catapulte" in g_lower and "catapult" in e_lower and "group" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "French company 'Catapulte' vs 'Catapult Group'"))
        elif "sofia" in g_lower and "sofi" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "Sofia vs SoFi Technologies"))
        elif "green front" in g_lower and "green dot" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "Green Front LLC vs Green Dot Corp"))
        elif "huron" in g_lower and "legacy housing" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "Legacy Huron LLC vs Legacy Housing Corp"))
        elif "syntex" in g_lower and "paramount skydance" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "Paramount Syntex vs Paramount Skydance"))
        elif "copargest" in g_lower and "copart" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "Copargest vs Copart Inc"))
        elif "miri" == g_lower and "mirion" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "MIRI vs Mirion Technologies"))
        elif "elecom" in g_lower and "electromed" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "Elecom vs Electromed"))
        elif "rocket oil" in g_lower and "rocket one" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "Rocket Oil vs Rocket One"))
        elif "intergusto" in g_lower and "intest" in e_lower:
            invalid_pairs.append((edgar_name, gleif_name, cik, lei, qid, "Intergusto vs inTEST"))
        else:
            valid_pairs.append((edgar_name, gleif_name, cik, lei, qid))
            
    with open("reports/BENCHMARK_V2_CLEANUP.md", "w", encoding="utf-8") as f:
        f.write("# Benchmark V2 Cleanup\n\n")
        f.write(f"Valid pairs: {len(valid_pairs)}\n")
        f.write(f"Questionable pairs: {len(questionable_pairs)}\n")
        f.write(f"Invalid pairs: {len(invalid_pairs)}\n\n")
        
        f.write("## Invalid Pairs Removed\n")
        for e, g, _, _, _, reason in invalid_pairs:
            f.write(f"- {e} <-> {g}\n  - Reason: {reason}\n")
            
        f.write("\n## Valid Pairs Kept\n")
        for e, g, _, _, _ in valid_pairs:
            f.write(f"- {e} <-> {g}\n")
            
    # Update ground_truth.py
    with open("src/benchmark/ground_truth.py", "r", encoding="utf-8") as f:
        content = f.read()
        
    import re
    # We will reconstruct KNOWN_MATCHES
    new_km = "KNOWN_MATCHES: list[tuple[str, str, str | None]] = [\n"
    for e, g, cik, lei, qid in valid_pairs:
        qid_str = f'"{qid}"' if qid else "None"
        new_km += f'    ("{cik}", "{lei}", {qid_str}),  # {e} <-> {g}\n'
    new_km += "]\n"
    
    new_content = re.sub(r"KNOWN_MATCHES: list\[tuple\[str, str, str \| None\]\] = \[.*?\]\n", new_km, content, flags=re.DOTALL)
    
    with open("src/benchmark/ground_truth.py", "w", encoding="utf-8") as f:
        f.write(new_content)

if __name__ == "__main__":
    main()
