# Ground Truth Pair Classification

_Live DuckDB query — no mocks._

- GT pairs defined: 87
- Skipped (record not in 100k subset): 35
- Evaluated: 52
- Survived blocking: 6 (11.5%)
- Missed by blocking: 46

## Category Counts

| Category | Count | % of Evaluated |
|---|---|---|
| rebrand_alias | 45 | 86.5% |
| exact_normalized | 6 | 11.5% |
| punctuation_variation | 1 | 1.9% |

## Blocking Failure Mode Analysis

Total missed: **46**

| # | Question | Count | % of Missed |
|---|---|---|---|
| Q1 | Rebrand/alias | 45 | 97.8% |
| Q2 | Normalization gaps | 0 | 0.0% |
| Q3 | LSH threshold too strict | 1 | 2.2% |
| Q4 | Missing ticker/domain data | 0 | 0.0% |

> [!WARNING] Rebrands >20% of missed pairs — alias table should be designed.

## Full Pair Table

| # | Src A | Src B | Raw A | Raw B | Norm A | Norm B | J3 | JW | TJ | Blocked? | Category |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | edgar | wikidata | Apple Inc. | Apple Inc. | apple | apple | 1.000 | 1.000 | 1.000 | YES | exact_normalized |
| 2 | edgar | gleif | MICROSOFT CORP | MICROSOFT CORPORATION | microsoft | microsoft | 1.000 | 1.000 | 1.000 | YES | exact_normalized |
| 3 | edgar | wikidata | MICROSOFT CORP | Aslak Brekke | microsoft | aslak brekke | 0.000 | 0.296 | 0.000 | NO | rebrand_alias |
| 4 | gleif | wikidata | MICROSOFT CORPORATION | Aslak Brekke | microsoft | aslak brekke | 0.000 | 0.296 | 0.000 | NO | rebrand_alias |
| 5 | edgar | gleif | Alphabet Inc. | ALPHABET INC. | alphabet | alphabet | 1.000 | 1.000 | 1.000 | YES | exact_normalized |
| 6 | edgar | wikidata | Alphabet Inc. | Iveland Municipality | alphabet | iveland municipality | 0.000 | 0.397 | 0.000 | NO | rebrand_alias |
| 7 | gleif | wikidata | ALPHABET INC. | Iveland Municipality | alphabet | iveland municipality | 0.000 | 0.397 | 0.000 | NO | rebrand_alias |
| 8 | edgar | gleif | INTERNATIONAL BUSINESS MACHINES CORP | INTERNATIONAL BUSINESS MACHINES CORPORAT | international business machines | international business machines | 1.000 | 1.000 | 1.000 | YES | exact_normalized |
| 9 | edgar | wikidata | INTERNATIONAL BUSINESS MACHINES CORP | IBM | international business machines | ibm | 0.000 | 0.619 | 0.000 | NO | rebrand_alias |
| 10 | gleif | wikidata | INTERNATIONAL BUSINESS MACHINES CORPORAT | IBM | international business machines | ibm | 0.000 | 0.619 | 0.000 | NO | rebrand_alias |
| 11 | edgar | gleif | JOHNSON & JOHNSON | BNP PARIBAS | johnson johnson | bnp paribas | 0.000 | 0.380 | 0.000 | NO | rebrand_alias |
| 12 | edgar | wikidata | JOHNSON & JOHNSON | Papyrus Oxyrhynchus L 3525 | johnson johnson | papyrus oxyrhynchus l 3525 | 0.000 | 0.460 | 0.000 | NO | rebrand_alias |
| 13 | gleif | wikidata | BNP PARIBAS | Papyrus Oxyrhynchus L 3525 | bnp paribas | papyrus oxyrhynchus l 3525 | 0.000 | 0.481 | 0.000 | NO | rebrand_alias |
| 14 | edgar | gleif | EXXON MOBIL CORP | Wells Fargo Bank, National Association | exxon mobil | wells fargo bank national associati | 0.000 | 0.523 | 0.000 | NO | rebrand_alias |
| 15 | edgar | wikidata | EXXON MOBIL CORP | honey | exxon mobil | honey | 0.000 | 0.458 | 0.000 | NO | rebrand_alias |
| 16 | gleif | wikidata | Wells Fargo Bank, National Association | honey | wells fargo bank national associati | honey | 0.000 | 0.394 | 0.000 | NO | rebrand_alias |
| 17 | edgar | gleif | GENUINE PARTS CO | J.P. MORGAN SECURITIES PLC | genuine parts | j p morgan securities | 0.000 | 0.540 | 0.000 | NO | rebrand_alias |
| 18 | edgar | wikidata | GENUINE PARTS CO | Mühlberg/Elbe | genuine parts | mühlberg elbe | 0.000 | 0.455 | 0.000 | NO | rebrand_alias |
| 19 | gleif | wikidata | J.P. MORGAN SECURITIES PLC | Mühlberg/Elbe | j p morgan securities | mühlberg elbe | 0.000 | 0.499 | 0.000 | NO | rebrand_alias |
| 20 | edgar | gleif | VERIZON COMMUNICATIONS INC | Bloomberg Finance L.P. | verizon communications | bloomberg finance l p | 0.000 | 0.538 | 0.000 | NO | rebrand_alias |
| 21 | edgar | gleif | CATERPILLAR INC | JPMorgan Chase Bank, National Associatio | caterpillar | jpmorgan chase bank national associ | 0.000 | 0.476 | 0.000 | NO | rebrand_alias |
| 22 | edgar | wikidata | CATERPILLAR INC | S-210 | caterpillar | s 210 | 0.000 | 0.000 | 0.000 | NO | rebrand_alias |
| 23 | gleif | wikidata | JPMorgan Chase Bank, National Associatio | S-210 | jpmorgan chase bank national associ | s 210 | 0.000 | 0.317 | 0.000 | NO | rebrand_alias |
| 24 | edgar | gleif | COCA COLA CO | MORGAN STANLEY & CO. INTERNATIONAL PLC | coca cola | morgan stanley | 0.000 | 0.571 | 0.000 | NO | rebrand_alias |
| 25 | edgar | gleif | CISCO SYSTEMS, INC. | Royal Bank of Canada | cisco | royal bank of canada | 0.000 | 0.417 | 0.000 | NO | rebrand_alias |
| 26 | edgar | wikidata | CISCO SYSTEMS, INC. | Organization of the Black Sea Economic C | cisco | organization of the black sea econo | 0.000 | 0.502 | 0.000 | NO | rebrand_alias |
| 27 | gleif | wikidata | Royal Bank of Canada | Organization of the Black Sea Economic C | royal bank of canada | organization of the black sea econo | 0.033 | 0.593 | 0.100 | NO | rebrand_alias |
| 28 | edgar | wikidata | GameStop Corp. | Nordic Council | gamestop | nordic council | 0.000 | 0.399 | 0.000 | NO | rebrand_alias |
| 29 | edgar | wikidata | Tesla, Inc. | Tesla | tesla | tesla | 1.000 | 1.000 | 1.000 | YES | exact_normalized |
| 30 | edgar | wikidata | General Motors Co | George Joseph Smith | general motors | george joseph smith | 0.000 | 0.717 | 0.000 | NO | punctuation_variation |
| 31 | edgar | gleif | MERCADOLIBRE INC | JPMORGAN CHASE & CO. | mercadolibre | jpmorgan chase | 0.000 | 0.560 | 0.000 | NO | rebrand_alias |
| 32 | edgar | wikidata | MERCADOLIBRE INC | Pierre-Emerick Aubameyang | mercadolibre | pierre emerick aubameyang | 0.031 | 0.574 | 0.000 | NO | rebrand_alias |
| 33 | gleif | wikidata | JPMORGAN CHASE & CO. | Pierre-Emerick Aubameyang | jpmorgan chase | pierre emerick aubameyang | 0.000 | 0.547 | 0.000 | NO | rebrand_alias |
| 34 | edgar | gleif | MICROCHIP TECHNOLOGY INC | Goldman Sachs Bank Europe SE | microchip | goldman sachs bank europe | 0.000 | 0.410 | 0.000 | NO | rebrand_alias |
| 35 | edgar | wikidata | MICROCHIP TECHNOLOGY INC | Annette Peacock | microchip | annette peacock | 0.000 | 0.285 | 0.000 | NO | rebrand_alias |
| 36 | gleif | wikidata | Goldman Sachs Bank Europe SE | Annette Peacock | goldman sachs bank europe | annette peacock | 0.000 | 0.493 | 0.000 | NO | rebrand_alias |
| 37 | edgar | gleif | JPMORGAN CHASE & CO | JPMORGAN CHASE & CO. | jpmorgan chase | jpmorgan chase | 1.000 | 1.000 | 1.000 | YES | exact_normalized |
| 38 | edgar | wikidata | JPMORGAN CHASE & CO | political opposition | jpmorgan chase | political opposition | 0.000 | 0.493 | 0.000 | NO | rebrand_alias |
| 39 | gleif | wikidata | JPMORGAN CHASE & CO. | political opposition | jpmorgan chase | political opposition | 0.000 | 0.493 | 0.000 | NO | rebrand_alias |
| 40 | edgar | wikidata | CADENCE DESIGN SYSTEMS INC | mantra | cadence design | mantra | 0.000 | 0.492 | 0.000 | NO | rebrand_alias |
| 41 | edgar | gleif | PITNEY BOWES INC /DE/ | Bloomberg Finance L.P. | pitney bowes inc de | bloomberg finance l p | 0.000 | 0.549 | 0.000 | NO | rebrand_alias |
| 42 | edgar | wikidata | PITNEY BOWES INC /DE/ | BlackRock | pitney bowes inc de | blackrock | 0.000 | 0.497 | 0.000 | NO | rebrand_alias |
| 43 | gleif | wikidata | Bloomberg Finance L.P. | BlackRock | bloomberg finance l p | blackrock | 0.000 | 0.625 | 0.000 | NO | rebrand_alias |
| 44 | edgar | gleif | Salesforce, Inc. | GOLDMAN SACHS INTERNATIONAL | salesforce | goldman sachs | 0.000 | 0.528 | 0.000 | NO | rebrand_alias |
| 45 | edgar | wikidata | Salesforce, Inc. | Dow Jones Industrial Average | salesforce | dow jones industrial average | 0.000 | 0.493 | 0.000 | NO | rebrand_alias |
| 46 | gleif | wikidata | GOLDMAN SACHS INTERNATIONAL | Dow Jones Industrial Average | goldman sachs | dow jones industrial average | 0.000 | 0.530 | 0.000 | NO | rebrand_alias |
| 47 | edgar | wikidata | BERKSHIRE HATHAWAY INC | furniture | berkshire hathaway | furniture | 0.000 | 0.478 | 0.000 | NO | rebrand_alias |
| 48 | gleif | wikidata | INTERNATIONAL BUSINESS MACHINES CORPORAT | Julius Caesar | international business machines | julius caesar | 0.000 | 0.531 | 0.000 | NO | rebrand_alias |
| 49 | edgar | wikidata | CHEVRON CORP | enterprise resource planning | chevron | enterprise resource planning | 0.000 | 0.446 | 0.000 | NO | rebrand_alias |
| 50 | edgar | gleif | GEE Group Inc. | J.P. MORGAN SECURITIES PLC | gee | j p morgan securities | 0.000 | 0.460 | 0.000 | NO | rebrand_alias |
| 51 | edgar | wikidata | GEE Group Inc. | Piano Trio No. 2 | gee | piano trio no 2 | 0.000 | 0.000 | 0.000 | NO | rebrand_alias |
| 52 | gleif | wikidata | J.P. MORGAN SECURITIES PLC | Piano Trio No. 2 | j p morgan securities | piano trio no 2 | 0.000 | 0.547 | 0.000 | NO | rebrand_alias |

