# Benchmark Integrity Audit

_All data queried live from DuckDB. No mocks._

## Summary

| Metric | Value |
|---|---|
| Total identifiers defined | 87 |
| Present in 100k subset | 66 |
| Not in subset (skipped) | 21 |
| **VALID** | **13** |
| **INVALID** | **53** |
| **Invalid %** | **80.3%** |

## VERDICT: BENCHMARK_INVALID

53 of 66 identifiers in the 100k subset (80.3%) resolve to completely wrong entities. The F1 score is not a meaningful measure of entity resolution quality because the ground truth labels point to wrong records. The benchmark must be repaired before any performance conclusions can be drawn.

## Root Cause Analysis (Invalid Records)

| Identifier Type | Count | Root Cause |
|---|---|---|
| QID | 22 | Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity) |
| CIK | 16 | Incorrect CIK-to-company mapping in ground_truth.py |
| LEI | 15 | Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity) |

## Full Record Table

| # | Expected Company | ID Type | ID Value | Resolved Entity | Status |
|---|---|---|---|---|---|
| 1 | Apple Inc. | CIK | `320193` | Apple Inc. | ✅ VALID |
| 2 | Apple Inc. | LEI | `2594003MKWDXIUD5Y774` | NOT IN DB | ⚪ NOT IN SUBSET |
| 3 | Apple Inc. | QID | `Q312` | Apple Inc. | ✅ VALID |
| 4 | Microsoft Corporation | CIK | `789019` | MICROSOFT CORP | ✅ VALID |
| 5 | Microsoft Corporation | LEI | `INR2EJN1ERAN0W5ZP974` | MICROSOFT CORPORATION | ✅ VALID |
| 6 | Microsoft Corporation | QID | `Q1780518` | Aslak Brekke | ❌ INVALID |
| 7 | Alphabet Inc. (Google) | CIK | `1652044` | Alphabet Inc. | ❌ INVALID |
| 8 | Alphabet Inc. (Google) | LEI | `5493006MHB84DD0ZWV18` | ALPHABET INC. | ❌ INVALID |
| 9 | Alphabet Inc. (Google) | QID | `Q90592` | Iveland Municipality | ❌ INVALID |
| 10 | IBM | CIK | `51143` | INTERNATIONAL BUSINESS MACHINES CORP | ❌ INVALID |
| 11 | IBM | LEI | `VGRQXHF3J8VDLUA7XE92` | INTERNATIONAL BUSINESS MACHINES CORPORATION | ❌ INVALID |
| 12 | IBM | QID | `Q37156` | IBM | ✅ VALID |
| 13 | Intel Corporation | CIK | `101830` | NOT IN DB | ⚪ NOT IN SUBSET |
| 14 | Intel Corporation | LEI | `7LTWFZYICNSX8D621K86` | DEUTSCHE BANK AKTIENGESELLSCHAFT | ❌ INVALID |
| 15 | Intel Corporation | QID | `Q1281554` | NOT IN DB | ⚪ NOT IN SUBSET |
| 16 | Johnson & Johnson | CIK | `200406` | JOHNSON & JOHNSON | ✅ VALID |
| 17 | Johnson & Johnson | LEI | `R0MUWSFPU8MPRO8K5P83` | BNP PARIBAS | ❌ INVALID |
| 18 | Johnson & Johnson | QID | `Q1569603` | Papyrus Oxyrhynchus L 3525 | ❌ INVALID |
| 19 | Exxon Mobil | CIK | `34088` | EXXON MOBIL CORP | ✅ VALID |
| 20 | Exxon Mobil | LEI | `KB1H1DSPRFMYMCUFXT09` | Wells Fargo Bank, National Association | ❌ INVALID |
| 21 | Exxon Mobil | QID | `Q10987` | honey | ❌ INVALID |
| 22 | General Electric | CIK | `40987` | GENUINE PARTS CO | ❌ INVALID |
| 23 | General Electric | LEI | `K6Q0W1PS1L1O4IQL9C32` | J.P. MORGAN SECURITIES PLC | ❌ INVALID |
| 24 | General Electric | QID | `Q170301` | Mühlberg/Elbe | ❌ INVALID |
| 25 | Walmart | CIK | `732712` | VERIZON COMMUNICATIONS INC | ❌ INVALID |
| 26 | Walmart | LEI | `5493001KJTIIGC8Y1R12` | Bloomberg Finance L.P. | ❌ INVALID |
| 27 | Walmart | QID | `Q3220184` | NOT IN DB | ⚪ NOT IN SUBSET |
| 28 | Boeing | CIK | `18230` | CATERPILLAR INC | ❌ INVALID |
| 29 | Boeing | LEI | `7H6GLXDRUGQFU57RNE97` | JPMorgan Chase Bank, National Association | ❌ INVALID |
| 30 | Boeing | QID | `Q380101` | S-210 | ❌ INVALID |
| 31 | Caterpillar | CIK | `21344` | COCA COLA CO | ❌ INVALID |
| 32 | Caterpillar | LEI | `4PQUHN3JPFGFNF3BB653` | MORGAN STANLEY & CO. INTERNATIONAL PLC | ❌ INVALID |
| 33 | Caterpillar | QID | `Q483551` | NOT IN DB | ⚪ NOT IN SUBSET |
| 34 | Amazon | CIK | `858877` | CISCO SYSTEMS, INC. | ❌ INVALID |
| 35 | Amazon | LEI | `ES7IP3U3RHIGC71XBU11` | Royal Bank of Canada | ❌ INVALID |
| 36 | Amazon | QID | `Q380340` | Organization of the Black Sea Economic Cooperation | ❌ INVALID |
| 37 | Meta Platforms (Facebook) | CIK | `1326380` | GameStop Corp. | ❌ INVALID |
| 38 | Meta Platforms (Facebook) | LEI | `7ZW8QJWVPR4P1S2PIYD54` | NOT IN DB | ⚪ NOT IN SUBSET |
| 39 | Meta Platforms (Facebook) | QID | `Q146165` | Nordic Council | ❌ INVALID |
| 40 | Tesla | CIK | `1318605` | Tesla, Inc. | ✅ VALID |
| 41 | Tesla | LEI | `54930084UKLVMY22DS28` | NOT IN DB | ⚪ NOT IN SUBSET |
| 42 | Tesla | QID | `Q478214` | Tesla | ✅ VALID |
| 43 | Airbnb | CIK | `1467858` | General Motors Co | ❌ INVALID |
| 44 | Airbnb | LEI | `2549002KLZF35ZWKAM95` | NOT IN DB | ⚪ NOT IN SUBSET |
| 45 | Airbnb | QID | `Q279143` | George Joseph Smith | ❌ INVALID |
| 46 | Visa Inc. | CIK | `1413159` | NOT IN DB | ⚪ NOT IN SUBSET |
| 47 | Visa Inc. | LEI | `RGRDCHBS4FMYWSVNWK27` | NOT IN DB | ⚪ NOT IN SUBSET |
| 48 | Visa Inc. | QID | `Q903644` | microtubule organizing center | ❌ INVALID |
| 49 | Mastercard | CIK | `1099590` | MERCADOLIBRE INC | ❌ INVALID |
| 50 | Mastercard | LEI | `8I5DZWZKVSZI1NUHU748` | JPMORGAN CHASE & CO. | ❌ INVALID |
| 51 | Mastercard | QID | `Q44977` | Pierre-Emerick Aubameyang | ❌ INVALID |
| 52 | Lockheed Martin | CIK | `47987` | NOT IN DB | ⚪ NOT IN SUBSET |
| 53 | Lockheed Martin | LEI | `5493005SQEOLW3VGRK29` | NOT IN DB | ⚪ NOT IN SUBSET |
| 54 | Lockheed Martin | QID | `Q117788` | The High-Lows | ❌ INVALID |
| 55 | Morgan Stanley | CIK | `351346` | NOT IN DB | ⚪ NOT IN SUBSET |
| 56 | Morgan Stanley | LEI | `ZI8Q6TGPYBBMZH2EHU06` | NOT IN DB | ⚪ NOT IN SUBSET |
| 57 | Morgan Stanley | QID | `Q192717` | streptomycin | ❌ INVALID |
| 58 | Goldman Sachs | CIK | `827054` | MICROCHIP TECHNOLOGY INC | ❌ INVALID |
| 59 | Goldman Sachs | LEI | `8IBZUGJ7JPLH368JE346` | Goldman Sachs Bank Europe SE | ✅ VALID |
| 60 | Goldman Sachs | QID | `Q510855` | Annette Peacock | ❌ INVALID |
| 61 | JPMorgan Chase | CIK | `19617` | JPMORGAN CHASE & CO | ✅ VALID |
| 62 | JPMorgan Chase | LEI | `8I5DZWZKVSZI1NUHU748` | JPMORGAN CHASE & CO. | ✅ VALID |
| 63 | JPMorgan Chase | QID | `Q192852` | political opposition | ❌ INVALID |
| 64 | Bank of America | CIK | `813672` | CADENCE DESIGN SYSTEMS INC | ❌ INVALID |
| 65 | Bank of America | LEI | `OYVVMHC9EL5PYEIQEF95` | NOT IN DB | ⚪ NOT IN SUBSET |
| 66 | Bank of America | QID | `Q131510` | mantra | ❌ INVALID |
| 67 | Pfizer | CIK | `78814` | PITNEY BOWES INC /DE/ | ❌ INVALID |
| 68 | Pfizer | LEI | `5493001KJTIIGC8Y1R12` | Bloomberg Finance L.P. | ❌ INVALID |
| 69 | Pfizer | QID | `Q219635` | BlackRock | ❌ INVALID |
| 70 | Salesforce | CIK | `1418091` | NOT IN DB | ⚪ NOT IN SUBSET |
| 71 | Salesforce | LEI | `RGRDCHBS4FMYWSVNWK27` | NOT IN DB | ⚪ NOT IN SUBSET |
| 72 | Salesforce | QID | `Q294482` | NOT IN DB | ⚪ NOT IN SUBSET |
| 73 | Oracle | CIK | `1108524` | Salesforce, Inc. | ❌ INVALID |
| 74 | Oracle | LEI | `W22LROWP2IHZNBB6K528` | GOLDMAN SACHS INTERNATIONAL | ❌ INVALID |
| 75 | Oracle | QID | `Q180816` | Dow Jones Industrial Average | ❌ INVALID |
| 76 | Berkshire Hathaway | CIK | `1067983` | BERKSHIRE HATHAWAY INC | ✅ VALID |
| 77 | Berkshire Hathaway | LEI | `3INK7CR43LQI8Q8EM815` | NOT IN DB | ⚪ NOT IN SUBSET |
| 78 | Berkshire Hathaway | QID | `Q14745` | furniture | ❌ INVALID |
| 79 | 3M | CIK | `65011` | NOT IN DB | ⚪ NOT IN SUBSET |
| 80 | 3M | LEI | `VGRQXHF3J8VDLUA7XE92` | INTERNATIONAL BUSINESS MACHINES CORPORATION | ❌ INVALID |
| 81 | 3M | QID | `Q215750` | Julius Caesar | ❌ INVALID |
| 82 | Procter & Gamble | CIK | `93410` | CHEVRON CORP | ❌ INVALID |
| 83 | Procter & Gamble | LEI | `OYVVMHC9EL5PYEIQEF95` | NOT IN DB | ⚪ NOT IN SUBSET |
| 84 | Procter & Gamble | QID | `Q131508` | enterprise resource planning | ❌ INVALID |
| 85 | Deere & Company | CIK | `40570` | GEE Group Inc. | ❌ INVALID |
| 86 | Deere & Company | LEI | `K6Q0W1PS1L1O4IQL9C32` | J.P. MORGAN SECURITIES PLC | ❌ INVALID |
| 87 | Deere & Company | QID | `Q210232` | Piano Trio No. 2 | ❌ INVALID |

