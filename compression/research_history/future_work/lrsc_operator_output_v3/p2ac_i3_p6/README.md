# LRSC V3 P6 — Matched even/odd codec experiment

**Version:** P6 pre-preregistration engineering build, 2026-11-23  
**Status:** Development-only, not lossless, not production, no new data acquisition, no prospective studies or historical final holdouts.

## Purpose

P5 tested three *reflection-even-only* 41-column dictionaries. All 96 development vectors contain substantial reflection-odd energy, and P5 always selected dense FP16+zlib. P6 fixes the target-class mismatch by explicitly encoding odd components as a separate, identical data stream for all three policies. It codes the even component with greedy P5-dictionary coefficients **and charges the residual in full**, then compares complete frame size against dense FP16+zlib, raw64 and an even/odd-only split codec.

All 96 original development vectors must match `development_outputs.npy` and `development_index.json` SHA256 and every individual vector row SHA256. The three P5 dictionaries are loaded **read-only** from the previously extracted P5 package under `D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p5\lrsc_p5_model.py`; the matching historical `SHA256SUMS.txt` is mandatory. The archived P5 model and previous experiments are never modified.

### Mathematical target

Let `y` contain 99 finite binary64 measurements of the previously constructed periodic operator **output** (not the original measured time series). Define `e[0]=y[0]` and, for `1 <= j <= 49`, `e[j]=(y[j]+y[99-j])/2`, `o[j]=(y[j]-y[99-j])/2`. Reconstruction is `y[j]=e[j]+o[j]`, `y[99-j]=e[j]-o[j]`. The 49-component **odd part is encoded identically** for LRSC, orbit-shifted and Fourier controls: IEEE binary16, compressed with zlib level 9. The even part is approximated using K in {1,2,4,8,12,16,20} P5 columns, with selected indices + coefficients stored in the frame; a separately quantized, zlib-compressed **even residual** ensures it is not silently discarded. A common K=0 even/odd split-only candidate is included. Every candidate must roundtrip and pass relative L2 <=0.001 to be eligible.

### Binary stream specification

Version 1, magic `P6E1`, 16-byte little-endian header `<4sBBBBHHI`: magic, version, mode, dictionary model ID, K, even/dense compressed body length, odd compressed body length, CRC32. CRC covers the 12 non-CRC header bytes plus entire body. Modes:

- 0: dense FP16+zlib (99 samples), model=0, k=0, odd_len=0.
- 1: P5-channel plus even residual plus identical odd payload. Byte layout K unsigned 8-bit indices, K little-endian FP16 coefficients, even-residual zlib (50 FP16 values), odd zlib (49 FP16 values). Model IDs 1=LRSC, 2=orbit shift, 3=Fourier control. Dictionary code is an external shared dependency.
- 2: raw FP64, 99 numbers stored directly, an exact fail-closed fallback.
- 3: even/odd split without a dictionary, both quantized and zipped.

The decoder checks version/magic, declared lengths, data CRC, duplicate/out-of-range indices, zlib exact termination, decompressed byte size, finite numbers and vectors. CRC is not authentication. This design does not certify a separately engineered native decoder, malicious-input resilience beyond unit tests, or cross-platform bit-exact output with different numerical libraries.

## Installation (Windows PowerShell)

1. Download this ZIP to the default Downloads directory.
2. Verify SHA256 against the **separate provided checksum** before extraction.
3. Refuse overwriting an existing workspace or results directory.
4. Extract into `D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p6`.
5. Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\p2ac_i3_p6\RUN_P6_WINDOWS.ps1" -Root D:\2111`.

Windows outputs `D:\2111\results\lrsc_operator_output_v3\p2ac_i3_p6_windows_development` with `P6_CASES.csv`, `P6_SUMMARY.json`, `P6_EVIDENCE_SHA256.txt`.

## Ubuntu WSL

The earlier `~/lrsc_p2ac_verify/.venv/bin/python` (Python 3.12 + NumPy) can be used. Run `bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p2ac_i3_p6/RUN_P6_UBUNTU.sh /mnt/d/2111`. Results are written under `~/lrsc_p2ac_verify/p6_linux_development` and the existing directory is not overwritten. To use another interpreter, set `P6_PY=/absolute/path/to/python`.

## Critical scientific boundaries

1. This is **lossy** bounded-error coding, with nominal relative-L2 <=0.001: it does *not* preserve byte-for-byte original values. It also targets derived 99-point operator outputs, not original input CSV files.
2. A successful code path is not a discovered compression gain. Report policy totals and paired differences, with negative results fully retained.
3. Codec sources must be frozen, independently reviewed and fully controlled before any new prospective source is opened. This package explicitly prohibits prospective GET, historical holdout reads and any release approval.
4. P6 dictionary source code is an external dependency rather than embedded in each 16-byte frame. Shared dictionary and runtime distribution cost is **not** included in per-vector bitstreams. A real deployment must account for it.
5. The P5 41-column basis may be ill-conditioned. Different LAPACK builds can pick different coefficients: report differences rather than promise bitwise identical streams across Windows and Linux.
6. Input vectors themselves were synthetically generated development operator outputs (despite the colloquial word “original” for the frozen files); they are not prospective field measurements.
7. This matched control uses original P5 three dictionaries and a common odd coder; this does **not** by itself isolate every theorem property or establish LRSC-specific superiority. Even a win would be exploratory.

## Safe preregistration gate

If there are no eligible LRSC dictionary bitstream wins, close the P6 branch as negative and return to model/target scientific fit. If wins occur, investigate numerical stability, full dictionary overhead, ablations and untouched-data protocol *without opening* either reserved final holdout during development.