## Missed Pairs — Detailed

### edgar_789019 ↔ wikidata_Q1780518
- Sources: **edgar** ↔ **wikidata**
- Raw: `MICROSOFT CORP` vs `Aslak Brekke`
- Normalized: `microsoft` vs `aslak brekke`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.2963
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `MSFT`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### gleif_INR2EJN1ERAN0W5ZP974 ↔ wikidata_Q1780518
- Sources: **gleif** ↔ **wikidata**
- Raw: `MICROSOFT CORPORATION` vs `Aslak Brekke`
- Normalized: `microsoft` vs `aslak brekke`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.2963
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_1652044 ↔ wikidata_Q90592
- Sources: **edgar** ↔ **wikidata**
- Raw: `Alphabet Inc.` vs `Iveland Municipality`
- Normalized: `alphabet` vs `iveland municipality`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.3972
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `GOOGL`, Ticker B: `None`
- Domain A: `None`, Domain B: `iveland.kommune.no`

### gleif_5493006MHB84DD0ZWV18 ↔ wikidata_Q90592
- Sources: **gleif** ↔ **wikidata**
- Raw: `ALPHABET INC.` vs `Iveland Municipality`
- Normalized: `alphabet` vs `iveland municipality`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.3972
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `iveland.kommune.no`

### edgar_51143 ↔ wikidata_Q37156
- Sources: **edgar** ↔ **wikidata**
- Raw: `INTERNATIONAL BUSINESS MACHINES CORP` vs `IBM`
- Normalized: `international business machines` vs `ibm`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.6194
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `IBM`, Ticker B: `None`
- Domain A: `None`, Domain B: `ibm.com`

