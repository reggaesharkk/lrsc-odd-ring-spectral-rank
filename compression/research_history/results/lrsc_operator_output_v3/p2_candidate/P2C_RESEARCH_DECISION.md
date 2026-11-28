# LRSC V3-P2C — Research Decision

Status: DEVELOPMENT EXPERIMENT VERIFIED
Final holdout: NOT EVALUATED
Candidate: NOT FROZEN

## Results

96 development windows.
133 local evidence hashes verified.

Previous baseline: 11038 bytes
New selected total: 10681 bytes
Total saving: 357 bytes

Additional run-mode saving: 229 bytes
LRSC sparse run wins: 32/32
Generic sparse run wins: 0/32

LRSC coefficients: 549
LRSC contiguous runs: 160

Generic coefficients: 549
Generic contiguous runs: 433

## Interpretation

The byte advantage is explained by clustered
support geometry.

The generic comparison randomizes positions.
Therefore the current result does not establish
a unique LRSC compression advantage.

Per-window cross-codec dispatch overhead is
excluded from the reported combined totals.

## Decision

Preserve all P2B and P2C evidence unchanged.

Next experiment: P2D generic clustered-sparse
control with matched support counts, run counts,
coefficient values, and independent decoder.

No final holdout evaluation until the candidate,
controls and selection rules are frozen.
