# LRSC v1.1.1 — K₀.₀₀₁(0.50)=11 Numerical Reproducibility Supplement

Research author: **Prince Upadhyay, Independent Research**

This is a distinct supplementary deposit for the fixed single-step Local
Redistribution Stability Criterion benchmark: M=99, input index 49,
threshold 0.08, amplitude 0.50, and 50 conjugate-balanced channels with
the DC channel counted.

The author source bundle enumerates every subset of cardinality 1 through
10 (13,432,735,555 subsets in total) in IEEE double precision and directly
reconstructs a passing 11-channel witness. A separately implemented companion
reproduces the exhaustive search with a distinct bitmask traversal and checks
the selected K=10 optimum and K=11 witness using 50-digit numerical arithmetic.

For this benchmark, the best 10-channel numerical residual is approximately
0.001039820619099; the 11-channel witness residual is approximately
0.000962369127664. The tolerance is 0.001. Thus K₀.₀₀₁(0.50)=11 is a
**reproduced numerical result** for the specified operator and parameters.
The 50-digit check is limited to two subsets. This deposit does not claim a
formal proof or a certified interval enclosure of the entire search space.

Included files:

- `LRSC_v1_1_1_Source_Bundle.zip`: methods PDF, source, full search output,
  integrity hashes, and release notes.
- `LRSC_v1_1_1_Independent_Companion.zip`: independently implemented verifier,
  full output, two-subset high-precision cross-check, and integrity hashes.

The research authorship belongs to Prince Upadhyay. The companion's distinct
implementation is described as verification provenance; it does not change
authorship of the LRSC model and research claims.

This is a **new supplementary record**. Do not replace or revise historical
v1.1, frozen v1.2, or DOI 10.17605/OSF.IO/NM5BW. A later uniform interval
audit candidate is separate and is not represented here as a completed proof.

The checksums for the included ZIPs appear in `SHA256SUMS.txt`.