### gleif_VGRQXHF3J8VDLUA7XE92 ↔ wikidata_Q37156
- Sources: **gleif** ↔ **wikidata**
- Raw: `INTERNATIONAL BUSINESS MACHINES CORPORATION` vs `IBM`
- Normalized: `international business machines` vs `ibm`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.6194
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `ibm.com`

### edgar_200406 ↔ gleif_R0MUWSFPU8MPRO8K5P83
- Sources: **edgar** ↔ **gleif**
- Raw: `JOHNSON & JOHNSON` vs `BNP PARIBAS`
- Normalized: `johnson johnson` vs `bnp paribas`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.3798
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `JNJ`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_200406 ↔ wikidata_Q1569603
- Sources: **edgar** ↔ **wikidata**
- Raw: `JOHNSON & JOHNSON` vs `Papyrus Oxyrhynchus L 3525`
- Normalized: `johnson johnson` vs `papyrus oxyrhynchus l 3525`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4596
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `JNJ`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### gleif_R0MUWSFPU8MPRO8K5P83 ↔ wikidata_Q1569603
- Sources: **gleif** ↔ **wikidata**
- Raw: `BNP PARIBAS` vs `Papyrus Oxyrhynchus L 3525`
- Normalized: `bnp paribas` vs `papyrus oxyrhynchus l 3525`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4810
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_34088 ↔ gleif_KB1H1DSPRFMYMCUFXT09
- Sources: **edgar** ↔ **gleif**
- Raw: `EXXON MOBIL CORP` vs `Wells Fargo Bank, National Association`
- Normalized: `exxon mobil` vs `wells fargo bank national association`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5228
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `XOM`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_34088 ↔ wikidata_Q10987
- Sources: **edgar** ↔ **wikidata**
- Raw: `EXXON MOBIL CORP` vs `honey`
- Normalized: `exxon mobil` vs `honey`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4576
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `XOM`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### gleif_KB1H1DSPRFMYMCUFXT09 ↔ wikidata_Q10987
- Sources: **gleif** ↔ **wikidata**
- Raw: `Wells Fargo Bank, National Association` vs `honey`
- Normalized: `wells fargo bank national association` vs `honey`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.3937
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_40987 ↔ gleif_K6Q0W1PS1L1O4IQL9C32
- Sources: **edgar** ↔ **gleif**
- Raw: `GENUINE PARTS CO` vs `J.P. MORGAN SECURITIES PLC`
- Normalized: `genuine parts` vs `j p morgan securities`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5403
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `GPC`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_40987 ↔ wikidata_Q170301
- Sources: **edgar** ↔ **wikidata**
- Raw: `GENUINE PARTS CO` vs `Mühlberg/Elbe`
- Normalized: `genuine parts` vs `mühlberg elbe`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4551
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `GPC`, Ticker B: `None`
- Domain A: `None`, Domain B: `muehlberg-elbe.de`

