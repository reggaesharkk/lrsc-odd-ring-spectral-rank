# LRSC Phase II v2 — P3C Research Decision

Status: COMPLETED EXPLORATORY NEGATIVE RESULT
P3 candidate freeze: OPEN
Final test evaluated: 0

## Verified results

Development windows: 96
Baseline total: 18035 bytes
Best without gate: 17994 estimated bytes
Best with gate: 17963 estimated bytes
Additional gated saving: 31 estimated bytes
Total estimated saving: 72 bytes

## Limitations

P3C is a feasibility screen, not a completed codec.
No independent P3C bitstream decoder was produced.
Cross-codec selection overhead was excluded.

The gate did not provide a substantial advantage and
did not demonstrate masked-family specificity.

## Decision

Close the current predictor/operator-inversion branch.
Preserve P3A, P3B and P3C without modification.
Do not advance to the final-test evaluation.

Return to the actual LRSC spectral-channel mechanism.
Require an independently decodable bitstream and a
matched non-LRSC ablation before freezing P3.

Preserve all reserved final-test data untouched.
