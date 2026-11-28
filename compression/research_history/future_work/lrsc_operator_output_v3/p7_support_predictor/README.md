# LRSC V3 P7 — Fixed-mask support predictor falsification (development only)

**Date:** 2026-11-23. **NO_GO_FOR_PROSPECTIVE_GET.** This is NOT a new production compressor, not a blind evaluation and not a proof of LRSC-specific superiority.

## Why P7 exists

P6-D2 showed that a full even/odd channel+residual representation was 5,848 bytes larger than its dense FP16+zlib baseline on 96 already explored development vectors. P7 asks a narrower, falsifiable question: *Does the theorem's 81/99-site fixed mask materially improve sparse support coding beyond a simple generic combinatorial index code?*

The original, SHA-256-pinned P2C `recover(y)` turns each 99-element operator output into its sparse preimage. The original P2C encoder and decoder are unchanged and included as source-bound references; the P5 theorem mask implementation is unchanged as well. These are user-authored research artifacts, not external packages.

P7 codecs are **new** and independently decoded, with 8-byte header + 4-byte CRC. All candidates use the same ordered IEEE FP16 preimage values. They differ only in the support representation:

- **Original P2C index:** count byte + one byte per support index; original `L3C1` framing.
- **Generic combinatorial rank:** count byte + fixed-width little-endian combinatorial rank of a size-k subset of 99.
- **LRSC mask-conditional rank:** count byte, in-mask count byte, separate combinatorial ranks of 81 masked and 18 unmasked positions.
- **Same-size rotated-mask control:** identical mask-conditional format after cyclically rolling all 99 mask bits by 7 sites, preserving exactly 81 active sites.

P7 accepts only sparse representations with k<49 and independently verified relative L2 <= 0.001. The 32 `lrsc_rough` windows have k=98 and are excluded from this sparse comparison; **this is not 96 windows all being compressed by P7**.

## How to run

1. Download the ZIP and verify its separately supplied SHA-256.
2. Extract to a **fresh** `D:\2111\future_work\lrsc_operator_output_v3\p7_support_predictor` directory.
3. Windows PowerShell: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\2111\future_work\lrsc_operator_output_v3\p7_support_predictor\RUN_P7_WINDOWS.ps1"`.
4. Ubuntu after Windows: `bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p7_support_predictor/RUN_P7_UBUNTU.sh /mnt/d/2111`.

The runners refuse to overwrite existing results. They require the original `development_outputs.npy` and `development_index.json`, bound to the exact previously verified SHA-256 values. No substituted synthetic data or restored holdouts are accepted. No external network or new prospective acquisition. Python + NumPy only; the embedded original files are imported read-only after SHA-256 checks. Set `PYTHONDONTWRITEBYTECODE=1` in both runners to suppress source directory cache contamination.

## Development evidence and interpretation

The developer's local, original-file-verified run passed all 15 tests and processed 96 generated development outputs; 64 sparse cases passed reconstruction and 32 rough cases were ineligible.

| 64 eligible sparse outputs only | Complete bytes |
|---|---:|
| Original P2C index | 4,126 |
| Generic combinatorial | **3,536** |
| LRSC conditional mask | 3,599 |
| Same-sized rotated mask | 3,601 |

The generic coder saves 590 bytes (14.3%) relative to original P2C's index representation **on these same development outputs only**. Every LRSC conditional frame is >= its generic combinatorial equivalent; LRSC saves **zero** complete frames against the generic coding method. Mask alignment against a rotated control is weak and may simply reflect target-family design. The already explored development signals cannot support final significance claims.

This is a more honest improvement direction: explore *generic sparse support coding* with strong competing codec baselines and out-of-sample tests before attributing anything to LRSC. The historical P2C source and P6 evidence are unchanged. No live acquisition or final holdout evaluation is authorized.
