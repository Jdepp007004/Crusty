# Benchmark V2 Difficulty Analysis

_V2 pairs: 34 evaluated of 34 defined_

## Category Distribution

| Category | Count | % | Difficulty |
|---|---|---|---|
| Exact Match | 20 | 58.8% | Easy |
| Corporate Suffix Variation | 11 | 32.4% | Easy |
| Abbreviation | 3 | 8.8% | Medium/Hard |

## Full Pair Classification

| # | EDGAR Name | GLEIF Name | Norm A | Norm B | JW | J3 | Category | Difficulty | Blocked? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Alphabet Inc. | ALPHABET INC. | alphabet | alphabet | 1.0 | 1.0 | Exact Match | Easy | YES |
| 2 | MICROSOFT CORP | MICROSOFT CORPORATION | microsoft | microsoft | 1.0 | 1.0 | Exact Match | Easy | YES |
| 3 | JPMORGAN CHASE & CO | JPMORGAN CHASE & CO. | jpmorgan chase | jpmorgan chase | 1.0 | 1.0 | Exact Match | Easy | YES |
| 4 | JOHNSON & JOHNSON | JOHNSON & JOHNSON FINANCE LIMITED | johnson johnson | johnson johnson finance | 0.9304 | 0.5333 | Abbreviation | Medium | NO |
| 5 | INTERNATIONAL BUSINESS MACHINES CORP | INTERNATIONAL BUSINESS MACHINES CORPORAT | international business machine | international business machine | 1.0 | 1.0 | Exact Match | Easy | YES |
| 6 | GEE Group Inc. | GEE LIMITED | gee | gee | 1.0 | 1.0 | Exact Match | Easy | YES |
| 7 | SOUTH DAKOTA SOYBEAN PROCESSORS LLC | SOUTH DAKOTA SOYBEAN PROCESSORS, LLC | south dakota soybean processor | south dakota soybean processor | 1.0 | 1.0 | Exact Match | Easy | YES |
| 8 | GREEN DOT CORP | Green Front LLC | green dot | green front | 0.9232 | 0.3333 | Corporate Suffix Variation | Easy | NO |
| 9 | REDWOOD TRUST INC | REDWOOD TRUST, INC. | redwood trust | redwood trust | 1.0 | 1.0 | Exact Match | Easy | YES |
| 10 | MORGAN STANLEY EMERGING MARKETS DEBT FUN | MORGAN STANLEY EMERGING MARKETS INC. | morgan stanley emerging market | morgan stanley emerging market | 0.9512 | 0.7436 | Abbreviation | Medium | YES |
| 11 | STAG Industrial, Inc. | STAG INDUSTRIAL, INC. | stag industrial | stag industrial | 1.0 | 1.0 | Exact Match | Easy | YES |
| 12 | ROYAL BANK OF CANADA | Royal Bank of Canada | royal bank of canada | royal bank of canada | 1.0 | 1.0 | Exact Match | Easy | YES |
| 13 | Lazard, Inc. | Lazard & Co. GmbH | lazard | lazard | 1.0 | 1.0 | Exact Match | Easy | YES |
| 14 | Fox Corp | FOX | fox | fox | 1.0 | 1.0 | Exact Match | Easy | YES |
| 15 | Catapult Group International Ltd | CATAPULTE | catapult | catapulte | 0.9778 | 0.8571 | Corporate Suffix Variation | Easy | YES |
| 16 | Silver Storm Mining Ltd. | Silver Storm Mining Ltd. | silver storm mining | silver storm mining | 1.0 | 1.0 | Exact Match | Easy | YES |
| 17 | SoFi Technologies, Inc. | SOFIA | sofi | sofia | 0.96 | 0.6667 | Corporate Suffix Variation | Easy | YES |
| 18 | BITGO HOLDINGS, INC. | BITGO HOLDINGS, INC. | bitgo | bitgo | 1.0 | 1.0 | Exact Match | Easy | YES |
| 19 | INTEST CORP | Intergusto GmbH | intest | intergusto | 0.92 | 0.2 | Corporate Suffix Variation | Easy | NO |
| 20 | Legacy Housing Corp | LEGACY HURON, LLC | legacy housing | legacy huron | 0.9223 | 0.375 | Corporate Suffix Variation | Easy | YES |
| 21 | Paramount Skydance Corp | PARAMOUNT SYNTEX LIMITED | paramount skydance | paramount syntex | 0.9306 | 0.4286 | Corporate Suffix Variation | Easy | YES |
| 22 | PFIZER INC | PFIZER INTERNATIONAL LLC | pfizer | pfizer | 1.0 | 1.0 | Exact Match | Easy | YES |
| 23 | Great Eastern Holdings Ltd | GREAT EASTERN HOLDINGS LIMITED | great eastern | great eastern | 1.0 | 1.0 | Exact Match | Easy | YES |
| 24 | HELIOS TECHNOLOGIES, INC. | HELIOS | helios | helios | 1.0 | 1.0 | Exact Match | Easy | YES |
| 25 | NEUTRA CORP. | NEUTRA LP | neutra | neutra lp | 0.9333 | 0.5714 | Abbreviation | Medium | YES |
| 26 | Rocket One Inc. | ROCKET OIL COMPANY | rocket one | rocket oil | 0.92 | 0.6 | Corporate Suffix Variation | Easy | YES |
| 27 | Xos, Inc. | XOS, INC. | xos | xos | 1.0 | 1.0 | Exact Match | Easy | YES |
| 28 | AURA SYSTEMS INC | AURA | aura | aura | 1.0 | 1.0 | Exact Match | Easy | YES |
| 29 | COPART INC | COPARGEST | copart | copargest | 0.9333 | 0.375 | Corporate Suffix Variation | Easy | YES |
| 30 | Oxford Lane Capital Corp. | OXFORD SQUARE CAPITAL CORP. | oxford lane capital | oxford square capital | 0.9409 | 0.5 | Corporate Suffix Variation | Easy | NO |
| 31 | Mirion Technologies, Inc. | MIRI | mirion | miri | 0.9333 | 0.5 | Corporate Suffix Variation | Easy | YES |
| 32 | CNO Financial Group, Inc. | CNO FINANCIAL GROUP, INC. | cno financial | cno financial | 1.0 | 1.0 | Exact Match | Easy | YES |
| 33 | Invesco DB Precious Metals Fund | INVESCO DB PRECIOUS METALS FUND | invesco db precious metals fun | invesco db precious metals fun | 1.0 | 1.0 | Exact Match | Easy | YES |
| 34 | Electromed, Inc. | ELECOM | electromed | elecom | 0.92 | 0.2 | Corporate Suffix Variation | Easy | NO |

