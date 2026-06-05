# Matching Failure Analysis — V2 Ground Truth

_Live DuckDB query. No mocks._

## Pipeline State Note

- `match_scores` rows: 15 — from a prior small-subset run
- `pair_features` rows: 10994 — from prior 10k run
- `clusters` rows: 99966 — from last completed pipeline run
- `candidate_pairs` rows: 10994 — from current V2 blocking run

> The pipeline was cancelled during feature engineering. Match scores and features are from a **prior pipeline run** (different candidate set). Cluster assignments are from the prior completed 100k pipeline run.

## Summary

| Status | Count |
|---|---|
| GT pairs total | 24 |
| In DB | 24 |
| **True Positives** | **12** |
| **False Negatives** | **12** |
| — Blocking miss | 2 |
| — Splink not scored (pipeline incomplete) | 10 |
| — Splink prob < 0.5 | 0 |
| — Clustering miss | 0 |

## Failure Mode Classification

| Failure Mode | Count | Root Cause |
|---|---|---|
| Blocking miss | 2 | LSH did not generate pair as candidate |
| Splink not scored | 10 | Pair in candidates but pipeline cancelled before scoring |
| Splink threshold | 0 | match_probability below cluster threshold |
| Clustering miss | 0 | Scored above threshold but not co-clustered |

## True Positives (co-clustered)

| # | Company A | Company B | Blocker | Match Prob | Cluster |
|---|---|---|---|---|---|
| 1 | Alphabet Inc. | ALPHABET INC. | minhash | 0.8574 | cluster_950027ee-d4e |
| 2 | MICROSOFT CORP | MICROSOFT CORPORATION | minhash | 0.8574 | cluster_72feb317-117 |
| 3 | JPMORGAN CHASE & CO | JPMORGAN CHASE & CO. | minhash | 0.8574 | cluster_f51883b1-025 |
| 4 | INTERNATIONAL BUSINESS MACHINES COR | INTERNATIONAL BUSINESS MACHINES COR | minhash | 0.8574 | cluster_63c83c5b-8f7 |
| 5 | SOUTH DAKOTA SOYBEAN PROCESSORS LLC | SOUTH DAKOTA SOYBEAN PROCESSORS, LL | minhash | 0.8574 | cluster_bfeef5c2-b91 |
| 6 | REDWOOD TRUST INC | REDWOOD TRUST, INC. | minhash | 0.8574 | cluster_7e3c1c5d-f7b |
| 7 | STAG Industrial, Inc. | STAG INDUSTRIAL, INC. | minhash | 0.8574 | cluster_b100a63b-565 |
| 8 | BITGO HOLDINGS, INC. | BITGO HOLDINGS, INC. | minhash | 0.8574 | cluster_93fa2a58-049 |
| 9 | PFIZER INC | PFIZER INTERNATIONAL LLC | minhash | 0.8574 | cluster_ed171224-4c0 |
| 10 | Xos, Inc. | XOS, INC. | minhash | 0.8574 | cluster_0dfcb8f6-5a7 |
| 11 | CNO Financial Group, Inc. | CNO FINANCIAL GROUP, INC. | minhash | 0.8574 | cluster_57531add-53b |
| 12 | Invesco DB Precious Metals Fund | INVESCO DB PRECIOUS METALS FUND | minhash | 0.8574 | cluster_5f6760f2-131 |

## False Negatives — Full Detail

### FN-01: JOHNSON & JOHNSON ↔ JOHNSON & JOHNSON FINANCE LIMITED
- **Source A**: edgar  (`edgar_200406`)
- **Source B**: gleif  (`gleif_549300UKF5U8KAQ3KJ19`)
- **Norm A**: `johnson johnson`
- **Norm B**: `johnson johnson finance`
- **Live JW similarity**: 0.9304
- **Live token-set similarity**: 0.8933
- **In candidate pairs (V2 blocking)**: NO
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features**: NOT AVAILABLE (pair not in prior feature run)
- **Cluster A**: `cluster_963725a9-bd3a-52c1-b7ae-e5bc5e561fa2`
- **Cluster B**: `cluster_fa379785-51e2-5f68-9a10-af185b8ba200`
- **Same cluster**: False
- **Failure mode**: **BLOCKING_MISS**
- **Reason**: LSH did not place this pair in candidates. JW=0.9304 — pair should have been caught.

