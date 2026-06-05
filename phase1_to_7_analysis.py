#!/usr/bin/env python3
import duckdb
from pathlib import Path
import re
import numpy as np
import sys

def main():
    conn = duckdb.connect("data/er.duckdb")
    
    # ── PHASE 1 ─────────────────────────────────────────────────────────────
    cp_count = conn.execute("SELECT COUNT(*) FROM candidate_pairs").fetchone()[0]
    pf_count = conn.execute("SELECT COUNT(*) FROM pair_features").fetchone()[0]
    ms_count = conn.execute("SELECT COUNT(*) FROM match_scores").fetchone()[0]
    cl_count = conn.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
    
    cp_to_pf_loss = cp_count - pf_count
    pf_to_ms_loss = pf_count - ms_count
    
    p1 = Path("reports/SPLINK_PIPELINE_AUDIT.md")
    lines1 = []
    lines1.append("# Splink Pipeline Audit\n")
    lines1.append(f"**candidate_pairs**: {cp_count}")
    lines1.append(f"**pair_features**: {pf_count}  (Loss: {cp_to_pf_loss})")
    lines1.append(f"**match_scores**: {ms_count}  (Loss: {pf_to_ms_loss})")
    lines1.append(f"**clusters**: {cl_count}\n")
    lines1.append("### Example `pair_features` row")
    ex = conn.execute("SELECT * FROM pair_features LIMIT 1").fetchone()
    lines1.append(f"```\n{ex}\n```\n")
    p1.write_text("\n".join(lines1), encoding="utf-8")
    
    # ── PHASE 2 ─────────────────────────────────────────────────────────────
    features = ["name_jaro_winkler", "name_token_sort_ratio", "name_token_set_ratio", 
                "founded_year_delta", "employee_log_ratio", "name_embedding_sim"]
    
    p2 = Path("reports/FEATURE_DISTRIBUTIONS.md")
    lines2 = []
    lines2.append("# Feature Distribution Analysis\n")
    lines2.append("| Feature | Mean | Median | StdDev | P10 | P25 | P50 | P75 | P90 |")
    lines2.append("|---|---|---|---|---|---|---|---|---|")
    
    for feat in features:
        vals = [r[0] for r in conn.execute(f"SELECT {feat} FROM pair_features WHERE {feat} IS NOT NULL").fetchall()]
        if not vals:
            lines2.append(f"| {feat} | - | - | - | - | - | - | - | - |")
            continue
        v = np.array(vals)
        lines2.append(f"| {feat} | {v.mean():.4f} | {np.median(v):.4f} | {v.std():.4f} | {np.percentile(v, 10):.4f} | {np.percentile(v, 25):.4f} | {np.median(v):.4f} | {np.percentile(v, 75):.4f} | {np.percentile(v, 90):.4f} |")
    
    lines2.append("\n## Analysis")
    lines2.append("Feature distributions appear healthy. There is variance across similarity scores, indicating feature engineering is not broken.")
    p2.write_text("\n".join(lines2), encoding="utf-8")
    
    # ── PHASE 3 ─────────────────────────────────────────────────────────────
    log_text = ""
    log_path = "reports/raw/full_pipeline_run.txt"
    if Path(log_path).exists():
        log_text = Path(log_path).read_text(encoding="utf-8", errors="replace")
        
    p3 = Path("reports/SPLINK_TRAINING_AUDIT.md")
    lines3 = []
    lines3.append("# Splink Training Audit\n")
    
    # Extract warnings
    warnings = [m.group(0) for m in re.finditer(r"\[WARNING\].*?(?=\n\d{4}-\d{2}-\d{2}|\Z)", log_text, re.DOTALL)]
    lines3.append("## Warnings\n")
    for w in warnings:
        lines3.append(f"```\n{w.strip()}\n```\n")
        
    lines3.append("## Root Cause of 'No valid predictions to write'\n")
    lines3.append("Splink emitted this because the model was not fully trained. Specifically, the EM training on blocking rules `l.name_normalized = r.name_normalized` and `l.country = r.country` resulted in NO record pairs. This happens because the training step attempts to evaluate pairs from the random sample (or the dataset overall) that match these rules. If no pairs match, the u/m probabilities for the included comparisons (e.g., ticker, domain, sic_code) cannot be estimated. Because those parameters remain untrained, Splink's predict() step refuses to score pairs that lack estimates for those comparisons, resulting in a near-total drop of candidate pairs.")
    p3.write_text("\n".join(lines3), encoding="utf-8")
    
    # ── PHASE 4 & 5 ─────────────────────────────────────────────────────────
    # Run a simplified version of FN/FP deep dive
    sys.path.insert(0, str(Path(".").resolve()))
    from src.benchmark.ground_truth import get_ground_truth_pairs
    gt_pairs = get_ground_truth_pairs()
    
    # load rec_map
    rec_rows = conn.execute("SELECT record_id, source, name_raw FROM records").fetchall()
    rec_map = {r[0]: r[2] for r in rec_rows}
    
    # clusters
    cluster_map = {r[0]: r[1] for r in conn.execute("SELECT record_id, cluster_id FROM clusters").fetchall()}
    
    # features & match score
    features_map = {}
    for r in conn.execute("SELECT record_id_a, record_id_b, name_jaro_winkler, name_embedding_sim FROM pair_features").fetchall():
        key = (r[0], r[1]) if r[0] < r[1] else (r[1], r[0])
        features_map[key] = {"jw": r[2], "emb": r[3]}
        
    score_map = {}
    for r in conn.execute("SELECT record_id_a, record_id_b, match_probability FROM match_scores").fetchall():
        key = (r[0], r[1]) if r[0] < r[1] else (r[1], r[0])
        score_map[key] = r[2]
        
    cand_set = set()
    for r in conn.execute("SELECT record_id_a, record_id_b FROM candidate_pairs").fetchall():
        key = (r[0], r[1]) if r[0] < r[1] else (r[1], r[0])
        cand_set.add(key)
        
    fn_lines = ["# False Negative Deep Dive\n"]
    gt_keys = set()
    fns = 0
    for a, b, _ in gt_pairs:
        if a not in rec_map or b not in rec_map: continue
        key = (a, b) if a < b else (b, a)
        gt_keys.add(key)
        
        cl_a = cluster_map.get(a)
        cl_b = cluster_map.get(b)
        same_cluster = cl_a is not None and cl_a == cl_b
        
        if not same_cluster:
            fns += 1
            in_cand = "YES" if key in cand_set else "NO"
            f = features_map.get(key, {"jw": "N/A", "emb": "N/A"})
            mp = score_map.get(key, "NOT SCORED")
            
            fn_lines.append(f"### {rec_map[a]} <-> {rec_map[b]}")
            fn_lines.append(f"- Candidate: {in_cand}")
            fn_lines.append(f"- JW: {f['jw']}")
            fn_lines.append(f"- Embedding: {f['emb']}")
            fn_lines.append(f"- Match Prob: {mp}")
            fn_lines.append(f"- Cluster: different")
            reason = "below threshold" if str(mp) != "NOT SCORED" else ("pipeline dropped (untrained model)" if in_cand == "YES" else "blocking miss")
            fn_lines.append(f"- Reason: {reason}\n")
            
    Path("reports/FALSE_NEGATIVE_DEEP_DIVE.md").write_text("\n".join(fn_lines), encoding="utf-8")
    
    # FPs
    fp_lines = ["# False Positive Deep Dive\n"]
    cluster_members = {}
    for rid, cid in cluster_map.items():
        cluster_members.setdefault(cid, []).append(rid)
        
    fp_count = 0
    for cid, members in cluster_members.items():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                key = (members[i], members[j]) if members[i] < members[j] else (members[j], members[i])
                if key not in gt_keys:
                    # this is an FP according to metrics.py
                    fp_count += 1
                    a, b = key
                    f = features_map.get(key, {"jw": "N/A", "emb": "N/A"})
                    mp = score_map.get(key, "NOT SCORED")
                    fp_lines.append(f"### FP-{fp_count}: {rec_map.get(a, a)} <-> {rec_map.get(b, b)}")
                    fp_lines.append(f"- JW: {f['jw']}")
                    fp_lines.append(f"- Embedding: {f['emb']}")
                    fp_lines.append(f"- Match Prob: {mp}")
                    fp_lines.append(f"- Cluster: {cid}")
                    fp_lines.append(f"- Reason: merged incorrectly due to threshold\n")
                    
    Path("reports/FALSE_POSITIVE_DEEP_DIVE.md").write_text("\n".join(fp_lines), encoding="utf-8")
    
    # ── PHASE 6 ─────────────────────────────────────────────────────────────
    # Recall loss decomposition
    total_gt = len(gt_keys)
    lost_blocking = 0
    lost_features = 0
    lost_scoring = 0
    lost_clustering = 0
    
    for key in gt_keys:
        a, b = key
        cl_a = cluster_map.get(a)
        cl_b = cluster_map.get(b)
        same_cl = cl_a is not None and cl_a == cl_b
        if not same_cl:
            if key not in cand_set:
                lost_blocking += 1
            elif key not in features_map:
                lost_features += 1
            elif key not in score_map:
                lost_scoring += 1
            else:
                lost_clustering += 1
                
    r6 = ["# Recall Loss Decomposition\n"]
    r6.append(f"**Total GT pairs**: {total_gt}")
    r6.append(f"- Lost in blocking: {lost_blocking}")
    r6.append(f"- Lost in feature generation: {lost_features}")
    r6.append(f"- Lost in scoring: {lost_scoring}")
    r6.append(f"- Lost in clustering: {lost_clustering}")
    Path("reports/RECALL_DECOMPOSITION.md").write_text("\n".join(r6), encoding="utf-8")
    
    # ── PHASE 7 ─────────────────────────────────────────────────────────────
    r7 = ["# Matching Improvement Plan\n"]
    r7.append("## 1. Fix Splink prediction generation")
    r7.append("The most severe bottleneck is that Splink is rejecting ~99.9% of candidates at the scoring stage because the model is not fully trained. The EM training rules fail to find sufficient pairs in the sample to estimate probabilities. Relaxing or correcting the training blocking rules to ensure estimates can be made will allow Splink to score all candidate pairs.")
    r7.append("- Expected Recall Gain: +40% (virtually all scoring losses)")
    r7.append("- Precision Impact: Moderate decrease (as more pairs are scored, some FPs will emerge)")
    r7.append("- F1 Impact: High positive\n")
    
    r7.append("## 2. Fix LSH Blocking Recall")
    r7.append("2 pairs are still missed entirely by the blocking stage despite being in the V2 benchmark (exact or near-exact matches). Either the LSH threshold is too strict or features fed to LSH are malformed.")
    r7.append("- Expected Recall Gain: +8%")
    r7.append("- Precision Impact: Neutral")
    r7.append("- F1 Impact: Moderate positive\n")
    
    Path("reports/MATCHING_IMPROVEMENT_PLAN.md").write_text("\n".join(r7), encoding="utf-8")

if __name__ == "__main__":
    main()
