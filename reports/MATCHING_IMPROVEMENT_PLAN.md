# Matching Improvement Plan

## 1. Fix Splink prediction generation
The most severe bottleneck is that Splink is rejecting ~99.9% of candidates at the scoring stage because the model is not fully trained. The EM training rules fail to find sufficient pairs in the sample to estimate probabilities. Relaxing or correcting the training blocking rules to ensure estimates can be made will allow Splink to score all candidate pairs.
- Expected Recall Gain: +40% (virtually all scoring losses)
- Precision Impact: Moderate decrease (as more pairs are scored, some FPs will emerge)
- F1 Impact: High positive

## 2. Fix LSH Blocking Recall
2 pairs are still missed entirely by the blocking stage despite being in the V2 benchmark (exact or near-exact matches). Either the LSH threshold is too strict or features fed to LSH are malformed.
- Expected Recall Gain: +8%
- Precision Impact: Neutral
- F1 Impact: Moderate positive
