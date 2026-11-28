# P10-M2b2 technical report

Status: offline synthetic development evidence only. P10 is not preregistered or frozen. No LRSC-specific novelty or world-class performance claim is made.

## Scope and fixed inputs

The benchmark uses the exact 13 little-endian binary64 fixtures from the verified M2a archive. Each codec receives one complete series, including the 258-sample tail fixture. No 256-sample external-codec blocking is used. M2a and M2b1 archives and internal manifests are checked before execution.

## Methods and accounting

Methods: ZFP fixed-accuracy, SZ3 ABS, SZ3 REL, and FPZIP lossless. Every lossy candidate is decoded by a separate native CLI invocation. Native parameters are selected by a deterministic bounded geometric bracket and bisection based on measured decoded reconstruction errors; codec parameter names are never treated as equivalent to the requested relative-L2 thresholds. Each final saved frame is parsed, CRC-checked, independently decoded again, and gated using relative L2 and range-normalized maximum error.

The serialized output adds a 40-byte metadata header and 4-byte payload CRC to each native stream. Bits/sample use the complete framed output. Decoder runtime distribution costs are reported in the environment JSON separately from stream sizes. Timings include native CLI process launch and file I/O; parameter search time is reported separately.

## Results

Executed 500 of 520 planned method × series × threshold × criterion cases. The full results and failures are in `P10_M2B2_CASES.csv`; verified saved-stream decode records are in `P10_M2B2_STREAM_VERIFICATION.json`.

| Threshold | Criterion | Aggregate winner | Winner bytes |
|---:|---|---|---:|
| 0.1 | relL2_only | zfp_fixed_accuracy | 7236 |
| 0.1 | joint_relL2_and_range_normalized_Linf | zfp_fixed_accuracy | 9900 |
| 0.01 | relL2_only | zfp_fixed_accuracy | 10420 |
| 0.01 | joint_relL2_and_range_normalized_Linf | zfp_fixed_accuracy | 13396 |
| 0.001 | relL2_only | zfp_fixed_accuracy | 13724 |
| 0.001 | joint_relL2_and_range_normalized_Linf | zfp_fixed_accuracy | 16612 |
| 0.0001 | relL2_only | zfp_fixed_accuracy | 16524 |
| 0.0001 | joint_relL2_and_range_normalized_Linf | zfp_fixed_accuracy | 19788 |
| 1e-05 | relL2_only | zfp_fixed_accuracy | 19380 |
| 1e-05 | joint_relL2_and_range_normalized_Linf | zfp_fixed_accuracy | 22820 |

## Frozen M2a comparison

The Windows and Ubuntu M2a evidence folders were copied byte-for-byte into `references/historical_m2a/`; both manifests verify. The platform CSVs are preserved separately and differ as originally supplied, while the primary totals agree.

| Platform evidence | Sparse curvature | Affine-only | Raw64 wire | Raw input |
|---|---:|---:|---:|---:|
| windows | 50624 | 70486 | 101086 | 100464 |
| ubuntu | 50624 | 70486 | 101086 | 100464 |

## Frozen M2b1 comparison

The archived M2b1 case CSV is used as-is. Its aggregate bytes are included in `P10_M2B2_SUMMARY.json`; that evidence is not recomputed or altered. M2b1 tested curvature, DST/DCT, shuffled Zstandard/Blosc2 and lossless Zstandard. It did not test ZFP or SZ3.

| Threshold | Criterion | Frozen M2b1 smallest aggregate stream | Bytes |
|---:|---|---|---:|
| 0.1 | relL2_only | dct_outer_zstd | 4201 |
| 0.1 | joint_relL2_and_range_normalized_Linf | dct_outer_zstd | 4567 |
| 0.01 | relL2_only | dst_outer_zstd | 6579 |
| 0.01 | joint_relL2_and_range_normalized_Linf | dst_outer_zstd | 7509 |
| 0.001 | relL2_only | dst_outer_zstd | 9334 |
| 0.001 | joint_relL2_and_range_normalized_Linf | dst_outer_zstd | 10183 |
| 0.0001 | relL2_only | dst_outer_zstd | 11883 |
| 0.0001 | joint_relL2_and_range_normalized_Linf | dst_outer_zstd | 14955 |
| 1e-05 | relL2_only | dst_outer_zstd | 14793 |
| 1e-05 | joint_relL2_and_range_normalized_Linf | dst_outer_zstd | 17966 |

## Environment and reproducibility

Exact source commits, compiler/build settings, binary SHA-256 hashes, runtime dependency sizes, and OS/Python/NumPy versions are in `P10_M2B2_ENVIRONMENT.json` and `P10_M2B2_NATIVE_BUILD.json`. Benchmark commands and stderr logs are preserved under `native_logs/`. Native source checkouts and build directories are kept under this workspace.

## Limitations and next step

These small synthetic signals are previously explored development inputs. The aggregate is specific to this corpus; it does not establish external performance. No historical final holdout was accessed, no prospective datasets were downloaded, no UCI acquisition occurred, and P10 remains development-only. Preserve any failed rows as negative evidence. A next experiment should use a preregistered, independently sourced and legally cleared dataset only after separate authorization and protocol freeze; first retain this native comparison as exploratory and audit exact decoder compatibility and rate/quality curves.