### gleif_K6Q0W1PS1L1O4IQL9C32 ↔ wikidata_Q170301
- Sources: **gleif** ↔ **wikidata**
- Raw: `J.P. MORGAN SECURITIES PLC` vs `Mühlberg/Elbe`
- Normalized: `j p morgan securities` vs `mühlberg elbe`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4991
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `muehlberg-elbe.de`

### edgar_732712 ↔ gleif_5493001KJTIIGC8Y1R12
- Sources: **edgar** ↔ **gleif**
- Raw: `VERIZON COMMUNICATIONS INC` vs `Bloomberg Finance L.P.`
- Normalized: `verizon communications` vs `bloomberg finance l p`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5382
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `VZ`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_18230 ↔ gleif_7H6GLXDRUGQFU57RNE97
- Sources: **edgar** ↔ **gleif**
- Raw: `CATERPILLAR INC` vs `JPMorgan Chase Bank, National Association`
- Normalized: `caterpillar` vs `jpmorgan chase bank national association`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4758
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `CAT`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_18230 ↔ wikidata_Q380101
- Sources: **edgar** ↔ **wikidata**
- Raw: `CATERPILLAR INC` vs `S-210`
- Normalized: `caterpillar` vs `s 210`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.0000
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `CAT`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### gleif_7H6GLXDRUGQFU57RNE97 ↔ wikidata_Q380101
- Sources: **gleif** ↔ **wikidata**
- Raw: `JPMorgan Chase Bank, National Association` vs `S-210`
- Normalized: `jpmorgan chase bank national association` vs `s 210`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.3167
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_21344 ↔ gleif_4PQUHN3JPFGFNF3BB653
- Sources: **edgar** ↔ **gleif**
- Raw: `COCA COLA CO` vs `MORGAN STANLEY & CO. INTERNATIONAL PLC`
- Normalized: `coca cola` vs `morgan stanley`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5709
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `KO`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_858877 ↔ gleif_ES7IP3U3RHIGC71XBU11
- Sources: **edgar** ↔ **gleif**
- Raw: `CISCO SYSTEMS, INC.` vs `Royal Bank of Canada`
- Normalized: `cisco` vs `royal bank of canada`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4167
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `CSCO`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_858877 ↔ wikidata_Q380340
- Sources: **edgar** ↔ **wikidata**
- Raw: `CISCO SYSTEMS, INC.` vs `Organization of the Black Sea Economic Cooperation`
- Normalized: `cisco` vs `organization of the black sea economic cooperation`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5017
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `CSCO`, Ticker B: `None`
- Domain A: `None`, Domain B: `bsec-organization.org`

