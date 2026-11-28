# LRSC v6 — Research Decision Record

Status: EXPERIMENTAL NEGATIVE RESULT
Diagnostic cases: 9
FP64 OMP passing cases: 0
Tolerance: 0.001
Maximum attempted atoms: 48
V6 runner SHA256: F04635D48A43681342E23363BBFB71D9944D05393B6D34F16BAD4166E3D277C6

## Findings

- All 67 original v6 real-data windows completed.
- Shifted LRSC achieved zero passing candidates and zero wins.
- All nine diagnostic windows failed the target tolerance
  using the tested sparse-selection procedure.
- FP64 and FP16 errors were very similar.
- The primary observed limitation is sparse approximation,
  not coefficient quantization.
- The enlarged dictionary has numerical rank 98, but
  its compact sparse representation remains unestablished.

## Decision

Preserve v0 through v6 unchanged.
Do not claim general-purpose LRSC compression superiority.
Investigate a new, structure-aware dictionary with fixed
external evaluation data and fair rate-distortion baselines.

## Evidence

D:\2111\results\v5
D:\2111\results\v6
D:\2111\results\v6_diagnostics