### FN-02: GEE Group Inc. ↔ GEE LIMITED
- **Source A**: edgar  (`edgar_40570`)
- **Source B**: gleif  (`gleif_98450002FD84EAA6C614`)
- **Norm A**: `gee`
- **Norm B**: `gee`
- **Live JW similarity**: 1.0
- **Live token-set similarity**: 1.0
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 1.0
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 1.0000001192092896
  - country_match: False
  - ticker_match: False
- **Cluster A**: `cluster_965098b5-1b4a-50de-b890-7f7cd3e767e5`
- **Cluster B**: `cluster_fa9038d6-b84b-54e5-a8f3-f3bf62bf5f78`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-03: MORGAN STANLEY EMERGING MARKETS DEBT FUND INC ↔ MORGAN STANLEY EMERGING MARKETS INC.
- **Source A**: edgar  (`edgar_904112`)
- **Source B**: gleif  (`gleif_BL60TLYXC6PQ5LPZS153`)
- **Norm A**: `morgan stanley emerging markets debt fund`
- **Norm B**: `morgan stanley emerging markets`
- **Live JW similarity**: 0.9512
- **Live token-set similarity**: 0.9512
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 0.9512194991111755
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 0.7086535692214966
  - country_match: True
  - ticker_match: False
- **Cluster A**: `cluster_bdf56705-4e36-5d60-b00b-b381ee3eb317`
- **Cluster B**: `cluster_ae659c32-c950-59b6-bdbb-9aefcf2c7927`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-04: ROYAL BANK OF CANADA ↔ Royal Bank of Canada
- **Source A**: edgar  (`edgar_1000275`)
- **Source B**: gleif  (`gleif_ES7IP3U3RHIGC71XBU11`)
- **Norm A**: `royal bank of canada`
- **Norm B**: `royal bank of canada`
- **Live JW similarity**: 1.0
- **Live token-set similarity**: 1.0
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 1.0
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 1.000000238418579
  - country_match: False
  - ticker_match: False
- **Cluster A**: `cluster_cd1bde67-f334-5515-b573-b56e1b191201`
- **Cluster B**: `cluster_684f3382-6c64-510c-8f71-29b733e972f1`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-05: Lazard, Inc. ↔ Lazard & Co. GmbH
- **Source A**: edgar  (`edgar_1311370`)
- **Source B**: gleif  (`gleif_529900GKOQNN2MWX7E67`)
- **Norm A**: `lazard`
- **Norm B**: `lazard`
- **Live JW similarity**: 1.0
- **Live token-set similarity**: 1.0
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 1.0
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 1.0
  - country_match: False
  - ticker_match: False
- **Cluster A**: `cluster_4200217d-da11-5de5-9f95-bad4d62003fa`
- **Cluster B**: `cluster_f15a8278-a290-57cf-bc8e-68e25f0c1ebd`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-06: Fox Corp ↔ FOX
- **Source A**: edgar  (`edgar_1754301`)
- **Source B**: gleif  (`gleif_9695006JBQN1BFDRY079`)
- **Norm A**: `fox`
- **Norm B**: `fox`
- **Live JW similarity**: 1.0
- **Live token-set similarity**: 1.0
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 1.0
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 1.0
  - country_match: False
  - ticker_match: False
- **Cluster A**: `cluster_0dcf9103-8b70-5cbd-8b42-aa8f7a27a904`
- **Cluster B**: `cluster_c52a7263-3a57-5830-8231-b6d5ea62c413`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-07: Silver Storm Mining Ltd. ↔ Silver Storm Mining Ltd.
- **Source A**: edgar  (`edgar_1682056`)
- **Source B**: gleif  (`gleif_894500WPVRSDR8BLH071`)
- **Norm A**: `silver storm mining`
- **Norm B**: `silver storm mining`
- **Live JW similarity**: 1.0
- **Live token-set similarity**: 1.0
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 1.0
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 0.9999999403953552
  - country_match: False
  - ticker_match: False
- **Cluster A**: `cluster_3e2a00b9-eeb5-5185-8e73-3253a80b369e`
- **Cluster B**: `cluster_6a84d226-af85-5c5e-9260-b5524c40af4d`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-08: Great Eastern Holdings Ltd ↔ GREAT EASTERN HOLDINGS LIMITED
- **Source A**: edgar  (`edgar_1291313`)
- **Source B**: gleif  (`gleif_875500VP8E4GKG3B1P45`)
- **Norm A**: `great eastern`
- **Norm B**: `great eastern`
- **Live JW similarity**: 1.0
- **Live token-set similarity**: 1.0
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 1.0
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 1.0
  - country_match: False
  - ticker_match: False
