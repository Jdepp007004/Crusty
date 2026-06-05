# Blocker Contribution Analysis

_V2 GT pairs evaluated: 34_

_Candidate pairs in DB: 22698_

## Overall Blocking Recall

- GT pairs surviving blocking: **29 / 34 (85.3%)**

## Recall Contribution Per Blocker

| Blocker | GT Pairs Captured | Recall Contribution |
|---|---|---|
| minhash | 29 | 85.3% |

## Per-Pair Blocking Detail

| # | EDGAR Name | GLEIF Name | Survived? | Blocker(s) | Category |
|---|---|---|---|---|---|
| 1 | Alphabet Inc. | ALPHABET INC. | YES | minhash | Exact Match |
| 2 | MICROSOFT CORP | MICROSOFT CORPORATION | YES | minhash | Exact Match |
| 3 | JPMORGAN CHASE & CO | JPMORGAN CHASE & CO. | YES | minhash | Exact Match |
| 4 | JOHNSON & JOHNSON | JOHNSON & JOHNSON FINANCE LIMITED | NO | — | Abbreviation |
| 5 | INTERNATIONAL BUSINESS MACHINES COR | INTERNATIONAL BUSINESS MACHINES COR | YES | minhash | Exact Match |
| 6 | GEE Group Inc. | GEE LIMITED | YES | minhash | Exact Match |
| 7 | SOUTH DAKOTA SOYBEAN PROCESSORS LLC | SOUTH DAKOTA SOYBEAN PROCESSORS, LL | YES | minhash | Exact Match |
| 8 | GREEN DOT CORP | Green Front LLC | NO | — | Corporate Suffix Variation |
| 9 | REDWOOD TRUST INC | REDWOOD TRUST, INC. | YES | minhash | Exact Match |
| 10 | MORGAN STANLEY EMERGING MARKETS DEB | MORGAN STANLEY EMERGING MARKETS INC | YES | minhash | Abbreviation |
| 11 | STAG Industrial, Inc. | STAG INDUSTRIAL, INC. | YES | minhash | Exact Match |
| 12 | ROYAL BANK OF CANADA | Royal Bank of Canada | YES | minhash | Exact Match |
| 13 | Lazard, Inc. | Lazard & Co. GmbH | YES | minhash | Exact Match |
| 14 | Fox Corp | FOX | YES | minhash | Exact Match |
| 15 | Catapult Group International Ltd | CATAPULTE | YES | minhash | Corporate Suffix Variation |
| 16 | Silver Storm Mining Ltd. | Silver Storm Mining Ltd. | YES | minhash | Exact Match |
| 17 | SoFi Technologies, Inc. | SOFIA | YES | minhash | Corporate Suffix Variation |
| 18 | BITGO HOLDINGS, INC. | BITGO HOLDINGS, INC. | YES | minhash | Exact Match |
| 19 | INTEST CORP | Intergusto GmbH | NO | — | Corporate Suffix Variation |
| 20 | Legacy Housing Corp | LEGACY HURON, LLC | YES | minhash | Corporate Suffix Variation |
| 21 | Paramount Skydance Corp | PARAMOUNT SYNTEX LIMITED | YES | minhash | Corporate Suffix Variation |
| 22 | PFIZER INC | PFIZER INTERNATIONAL LLC | YES | minhash | Exact Match |
| 23 | Great Eastern Holdings Ltd | GREAT EASTERN HOLDINGS LIMITED | YES | minhash | Exact Match |
| 24 | HELIOS TECHNOLOGIES, INC. | HELIOS | YES | minhash | Exact Match |
| 25 | NEUTRA CORP. | NEUTRA LP | YES | minhash | Abbreviation |
| 26 | Rocket One Inc. | ROCKET OIL COMPANY | YES | minhash | Corporate Suffix Variation |
| 27 | Xos, Inc. | XOS, INC. | YES | minhash | Exact Match |
| 28 | AURA SYSTEMS INC | AURA | YES | minhash | Exact Match |
| 29 | COPART INC | COPARGEST | YES | minhash | Corporate Suffix Variation |
| 30 | Oxford Lane Capital Corp. | OXFORD SQUARE CAPITAL CORP. | NO | — | Corporate Suffix Variation |
| 31 | Mirion Technologies, Inc. | MIRI | YES | minhash | Corporate Suffix Variation |
| 32 | CNO Financial Group, Inc. | CNO FINANCIAL GROUP, INC. | YES | minhash | Exact Match |
| 33 | Invesco DB Precious Metals Fund | INVESCO DB PRECIOUS METALS FUND | YES | minhash | Exact Match |
| 34 | Electromed, Inc. | ELECOM | NO | — | Corporate Suffix Variation |

## Missed Pairs — Blocking Failure Detail

### JOHNSON & JOHNSON ↔ JOHNSON & JOHNSON FINANCE LIMITED
- Norm A: `johnson johnson`
- Norm B: `johnson johnson finance`
- Jaccard 3-gram: 0.5333 (LSH threshold=0.4)
- Jaro-Winkler: 0.9304
- Category: Abbreviation
- Why missed: LSH collision failure

### GREEN DOT CORP ↔ Green Front LLC
- Norm A: `green dot`
- Norm B: `green front`
- Jaccard 3-gram: 0.3333 (LSH threshold=0.4)
- Jaro-Winkler: 0.9232
- Category: Corporate Suffix Variation
- Why missed: J3 < 0.4, below LSH threshold

### INTEST CORP ↔ Intergusto GmbH
- Norm A: `intest`
- Norm B: `intergusto`
- Jaccard 3-gram: 0.2 (LSH threshold=0.4)
- Jaro-Winkler: 0.92
- Category: Corporate Suffix Variation
- Why missed: J3 < 0.4, below LSH threshold

### Oxford Lane Capital Corp. ↔ OXFORD SQUARE CAPITAL CORP.
- Norm A: `oxford lane capital`
- Norm B: `oxford square capital`
- Jaccard 3-gram: 0.5 (LSH threshold=0.4)
- Jaro-Winkler: 0.9409
- Category: Corporate Suffix Variation
- Why missed: LSH collision failure

### Electromed, Inc. ↔ ELECOM
- Norm A: `electromed`
- Norm B: `elecom`
- Jaccard 3-gram: 0.2 (LSH threshold=0.4)
- Jaro-Winkler: 0.92
- Category: Corporate Suffix Variation
- Why missed: J3 < 0.4, below LSH threshold