### gleif_ES7IP3U3RHIGC71XBU11 ↔ wikidata_Q380340
- Sources: **gleif** ↔ **wikidata**
- Raw: `Royal Bank of Canada` vs `Organization of the Black Sea Economic Cooperation`
- Normalized: `royal bank of canada` vs `organization of the black sea economic cooperation`
- Jaccard 3-gram: **0.0328** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5927
- Token Jaccard: 0.1000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `bsec-organization.org`

### edgar_1326380 ↔ wikidata_Q146165
- Sources: **edgar** ↔ **wikidata**
- Raw: `GameStop Corp.` vs `Nordic Council`
- Normalized: `gamestop` vs `nordic council`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.3988
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `GME`, Ticker B: `None`
- Domain A: `None`, Domain B: `norden.org`

### edgar_1467858 ↔ wikidata_Q279143
- Sources: **edgar** ↔ **wikidata**
- Raw: `General Motors Co` vs `George Joseph Smith`
- Normalized: `general motors` vs `george joseph smith`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.7175
- Token Jaccard: 0.0000
- Category: **punctuation_variation**
- Ticker A: `GM`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_1099590 ↔ gleif_8I5DZWZKVSZI1NUHU748
- Sources: **edgar** ↔ **gleif**
- Raw: `MERCADOLIBRE INC` vs `JPMORGAN CHASE & CO.`
- Normalized: `mercadolibre` vs `jpmorgan chase`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5595
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `MELI`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_1099590 ↔ wikidata_Q44977
- Sources: **edgar** ↔ **wikidata**
- Raw: `MERCADOLIBRE INC` vs `Pierre-Emerick Aubameyang`
- Normalized: `mercadolibre` vs `pierre emerick aubameyang`
- Jaccard 3-gram: **0.0312** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5737
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `MELI`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### gleif_8I5DZWZKVSZI1NUHU748 ↔ wikidata_Q44977
- Sources: **gleif** ↔ **wikidata**
- Raw: `JPMORGAN CHASE & CO.` vs `Pierre-Emerick Aubameyang`
- Normalized: `jpmorgan chase` vs `pierre emerick aubameyang`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5471
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_827054 ↔ gleif_8IBZUGJ7JPLH368JE346
- Sources: **edgar** ↔ **gleif**
- Raw: `MICROCHIP TECHNOLOGY INC` vs `Goldman Sachs Bank Europe SE`
- Normalized: `microchip` vs `goldman sachs bank europe`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4098
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `MCHP`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_827054 ↔ wikidata_Q510855
- Sources: **edgar** ↔ **wikidata**
- Raw: `MICROCHIP TECHNOLOGY INC` vs `Annette Peacock`
- Normalized: `microchip` vs `annette peacock`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.2852
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `MCHP`, Ticker B: `None`
- Domain A: `None`, Domain B: `annettepeacock.com`

