#!/usr/bin/env python3
"""show_pairs.py - dump all 52 GT pairs with names and classification."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(".").resolve()))

from src.benchmark.ground_truth import get_ground_truth_pairs
from src.db import get_conn


def trigrams(s):
    if len(s) < 3:
        return {s} if s else set()
    return {s[i:i+3] for i in range(len(s) - 2)}

def jaccard(a, b):
    ta, tb = trigrams(a), trigrams(b)
    if not ta and not tb: return 1.0
    if not ta or not tb: return 0.0
    return len(ta & tb) / len(ta | tb)

def jaro(s1, s2):
    if s1 == s2: return 1.0
    l1, l2 = len(s1), len(s2)
    if not l1 or not l2: return 0.0
    md = max(l1, l2) // 2 - 1
    if md < 0: md = 0
    s1m = [False]*l1; s2m = [False]*l2
    matches = 0
    for i in range(l1):
        for j in range(max(0,i-md), min(i+md+1,l2)):
            if s2m[j] or s1[i]!=s2[j]: continue
            s1m[i]=s2m[j]=True; matches+=1; break
    if not matches: return 0.0
    t=0; k=0
    for i in range(l1):
        if not s1m[i]: continue
        while not s2m[k]: k+=1
        if s1[i]!=s2[k]: t+=1
        k+=1
    return (matches/l1 + matches/l2 + (matches-t/2)/matches)/3

def jaro_winkler(s1, s2, p=0.1):
    j = jaro(s1, s2)
    prefix = sum(1 for c1,c2 in zip(s1[:4],s2[:4]) if c1==c2)
    return j + prefix*p*(1-j)

def token_jaccard(a, b):
    ta,tb = set(a.split()),set(b.split())
    if not ta and not tb: return 1.0
    if not ta or not tb: return 0.0
    return len(ta&tb)/len(ta|tb)

def classify(na, nb):
    if na == nb: return "exact_normalized"
    ta,tb = set(na.split()),set(nb.split())
    if ta and tb and (ta.issubset(tb) or tb.issubset(ta)): return "abbreviation"
    if sorted(ta)==sorted(tb) and ta!=tb: return "token_order"
    jw = jaro_winkler(na, nb)
    if jw >= 0.88: return "suffix_variation"
    if token_jaccard(na,nb) >= 0.5: return "suffix_variation"
    j3 = jaccard(na, nb)
    if j3 < 0.15 and jw < 0.7: return "rebrand_alias"
    return "punctuation_variation"


def main():
    conn = get_conn()
    rows = conn.execute("SELECT record_id, source, name_raw, name_normalized FROM records").fetchall()
    rec_map = {r[0]: {"source": r[1], "name_raw": r[2], "name_normalized": r[3] or ""} for r in rows}
    all_rids = set(rec_map)

    cp_rows = conn.execute("SELECT record_id_a, record_id_b FROM candidate_pairs").fetchall()
    cands = set()
    for a,b in cp_rows:
        cands.add((a,b) if a<b else (b,a))

    gt_pairs = get_ground_truth_pairs()
    pair_num = 0

    for a, b, _ in gt_pairs:
        if a not in all_rids or b not in all_rids:
            continue
        pair_num += 1
        ra, rb = rec_map[a], rec_map[b]
        na, nb = ra["name_normalized"], rb["name_normalized"]
        key = (a,b) if a<b else (b,a)
        survived = key in cands
        cat = classify(na, nb)
        j3 = jaccard(na, nb)
        jw = jaro_winkler(na, nb)

        print(f"--- Pair {pair_num:02d} {'[BLOCKED]' if survived else '[MISSED]'} ---")
        print(f"  Name A:  {ra['name_raw']}")
        print(f"  Source A: {ra['source']}  (id={a})")
        print(f"  Name B:  {rb['name_raw']}")
        print(f"  Source B: {rb['source']}  (id={b})")
        print(f"  Norm A:  {na}")
        print(f"  Norm B:  {nb}")
        print(f"  Jaccard 3g: {j3:.3f}  |  Jaro-Winkler: {jw:.3f}")
        print(f"  Classification: {cat}")
        print()


if __name__ == "__main__":
    main()
