# Splink Configuration Audit

## Current Blocking Rules
```python
blocking_rules_to_generate_predictions=[
    "l.name_normalized = r.name_normalized",
    "l.ticker = r.ticker",
    "l.domain = r.domain",
]
```

## Current Comparisons
```python
comparisons=[
    cl.JaroWinklerAtThresholds("name_normalized", [0.9, 0.8, 0.7]),
    cl.ExactMatch("ticker"),
    cl.ExactMatch("domain"),
    cl.ExactMatch("country"),
    cl.ExactMatch("sic_code"),
]
```

## Current EM Training Configuration
```python
# Phase 1: estimate u-probabilities via random sampling
linker.training.estimate_u_using_random_sampling(max_pairs=5_000_000)

# Phase 2: EM training
linker.training.estimate_parameters_using_expectation_maximisation("l.name_normalized = r.name_normalized")
linker.training.estimate_parameters_using_expectation_maximisation("l.country = r.country")
```

## Current Predict Configuration
```python
df_predictions = linker.inference.predict(threshold_match_probability=0.5)
```

## Unestimated Parameters
When running `predict()`, the following parameters are unestimated because EM training fails due to the blocking rules producing 0 pairs (meaning no exact matches were found within the subsets):

| Comparison | Parameter | Reason Not Estimated |
|---|---|---|
| `name_normalized` | `m_probability`, `u_probability` | EM block generated 0 pairs; random sampling found 0 pairs |
| `ticker` | `m_probability`, `u_probability` | EM block generated 0 pairs; random sampling found 0 pairs |
| `domain` | `m_probability`, `u_probability` | EM block generated 0 pairs; random sampling found 0 pairs |
| `country` | `m_probability`, `u_probability` | EM block generated 0 pairs; random sampling found 0 pairs |
| `sic_code` | `m_probability`, `u_probability` | EM block generated 0 pairs; random sampling found 0 pairs |

Because these are undefined, `predict()` refuses to evaluate pairs that hit these conditions, dropping 99.86% of the generated candidates.