### gleif_8IBZUGJ7JPLH368JE346 ↔ wikidata_Q510855
- Sources: **gleif** ↔ **wikidata**
- Raw: `Goldman Sachs Bank Europe SE` vs `Annette Peacock`
- Normalized: `goldman sachs bank europe` vs `annette peacock`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4928
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `annettepeacock.com`

### edgar_19617 ↔ wikidata_Q192852
- Sources: **edgar** ↔ **wikidata**
- Raw: `JPMORGAN CHASE & CO` vs `political opposition`
- Normalized: `jpmorgan chase` vs `political opposition`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4929
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `JPM`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### gleif_8I5DZWZKVSZI1NUHU748 ↔ wikidata_Q192852
- Sources: **gleif** ↔ **wikidata**
- Raw: `JPMORGAN CHASE & CO.` vs `political opposition`
- Normalized: `jpmorgan chase` vs `political opposition`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4929
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_813672 ↔ wikidata_Q131510
- Sources: **edgar** ↔ **wikidata**
- Raw: `CADENCE DESIGN SYSTEMS INC` vs `mantra`
- Normalized: `cadence design` vs `mantra`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4921
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `CDNS`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_78814 ↔ gleif_5493001KJTIIGC8Y1R12
- Sources: **edgar** ↔ **gleif**
- Raw: `PITNEY BOWES INC /DE/` vs `Bloomberg Finance L.P.`
- Normalized: `pitney bowes inc de` vs `bloomberg finance l p`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5494
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `PBI`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_78814 ↔ wikidata_Q219635
- Sources: **edgar** ↔ **wikidata**
- Raw: `PITNEY BOWES INC /DE/` vs `BlackRock`
- Normalized: `pitney bowes inc de` vs `blackrock`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4971
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `PBI`, Ticker B: `None`
- Domain A: `None`, Domain B: `blackrock.com`

