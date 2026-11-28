# LRSC V3-P2F: measured-source operator-output stress test

Status: exploratory *external-source* validation, not independent certification or final holdout.

Historical V3-P0/P1 and P2B-P2E remain unchanged. Previous 240-sample holdout and new V3 holdout are not read or generated.

## Target of compression

99 float64 samples of the LRSC operator output **derived from public real observations**. Neither the original measured time series nor its normalization parameters are compressed or reconstructed. Every encoder receives only y, never source x, preimage z, family label, or metadata. We do NOT claim these are naturally measured LRSC operator signals.

## Source data and reproducibility

Download the three URLs exactly as listed in SOURCE_SPECS.json; retain complete downloaded bytes, SHA256, source URL, retrieval time (UTC), headers, row counts, and exclusion counts. Published datasets can change, so archive the downloaded snapshot. Source dates are not evaluated as time-sensitive predictions.

## Windowing

Preserve file order. For each declared numeric column, take disjoint blocks [0:99], [99:198] etc. Discard only the incomplete tail; record it. A full window with missing/nonfinite readings is **excluded with its reason**, not silently interpolated. A constant full window is not excluded: map it to the zero source and report the degenerate output separately. Never filter on output sparsity, compression gain or failure.

For each complete valid window, `x = 0.7*(raw - mean(raw))/std(raw)` (population standard deviation). For zero-variance x use zeros. Apply the fixed source-dependent LRSC stress mask threshold 0.08 and periodic stencil. Do not change scale or threshold after seeing results.

## Pre-registered benchmark

Use the exact existing P2B 21-mode encoder and independent P2B decoder and the existing P2C index/run encoder and separate P2C decoder. Verify all source hashes against archived frozen evidence before use. At tolerance 0.001, compare actual complete serialized bytes (including per-format headers, mode selection, CRC). For each signal, compute 3 nested totals:

1. Baseline excluding preimage: P2B dense or direct sparse output.
2. P2B all modes including generic sparse Laplacian preimage.
3. P2B all + P2C sparse-index and sparse-run codecs.

Store the actual winning self-describing bitstream, decode it separately and verify CRC and relative error. Treat per-window oracle choice as an optimistic encoder computation, not a released selection algorithm; runtime and energy are not measured. Count no untransmitted source metadata. The candidate is NOT frozen.

## Interpretation

Report each source, column, degenerate output count, invalid/missing windows, and total; zero targets separately. No claims of lossless compression, compression of the original measurements, LRSC-specific superiority, generality, or an independent final evaluation. Financial indices are related, weather columns are related, and neighboring windows can be autocorrelated: not independent trial replicates. No tuning or followup changes based on this result without a new recorded version.
