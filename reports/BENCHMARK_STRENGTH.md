# Benchmark V2 Strength Assessment

Total V2 pairs evaluated: **34**

## Difficulty Breakdown

| Difficulty | Count | % | Description |
|---|---|---|---|
| Easy | 31 | 91.2% | Exact match or corporate suffix variation |
| Medium | 3 | 8.8% | Abbreviation, token order, minor fuzzy |
| Hard | 0 | 0.0% | Major fuzzy, alias, rebrand, subsidiary |

## Benchmark Strength Verdict

**WEAK** — Benchmark is dominated by easy pairs. A simple exact-match baseline would score highly.

## Implications

- Easy pairs (91%): any system with correct blocking + exact-name lookup will catch these
- Medium pairs (9%): require fuzzy matching or token reasoning
- Hard pairs (0%): require alias tables, embedding similarity, or structured metadata matching

## Category Detail

| Category | Difficulty | Count | Typical Blocking Strategy |
|---|---|---|---|
| Exact Match | Easy | 20 | Any blocker catches this |
| Corporate Suffix Variation | Easy | 11 | LSH or exact normalized name |
| Abbreviation | Medium/Hard | 3 | Token overlap or alias table |