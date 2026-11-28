# LRSC Phase II v2 — P3A Research Decision

Status: COMPLETED EXPLORATORY PILOT
Decision: REJECT SIMPLE GATED PREDICTOR AS P3 CANDIDATE

Development windows: 96
Final windows evaluated: 0
Tolerance: 0.001

## Complete encoded-byte comparison

P2 baseline total: 18035
Gated predictor total: 18612
Linear predictor total: 18488

Minimum P2/gated total: 17435
Minimum P2/linear total: 17353
Minimum all three total: 17323

Additional gated contribution after linear: 30 bytes

## Masked-family specificity

Gated wins versus P2: 18 / 32
Gated wins versus ablation: 9 / 32

## Decision rationale

The gated predictor does not meet the specified
development targets.

The simpler linear predictor is stronger overall.

The phase-randomized control also benefits from gating.
No LRSC-specific compression advantage is established.

## Next step

Preserve P3A unchanged.

Develop a mechanism-level LRSC candidate based on
the ring redistribution operator, and compare against
an identically serialized non-LRSC ablation.

Do not generate or inspect the final 240 windows.

P3 candidate freeze: OPEN.