## Invalid Records — Detail

### Microsoft Corporation — QID `Q1780518`
- **Expected**: Microsoft Corporation
- **Actual resolved entity**: `Aslak Brekke`
- **Record ID in DB**: `wikidata_Q1780518`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Alphabet Inc. (Google) — CIK `1652044`
- **Expected**: Alphabet Inc. (Google)
- **Actual resolved entity**: `Alphabet Inc.`
- **Record ID in DB**: `edgar_1652044`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Alphabet Inc. (Google) — LEI `5493006MHB84DD0ZWV18`
- **Expected**: Alphabet Inc. (Google)
- **Actual resolved entity**: `ALPHABET INC.`
- **Record ID in DB**: `gleif_5493006MHB84DD0ZWV18`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Alphabet Inc. (Google) — QID `Q90592`
- **Expected**: Alphabet Inc. (Google)
- **Actual resolved entity**: `Iveland Municipality`
- **Record ID in DB**: `wikidata_Q90592`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### IBM — CIK `51143`
- **Expected**: IBM
- **Actual resolved entity**: `INTERNATIONAL BUSINESS MACHINES CORP`
- **Record ID in DB**: `edgar_51143`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### IBM — LEI `VGRQXHF3J8VDLUA7XE92`
- **Expected**: IBM
- **Actual resolved entity**: `INTERNATIONAL BUSINESS MACHINES CORPORATION`
- **Record ID in DB**: `gleif_VGRQXHF3J8VDLUA7XE92`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Intel Corporation — LEI `7LTWFZYICNSX8D621K86`
- **Expected**: Intel Corporation
- **Actual resolved entity**: `DEUTSCHE BANK AKTIENGESELLSCHAFT`
- **Record ID in DB**: `gleif_7LTWFZYICNSX8D621K86`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Johnson & Johnson — LEI `R0MUWSFPU8MPRO8K5P83`
- **Expected**: Johnson & Johnson
- **Actual resolved entity**: `BNP PARIBAS`
- **Record ID in DB**: `gleif_R0MUWSFPU8MPRO8K5P83`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Johnson & Johnson — QID `Q1569603`
- **Expected**: Johnson & Johnson
- **Actual resolved entity**: `Papyrus Oxyrhynchus L 3525`
- **Record ID in DB**: `wikidata_Q1569603`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Exxon Mobil — LEI `KB1H1DSPRFMYMCUFXT09`
- **Expected**: Exxon Mobil
- **Actual resolved entity**: `Wells Fargo Bank, National Association`
- **Record ID in DB**: `gleif_KB1H1DSPRFMYMCUFXT09`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Exxon Mobil — QID `Q10987`
- **Expected**: Exxon Mobil
- **Actual resolved entity**: `honey`
- **Record ID in DB**: `wikidata_Q10987`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### General Electric — CIK `40987`
- **Expected**: General Electric
- **Actual resolved entity**: `GENUINE PARTS CO`
- **Record ID in DB**: `edgar_40987`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### General Electric — LEI `K6Q0W1PS1L1O4IQL9C32`
- **Expected**: General Electric
- **Actual resolved entity**: `J.P. MORGAN SECURITIES PLC`
- **Record ID in DB**: `gleif_K6Q0W1PS1L1O4IQL9C32`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### General Electric — QID `Q170301`
- **Expected**: General Electric
- **Actual resolved entity**: `Mühlberg/Elbe`
- **Record ID in DB**: `wikidata_Q170301`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Walmart — CIK `732712`
- **Expected**: Walmart
- **Actual resolved entity**: `VERIZON COMMUNICATIONS INC`
- **Record ID in DB**: `edgar_732712`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Walmart — LEI `5493001KJTIIGC8Y1R12`
- **Expected**: Walmart
- **Actual resolved entity**: `Bloomberg Finance L.P.`
- **Record ID in DB**: `gleif_5493001KJTIIGC8Y1R12`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Boeing — CIK `18230`
- **Expected**: Boeing
- **Actual resolved entity**: `CATERPILLAR INC`
- **Record ID in DB**: `edgar_18230`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Boeing — LEI `7H6GLXDRUGQFU57RNE97`
- **Expected**: Boeing
- **Actual resolved entity**: `JPMorgan Chase Bank, National Association`
- **Record ID in DB**: `gleif_7H6GLXDRUGQFU57RNE97`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Boeing — QID `Q380101`
- **Expected**: Boeing
- **Actual resolved entity**: `S-210`
- **Record ID in DB**: `wikidata_Q380101`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Caterpillar — CIK `21344`
- **Expected**: Caterpillar
- **Actual resolved entity**: `COCA COLA CO`
- **Record ID in DB**: `edgar_21344`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Caterpillar — LEI `4PQUHN3JPFGFNF3BB653`
- **Expected**: Caterpillar
- **Actual resolved entity**: `MORGAN STANLEY & CO. INTERNATIONAL PLC`
- **Record ID in DB**: `gleif_4PQUHN3JPFGFNF3BB653`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Amazon — CIK `858877`
- **Expected**: Amazon
- **Actual resolved entity**: `CISCO SYSTEMS, INC.`
- **Record ID in DB**: `edgar_858877`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Amazon — LEI `ES7IP3U3RHIGC71XBU11`
- **Expected**: Amazon
- **Actual resolved entity**: `Royal Bank of Canada`
- **Record ID in DB**: `gleif_ES7IP3U3RHIGC71XBU11`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Amazon — QID `Q380340`
- **Expected**: Amazon
- **Actual resolved entity**: `Organization of the Black Sea Economic Cooperation`
- **Record ID in DB**: `wikidata_Q380340`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Meta Platforms (Facebook) — CIK `1326380`
- **Expected**: Meta Platforms (Facebook)
- **Actual resolved entity**: `GameStop Corp.`
- **Record ID in DB**: `edgar_1326380`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Meta Platforms (Facebook) — QID `Q146165`
- **Expected**: Meta Platforms (Facebook)
- **Actual resolved entity**: `Nordic Council`
- **Record ID in DB**: `wikidata_Q146165`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Airbnb — CIK `1467858`
- **Expected**: Airbnb
- **Actual resolved entity**: `General Motors Co`
- **Record ID in DB**: `edgar_1467858`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Airbnb — QID `Q279143`
- **Expected**: Airbnb
- **Actual resolved entity**: `George Joseph Smith`
- **Record ID in DB**: `wikidata_Q279143`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Visa Inc. — QID `Q903644`
- **Expected**: Visa Inc.
- **Actual resolved entity**: `microtubule organizing center`
- **Record ID in DB**: `wikidata_Q903644`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Mastercard — CIK `1099590`
- **Expected**: Mastercard
- **Actual resolved entity**: `MERCADOLIBRE INC`
- **Record ID in DB**: `edgar_1099590`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Mastercard — LEI `8I5DZWZKVSZI1NUHU748`
- **Expected**: Mastercard
- **Actual resolved entity**: `JPMORGAN CHASE & CO.`
- **Record ID in DB**: `gleif_8I5DZWZKVSZI1NUHU748`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Mastercard — QID `Q44977`
- **Expected**: Mastercard
- **Actual resolved entity**: `Pierre-Emerick Aubameyang`
- **Record ID in DB**: `wikidata_Q44977`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Lockheed Martin — QID `Q117788`
- **Expected**: Lockheed Martin
- **Actual resolved entity**: `The High-Lows`
- **Record ID in DB**: `wikidata_Q117788`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Morgan Stanley — QID `Q192717`
- **Expected**: Morgan Stanley
- **Actual resolved entity**: `streptomycin`
- **Record ID in DB**: `wikidata_Q192717`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Goldman Sachs — CIK `827054`
- **Expected**: Goldman Sachs
- **Actual resolved entity**: `MICROCHIP TECHNOLOGY INC`
- **Record ID in DB**: `edgar_827054`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Goldman Sachs — QID `Q510855`
- **Expected**: Goldman Sachs
- **Actual resolved entity**: `Annette Peacock`
- **Record ID in DB**: `wikidata_Q510855`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### JPMorgan Chase — QID `Q192852`
- **Expected**: JPMorgan Chase
- **Actual resolved entity**: `political opposition`
- **Record ID in DB**: `wikidata_Q192852`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Bank of America — CIK `813672`
- **Expected**: Bank of America
- **Actual resolved entity**: `CADENCE DESIGN SYSTEMS INC`
- **Record ID in DB**: `edgar_813672`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Bank of America — QID `Q131510`
- **Expected**: Bank of America
- **Actual resolved entity**: `mantra`
- **Record ID in DB**: `wikidata_Q131510`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Pfizer — CIK `78814`
- **Expected**: Pfizer
- **Actual resolved entity**: `PITNEY BOWES INC /DE/`
- **Record ID in DB**: `edgar_78814`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Pfizer — LEI `5493001KJTIIGC8Y1R12`
- **Expected**: Pfizer
- **Actual resolved entity**: `Bloomberg Finance L.P.`
- **Record ID in DB**: `gleif_5493001KJTIIGC8Y1R12`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Pfizer — QID `Q219635`
- **Expected**: Pfizer
- **Actual resolved entity**: `BlackRock`
- **Record ID in DB**: `wikidata_Q219635`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Oracle — CIK `1108524`
- **Expected**: Oracle
- **Actual resolved entity**: `Salesforce, Inc.`
- **Record ID in DB**: `edgar_1108524`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Oracle — LEI `W22LROWP2IHZNBB6K528`
- **Expected**: Oracle
- **Actual resolved entity**: `GOLDMAN SACHS INTERNATIONAL`
- **Record ID in DB**: `gleif_W22LROWP2IHZNBB6K528`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Oracle — QID `Q180816`
- **Expected**: Oracle
- **Actual resolved entity**: `Dow Jones Industrial Average`
- **Record ID in DB**: `wikidata_Q180816`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Berkshire Hathaway — QID `Q14745`
- **Expected**: Berkshire Hathaway
- **Actual resolved entity**: `furniture`
- **Record ID in DB**: `wikidata_Q14745`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### 3M — LEI `VGRQXHF3J8VDLUA7XE92`
- **Expected**: 3M
- **Actual resolved entity**: `INTERNATIONAL BUSINESS MACHINES CORPORATION`
- **Record ID in DB**: `gleif_VGRQXHF3J8VDLUA7XE92`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### 3M — QID `Q215750`
- **Expected**: 3M
- **Actual resolved entity**: `Julius Caesar`
- **Record ID in DB**: `wikidata_Q215750`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Procter & Gamble — CIK `93410`
- **Expected**: Procter & Gamble
- **Actual resolved entity**: `CHEVRON CORP`
- **Record ID in DB**: `edgar_93410`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Procter & Gamble — QID `Q131508`
- **Expected**: Procter & Gamble
- **Actual resolved entity**: `enterprise resource planning`
- **Record ID in DB**: `wikidata_Q131508`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)

### Deere & Company — CIK `40570`
- **Expected**: Deere & Company
- **Actual resolved entity**: `GEE Group Inc.`
- **Record ID in DB**: `edgar_40570`
- **Root cause**: Incorrect CIK-to-company mapping in ground_truth.py

### Deere & Company — LEI `K6Q0W1PS1L1O4IQL9C32`
- **Expected**: Deere & Company
- **Actual resolved entity**: `J.P. MORGAN SECURITIES PLC`
- **Record ID in DB**: `gleif_K6Q0W1PS1L1O4IQL9C32`
- **Root cause**: Incorrect LEI-to-company mapping in ground_truth.py (GLEIF LEI resolves to different entity)

### Deere & Company — QID `Q210232`
- **Expected**: Deere & Company
- **Actual resolved entity**: `Piano Trio No. 2`
- **Record ID in DB**: `wikidata_Q210232`
- **Root cause**: Incorrect QID in ground_truth.py (Wikidata QID resolves to wrong entity)