- **Cluster A**: `cluster_3a0dc2a3-87f0-5c76-9b0d-b0b746239f47`
- **Cluster B**: `cluster_15bd0175-6c40-539a-bebf-df336bfb4f7e`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-09: HELIOS TECHNOLOGIES, INC. ↔ HELIOS
- **Source A**: edgar  (`edgar_1024795`)
- **Source B**: gleif  (`gleif_984500DUF2DBRCBAB734`)
- **Norm A**: `helios`
- **Norm B**: `helios`
- **Live JW similarity**: 1.0
- **Live token-set similarity**: 1.0
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 1.0
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 0.9999999403953552
  - country_match: False
  - ticker_match: False
- **Cluster A**: `cluster_f7e2692b-28d6-553c-b994-f80e92eb40dd`
- **Cluster B**: `cluster_3d92a7cd-a77b-5079-bf22-9d91967fd8f1`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-10: NEUTRA CORP. ↔ NEUTRA LP
- **Source A**: edgar  (`edgar_1512886`)
- **Source B**: gleif  (`gleif_213800NSAUV8XE7KOO21`)
- **Norm A**: `neutra`
- **Norm B**: `neutra lp`
- **Live JW similarity**: 0.9333
- **Live token-set similarity**: 0.9333
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 0.9333333373069763
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 0.748919665813446
  - country_match: False
  - ticker_match: False
- **Cluster A**: `cluster_c15030d2-1816-54de-b9c9-c5a3e807953c`
- **Cluster B**: `cluster_fe541c21-cc21-588b-adce-2310baa041f9`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-11: AURA SYSTEMS INC ↔ AURA
- **Source A**: edgar  (`edgar_826253`)
- **Source B**: gleif  (`gleif_25490002SR4MOJC3OI49`)
- **Norm A**: `aura`
- **Norm B**: `aura`
- **Live JW similarity**: 1.0
- **Live token-set similarity**: 1.0
- **In candidate pairs (V2 blocking)**: YES — minhash
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features (prior run)**:
  - name_jaro_winkler: 1.0
  - name_token_set_ratio: 1.0
  - name_embedding_sim: 1.0000001192092896
  - country_match: False
  - ticker_match: False
- **Cluster A**: `cluster_d5d236f4-2ae7-57ae-b934-6c5a8a613900`
- **Cluster B**: `cluster_47a27be1-e3db-5d2d-b36d-06945c4b5312`
- **Same cluster**: False
- **Failure mode**: **SPLINK_NOT_SCORED**
- **Reason**: Pair was in candidate_pairs (V2 blocking run) but the pipeline was cancelled during feature engineering before Splink could score it. Cannot determine match probability without completing the pipeline.

### FN-12: Oxford Lane Capital Corp. ↔ OXFORD SQUARE CAPITAL CORP.
- **Source A**: edgar  (`edgar_1495222`)
- **Source B**: gleif  (`gleif_549300EGQH8WWU1U6Q06`)
- **Norm A**: `oxford lane capital`
- **Norm B**: `oxford square capital`
- **Live JW similarity**: 0.9409
- **Live token-set similarity**: 0.9409
- **In candidate pairs (V2 blocking)**: NO
- **Splink match_probability**: NOT SCORED (pipeline incomplete)
- **Features**: NOT AVAILABLE (pair not in prior feature run)
- **Cluster A**: `cluster_75dfe19f-d492-5845-97c2-f4553a187568`
- **Cluster B**: `cluster_780145b1-c4e3-5caa-a5bf-e9b58fe12523`
- **Same cluster**: False
- **Failure mode**: **BLOCKING_MISS**
- **Reason**: LSH did not place this pair in candidates. JW=0.9409 — pair should have been caught.

## Root Cause Summary

The primary root cause of false negatives is **pipeline incompleteness**.

- 10 of 12 FNs are `SPLINK_NOT_SCORED` — the pipeline was cancelled
  during feature engineering before Splink scored the V2 candidate pairs.
- The cluster assignments (from a prior run) do not reflect the V2 candidate pairs.
- A complete pipeline run is required before failure modes can be definitively classified.

**Actionable conclusion**: Run `python main.py pipeline --subset 100000` to completion,
then re-run this script. At that point, failure modes will be attributable to
Splink threshold, feature engineering gaps, or clustering — not pipeline state.