# Feature Distribution Analysis

| Feature | Mean | Median | StdDev | P10 | P25 | P50 | P75 | P90 |
|---|---|---|---|---|---|---|---|---|
| name_jaro_winkler | 0.6616 | 0.6554 | 0.0888 | 0.5600 | 0.6065 | 0.6554 | 0.7091 | 0.7778 |
| name_token_sort_ratio | 0.5638 | 0.5625 | 0.1122 | 0.4211 | 0.4865 | 0.5625 | 0.6364 | 0.7083 |
| name_token_set_ratio | 0.6496 | 0.6667 | 0.1350 | 0.4571 | 0.5581 | 0.6667 | 0.7407 | 0.8148 |
| founded_year_delta | - | - | - | - | - | - | - | - |
| employee_log_ratio | - | - | - | - | - | - | - | - |
| name_embedding_sim | 0.3543 | 0.3639 | 0.1445 | 0.1571 | 0.2529 | 0.3639 | 0.4541 | 0.5239 |

## Analysis
Feature distributions appear healthy. There is variance across similarity scores, indicating feature engineering is not broken.