### gleif_5493001KJTIIGC8Y1R12 ↔ wikidata_Q219635
- Sources: **gleif** ↔ **wikidata**
- Raw: `Bloomberg Finance L.P.` vs `BlackRock`
- Normalized: `bloomberg finance l p` vs `blackrock`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.6250
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `blackrock.com`

### edgar_1108524 ↔ gleif_W22LROWP2IHZNBB6K528
- Sources: **edgar** ↔ **gleif**
- Raw: `Salesforce, Inc.` vs `GOLDMAN SACHS INTERNATIONAL`
- Normalized: `salesforce` vs `goldman sachs`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5282
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `CRM`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_1108524 ↔ wikidata_Q180816
- Sources: **edgar** ↔ **wikidata**
- Raw: `Salesforce, Inc.` vs `Dow Jones Industrial Average`
- Normalized: `salesforce` vs `dow jones industrial average`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4929
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `CRM`, Ticker B: `None`
- Domain A: `None`, Domain B: `spglobal.com`

### gleif_W22LROWP2IHZNBB6K528 ↔ wikidata_Q180816
- Sources: **gleif** ↔ **wikidata**
- Raw: `GOLDMAN SACHS INTERNATIONAL` vs `Dow Jones Industrial Average`
- Normalized: `goldman sachs` vs `dow jones industrial average`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5295
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `spglobal.com`

### edgar_1067983 ↔ wikidata_Q14745
- Sources: **edgar** ↔ **wikidata**
- Raw: `BERKSHIRE HATHAWAY INC` vs `furniture`
- Normalized: `berkshire hathaway` vs `furniture`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4778
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `BRK-B`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### gleif_VGRQXHF3J8VDLUA7XE92 ↔ wikidata_Q215750
- Sources: **gleif** ↔ **wikidata**
- Raw: `INTERNATIONAL BUSINESS MACHINES CORPORATION` vs `Julius Caesar`
- Normalized: `international business machines` vs `julius caesar`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5306
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_93410 ↔ wikidata_Q131508
- Sources: **edgar** ↔ **wikidata**
- Raw: `CHEVRON CORP` vs `enterprise resource planning`
- Normalized: `chevron` vs `enterprise resource planning`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4464
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `CVX`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_40570 ↔ gleif_K6Q0W1PS1L1O4IQL9C32
- Sources: **edgar** ↔ **gleif**
- Raw: `GEE Group Inc.` vs `J.P. MORGAN SECURITIES PLC`
- Normalized: `gee` vs `j p morgan securities`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.4603
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `JOB`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### edgar_40570 ↔ wikidata_Q210232
- Sources: **edgar** ↔ **wikidata**
- Raw: `GEE Group Inc.` vs `Piano Trio No. 2`
- Normalized: `gee` vs `piano trio no 2`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.0000
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `JOB`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`

### gleif_K6Q0W1PS1L1O4IQL9C32 ↔ wikidata_Q210232
- Sources: **gleif** ↔ **wikidata**
- Raw: `J.P. MORGAN SECURITIES PLC` vs `Piano Trio No. 2`
- Normalized: `j p morgan securities` vs `piano trio no 2`
- Jaccard 3-gram: **0.0000** (LSH threshold = 0.4)
- Jaro-Winkler: 0.5466
- Token Jaccard: 0.0000
- Category: **rebrand_alias**
- Ticker A: `None`, Ticker B: `None`
- Domain A: `None`, Domain B: `None`
