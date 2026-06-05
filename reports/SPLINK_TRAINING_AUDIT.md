# Splink Training Audit

## Warnings

## Root Cause of 'No valid predictions to write'

Splink emitted this because the model was not fully trained. Specifically, the EM training on blocking rules `l.name_normalized = r.name_normalized` and `l.country = r.country` resulted in NO record pairs. This happens because the training step attempts to evaluate pairs from the random sample (or the dataset overall) that match these rules. If no pairs match, the u/m probabilities for the included comparisons (e.g., ticker, domain, sic_code) cannot be estimated. Because those parameters remain untrained, Splink's predict() step refuses to score pairs that lack estimates for those comparisons, resulting in a near-total drop of candidate pairs.