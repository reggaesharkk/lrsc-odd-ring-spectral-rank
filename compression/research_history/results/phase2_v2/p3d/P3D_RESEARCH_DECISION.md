# LRSC Phase II v2 — P3D Research Decision

Status: NUMERICAL DIAGNOSTIC COMPLETED
Decision: CLOSE FIXED-DICTIONARY BRANCH
Phase II v2 P3 gate: STILL OPEN
Final holdout: NOT EVALUATED

## Verified findings

Development cases: 96
Original LRSC dictionary rank: 41
Original benchmark K11 error: 0.0009623691276652463

LRSC full-span passes: 0 / 96
DCT K11 passes: 0 / 96
DCT full-span passes: 3 / 96

Mean LRSC full-span error: 0.113524102209092
Mean DCT full-span error: 0.0198146611678207

Required relative L2 tolerance: 0.001

## Interpretation

The original fixed M=99, k=49 LRSC channel
dictionary does not adequately approximate the
Phase II v2 development signals.

This does not invalidate the original LRSC theorem
or its separate fixed-instance K11 certificate.

This test did not measure encoded file sizes.
The dictionaries have different effective ranks.
No general compression-superiority conclusion follows.

## Decision

Do not implement this fixed dictionary as a P3 codec.

Preserve Phase II v1 and v2 evidence unchanged.

Investigate whether a source-dependent LRSC channel
representation is mathematically appropriate,
and account for all decoder side information.

Do not use reserved final-test data to select a model.

P3 candidate: NOT FROZEN.
