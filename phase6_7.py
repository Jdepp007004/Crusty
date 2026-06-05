import duckdb
from pathlib import Path
import os
import subprocess
import shutil

def main():
    # PHASE 6
    # Run analyze_false_negatives.py
    subprocess.run(["python", "analyze_false_negatives.py"])
    
    # Move the output to MATCHING_FAILURE_ANALYSIS_V2.md
    if os.path.exists("reports/MATCHING_FAILURE_ANALYSIS.md"):
        shutil.move("reports/MATCHING_FAILURE_ANALYSIS.md", "reports/MATCHING_FAILURE_ANALYSIS_V2.md")
        
    # PHASE 7
    # Run benchmark to capture output
    result = subprocess.run(["python", "main.py", "benchmark"], capture_output=True, text=True)
    out = result.stdout + "\n" + result.stderr
    
    gt_pairs = "Unknown"
    cand_pairs = "Unknown"
    tp = "Unknown"
    fp = "Unknown"
    fn = "Unknown"
    prec = "Unknown"
    rec = "Unknown"
    f1 = "Unknown"
    pq = "Unknown"
    rr = "Unknown"
    
    import re
    
    m_gt = re.search(r"GT pairs evaluated:\s+([\d,]+)", out)
    if m_gt: gt_pairs = m_gt.group(1)
    
    m_cand = re.search(r"Candidate pairs \(blocking\):\s+([\d,]+)", out)
    if m_cand: cand_pairs = m_cand.group(1)
    
    m_tp = re.search(r"True Positives:\s+([\d,]+)", out)
    if m_tp: tp = m_tp.group(1)
    
    m_fp = re.search(r"False Positives:\s+([\d,]+)", out)
    if m_fp: fp = m_fp.group(1)
    
    m_fn = re.search(r"False Negatives:\s+([\d,]+)", out)
    if m_fn: fn = m_fn.group(1)
    
    m_prec = re.search(r"Precision:\s+([\d\.]+)", out)
    if m_prec: prec = m_prec.group(1)
    
    m_rec = re.search(r"Recall:\s+([\d\.]+)", out)
    if m_rec: rec = m_rec.group(1)
    
    m_f1 = re.search(r"F1 Score:\s+([\d\.]+)", out)
    if m_f1: f1 = m_f1.group(1)
    
    m_pq = re.search(r"Pair Quality:\s+([\d\.]+)", out)
    if m_pq: pq = m_pq.group(1)
    
    m_rr = re.search(r"Reduction ratio:\s+([\d\.]+%?)", out)
    if m_rr: rr = m_rr.group(1)
    
    with open("reports/FINAL_BENCHMARK.md", "w", encoding="utf-8") as f:
        f.write("# Final Benchmark (V2)\n\n")
        f.write(f"Ground Truth Pairs: {gt_pairs}\n\n")
        f.write(f"Candidate Pairs: {cand_pairs}\n\n")
        f.write(f"True Positives: {tp}\n\n")
        f.write(f"False Positives: {fp}\n\n")
        f.write(f"False Negatives: {fn}\n\n")
        f.write(f"Precision: {prec}\n\n")
        f.write(f"Recall: {rec}\n\n")
        f.write(f"F1: {f1}\n\n")
        f.write(f"Pair Quality: {pq}\n\n")
        f.write(f"Reduction Ratio: {rr}\n\n")
        
if __name__ == "__main__":
    main()
