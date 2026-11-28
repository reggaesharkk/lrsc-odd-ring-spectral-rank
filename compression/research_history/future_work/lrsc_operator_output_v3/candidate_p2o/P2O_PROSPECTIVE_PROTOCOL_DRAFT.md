# LRSC V3-P2O — Prospective evaluation preregistration **draft**

**This is not a finalized preregistration.** P2O freezes only the exact portable P2M source and existing development vectors. It must not be described as production approval, an independent blind evaluation, or proof of LRSC-specific superiority.

## Frozen technical candidate (for a future study)

- Input: one 99-sample real finite FP64 vector **y**, representing a derived periodic-Laplacian operator output; not the original source measurements.
- Tolerance: relative L2 error at most 0.001, evaluated with a stable, fail-closed metric against **y**; verify zero and extreme-value handling.
- Candidate A: P2C sparse-index (`L3C1` v1 mode 0).
- Candidate B: P2B dense FP16 + zlib (`P2B1` v1 dense mode).
- Safe fallbacks: dense FP32 raw and FP64 raw, as implemented in the frozen source.
- Choose the shortest **complete serialized** valid bitstream; the dense mode wins a byte tie.
- Standalone decoder checks magic, length, version, bounds, CRC, decompression completion, and finite reconstructed values. CRC32 is not authentication.
- Normal encoder dependency: Python 3.12+ and NumPy; record exact versions and machine architecture. CLI uses NumPy even for decode `.npy` I/O. Library decoder has no NumPy dependency.

## Required before any new prospective data are accessed

1. Write a final **versioned source-selection manifest** stating the exact new dataset sources, fixed acquisition dates/URLs or immutable hashes, inclusion/exclusion rules, normalization, the periodic-Laplacian transform, window boundaries and policies for missing data.
2. Declare and freeze a dataset split, sampling method, sample count, and whether input outputs have naturally occurring structure or are derived transformations. Do not tune on prospective cases after viewing results.
3. Preselect fair comparators. At minimum compare complete serialized bytes for raw FP64, raw FP32 (only if tolerance passes), dense FP16+zlib, dense FP16+zstd, and at least one matched generic sparse-index codec **using the same support and coefficient precision**. Any added methods or parameter search should be preregistered.
4. Account for all headers, mode flags, quantization, dictionaries, metadata and any per-file selection overhead. Report relative L2 for each codec and exclude candidates that fail tolerance; retain all failures in the record.
5. Define primary endpoint as **total counted encoded bytes at tolerance across all eligible windows**, paired by sample and including zero-benefit cases. Report per-group outcomes and decoder fidelity. Secondary metrics: encode/decode throughput, peak memory, reproducibility, and worst-case errors.
6. Define what qualifies as *LRSC-specific*: the method must outperform a generic support-matched ablation under identical bit accounting. Gains caused only by sparsity or clustering are **generic**, not an LRSC-specific discovery.
7. State that previous P2F/P2H 142 windows are **development only** and may not count as prospective validation.
8. Freeze a new evaluation runner, decoder/encoder versions, selected comparators, and the source-selection manifest with SHA-256 **before** running a prospective test.
9. Do **not** use either reserved final holdout until a later separately authorized, finalized protocol is locked. P2O makes no such authorization.

## Decision gates after prospective testing

- Verify sources, data, scripts and outputs against their recorded SHA-256 hashes.
- Reproduce all bitstreams and decoding on a separate platform.
- Compare rate-distortion at the **same tolerance and source target**; do not compare source measurements to transformed outputs as though they were the same data.
- If improvements vanish under support-matched controls, report this as a negative LRSC-specific finding, even if the codec remains useful as generic compression software.
- Only consider production readiness after input-size limits, malicious-stream testing/fuzzing, API/packaging metadata, dependency bounds, and license review.