## Per-Category Detail

### Abbreviation (3 pairs)

- `JOHNSON & JOHNSON` ↔ `JOHNSON & JOHNSON FINANCE LIMITED`
  - Norm: `johnson johnson` ↔ `johnson johnson finance`
  - JW=0.9304, J3=0.5333, Blocked=False
- `MORGAN STANLEY EMERGING MARKETS DEBT FUND INC` ↔ `MORGAN STANLEY EMERGING MARKETS INC.`
  - Norm: `morgan stanley emerging markets debt fund` ↔ `morgan stanley emerging markets`
  - JW=0.9512, J3=0.7436, Blocked=True
- `NEUTRA CORP.` ↔ `NEUTRA LP`
  - Norm: `neutra` ↔ `neutra lp`
  - JW=0.9333, J3=0.5714, Blocked=True

### Corporate Suffix Variation (11 pairs)

- `GREEN DOT CORP` ↔ `Green Front LLC`
  - Norm: `green dot` ↔ `green front`
  - JW=0.9232, J3=0.3333, Blocked=False
- `Catapult Group International Ltd` ↔ `CATAPULTE`
  - Norm: `catapult` ↔ `catapulte`
  - JW=0.9778, J3=0.8571, Blocked=True
- `SoFi Technologies, Inc.` ↔ `SOFIA`
  - Norm: `sofi` ↔ `sofia`
  - JW=0.96, J3=0.6667, Blocked=True
- `INTEST CORP` ↔ `Intergusto GmbH`
  - Norm: `intest` ↔ `intergusto`
  - JW=0.92, J3=0.2, Blocked=False
- `Legacy Housing Corp` ↔ `LEGACY HURON, LLC`
  - Norm: `legacy housing` ↔ `legacy huron`
  - JW=0.9223, J3=0.375, Blocked=True

### Exact Match (20 pairs)

- `Alphabet Inc.` ↔ `ALPHABET INC.`
  - Norm: `alphabet` ↔ `alphabet`
  - JW=1.0, J3=1.0, Blocked=True
- `MICROSOFT CORP` ↔ `MICROSOFT CORPORATION`
  - Norm: `microsoft` ↔ `microsoft`
  - JW=1.0, J3=1.0, Blocked=True
- `JPMORGAN CHASE & CO` ↔ `JPMORGAN CHASE & CO.`
  - Norm: `jpmorgan chase` ↔ `jpmorgan chase`
  - JW=1.0, J3=1.0, Blocked=True
- `INTERNATIONAL BUSINESS MACHINES CORP` ↔ `INTERNATIONAL BUSINESS MACHINES CORPORATION`
  - Norm: `international business machines` ↔ `international business machines`
  - JW=1.0, J3=1.0, Blocked=True
- `GEE Group Inc.` ↔ `GEE LIMITED`
  - Norm: `gee` ↔ `gee`
  - JW=1.0, J3=1.0, Blocked=True
