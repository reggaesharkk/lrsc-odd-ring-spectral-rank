# LRSC operator-output V3-P2B: fair baseline competition

**Status:** development-only, generic codec baselines. This is NOT an LRSC-specific candidate or an evaluation of either reserved holdout.

These three scripts implement 21 **complete binary formats** built from a single 99-element operator output `y`. A separate decoder reconstructs output values without original source `x`, preimage `z`, seed, family or index data.

## Format

`P2B1` header (10 bytes: magic, version, mode, precision, compression, 99-sample length) + payload + CRC32 (4 bytes). Representations: direct dense output; sparse direct output; sparse periodic-Laplacian preimage, derived **from y alone** by Fourier inversion and median gauge. Precisions: dense FP16/FP32/FP64; sparse FP16/FP32. Compression: raw/zlib9/Zstandard9. The same support threshold is used for both sparse formats. The file header tells the independent decoder the representation/precision/compressor; each encoded stream includes its own dispatch cost.

Reconstruction relative L2 tolerance is `0.001`. Candidates that fail are discarded, not counted as passing. Each saved winning file is decoded again and hashed. All 96 development signals are included, 32 per family.

Development data and contract must already exist in `D:\2111\results\lrsc_operator_output_v3\p2_development` and `D:\2111\future_work\lrsc_operator_output_v3\prospective_p2`. The Python runner checks all 7 development-manifest hashes and all 96 per-row hashes.

## Running

In the existing Windows virtual environment, with `numpy`, `zstandard` and optional `pytest` installed:

```powershell
$py = "D:\2111\project\.venv\Scripts\python.exe"
& $py -m unittest discover -s "D:\2111\future_work\lrsc_operator_output_v3\prospective_p2\baseline_p2b" -p 'test_v3p2b.py' -v
& $py "D:\2111\future_work\lrsc_operator_output_v3\prospective_p2\baseline_p2b\v3p2b_benchmark.py" --root "D:\2111" --out "D:\2111\results\lrsc_operator_output_v3\p2_baselines"
```

The runner refuses an existing output folder. It saves `p2b_summary.json`, `p2b_cases.csv`, and 96 `.p2b` files. The wrapper creates the evidence SHA-256 manifest after successful completion.

## Scientific interpretation

This test measures whether *generic* sparse-Laplacian representation offers an encoded-byte advantage over direct output coding, separately for LRSC sparse-source, matched generic sparse-Laplacian, and LRSC rough-source families. A gain in both LRSC sparse and generic sparse families is **not** an LRSC-specific innovation. No generator-controlled side information is supplied to the encoder or decoder; the index file is used only by the benchmark for validation and grouping. The controls are synthetic and do not justify general compression superiority. We will only establish a distinct LRSC-specific candidate if a later pre-registered mechanism can beat these generic baselines fairly.
