# LRSC Single-Step Spectral Certificate v1.0

**Author:** Prince Upadhyay, Independent Research  
**Status:** Frozen-candidate computational certificate  
**Locked baseline:** `M=99`, `k_idx=49`, `theta=0.08`, `A=0.50`  
**Tolerance:** relative complex L2 error <= `0.001`

## Claim

For the locked one-step LRSC operator and the specified conjugate-balanced 50-channel decomposition, the recorded global subset optimization gives the first threshold crossing at K=11:

**K_0.001(0.50) = 11.**

This is a benchmark- and tolerance-specific computational statement. It is not a claim of physical dimensionality, a physical law, or a multi-step dynamical theorem.

## Operator and closure

Input: `X_i = 1 + A cos(2 pi k_idx i / M)`.

`j_i = X_i - min(X_(i-1), X_i, X_(i+1))`.

`m_i = 1[0.5((X_i-X_(i-1))^2 + (X_i-X_(i+1))^2) > theta]`.

With normalized forward DFTs, `DeltaX_exact[q] = (cos(2 pi q/M)-1) * hatY[q]`, where `Y=m*j`.

Channel 0 is scalar DC. Channels 1..49 combine conjugate Fourier indices r and M-r.

Fresh direct reconstruction in this release:
- active nodes: **81**
- full-channel closure relative error: **2.3808015585084204e-16**

## Directly reverified threshold ledger

| K | Recorded global subset | Direct relative error | Percent | threshold |
|---:|---|---:|---:|---|
| 1 | `{49}` | 0.024191796924433 | 2.419179692443% | FAIL |
| 2 | `{48, 49}` | 0.021715391412619 | 2.171539141262% | FAIL |
| 3 | `{0, 1, 49}` | 0.008528939402413 | 0.852893940241% | FAIL |
| 4 | `{0, 1, 48, 49}` | 0.002500311481442 | 0.250031148144% | FAIL |
| 5 | `{0, 1, 3, 48, 49}` | 0.002413193978567 | 0.241319397857% | FAIL |
| 6 | `{0, 1, 46, 47, 48, 49}` | 0.001874507079545 | 0.187450707955% | FAIL |
| 7 | `{0, 1, 45, 46, 47, 48, 49}` | 0.001735356145188 | 0.173535614519% | FAIL |
| 8 | `{0, 1, 44, 45, 46, 47, 48, 49}` | 0.001302595868239 | 0.130259586824% | FAIL |
| 9 | `{0, 1, 43, 44, 45, 46, 47, 48, 49}` | 0.001189894735124 | 0.118989473512% | FAIL |
| 10 | `{0, 1, 42, 43, 44, 45, 46, 47, 48, 49}` | 0.001039820619099 | 0.103982061910% | FAIL |
| 11 | `{0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49}` | 0.000962369127664 | 0.096236912766% | PASS |

Thus K=10 remains above `0.001`, while K=11 is below it.

## Global-optimality provenance

The subset identities above are the recorded outputs of the completed fixed-cardinality global search/optimization stage. This release independently rebuilds the operator and directly recomputes every listed residual from the original complex channel vectors.

The direct verifier by itself does **not** re-solve all combinatorial optimization problems. Therefore the global-optimality claim depends on the recorded completed search stage; the numerical residual and threshold-bracketing claims are independently executable from this release.

This distinction is deliberate: direct reconstruction verifies that the claimed subsets have the stated errors; it is not silently presented as a new exhaustive search.

## Structural observation

From K=6 through K=10, the recorded optima contain `{0,1}` plus a contiguous high-index edge block that expands downward. At K=11, channel 3 enters:

`{0,1,3,42,43,44,45,46,47,48,49}`.

This is an observed feature of this benchmark. Its analytic origin remains open.

## Claim boundary

ESTABLISHED BY DIRECT REPRODUCTION HERE: operator construction, N_act=81, full-channel closure, residuals of the recorded K=1..11 subsets, K10 failure, K11 success.

RECORDED GLOBAL-SEARCH RESULT: global minimizing subset identities K=1..11.

OPEN: analytic explanation of the edge block/channel 3, amplitude and threshold dependence, other carrier modes, other M, and recursive/multi-step behavior.

NOT CLAIMED: microscopic physics, emergent spacetime validation, universal spectral dimension, or any result outside the locked benchmark.

## Files

- `verify_lrsc_certificate_v1_0.py` - clean direct reconstruction verifier.
- `verify_output_v1_0.txt` - raw verifier output.
- `certificate_v1_0.json` - machine-readable certificate.
- `TECHNICAL_REPORT_v1_0.md` - this report.
- `SHA256SUMS.txt` - hashes for release contents.
