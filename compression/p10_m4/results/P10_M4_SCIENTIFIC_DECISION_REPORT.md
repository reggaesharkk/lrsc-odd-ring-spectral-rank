# P10-M4 real-data evaluation: scientific decision

## Decision

**FAIL — the sparse-curvature continuation hypothesis does not meet the predeclared primary criteria.**
The run is complete and all method/object/criterion case rows passed the specified reconstruction gate. This is a negative result for the frozen continuation rule, not evidence of codec execution failure.

At `τ=0.001` under the primary joint relative-L2 and range-normalized maximum-error criterion:

| Source | C* bytes | D* bytes | Incremental savings | Strict D* wins | Required strict wins | Outcome |
|---|---:|---:|---:|---:|---:|---|
| uci_791 | 297,154 | 297,154 | 0.000% | 0/112 | 28 | FAIL |
| uci_447 | 74,318 | 74,318 | 0.000% | 0/64 | 16 | FAIL |

Both sources fail the 5% aggregate savings requirement and the 25% strict-win requirement. MetroPT: 0/112 strict wins. Hydraulic: 0/64 strict wins.
The secondary relative-L2-only result does not rescue the hypothesis: MetroPT remains tied (186,299 bytes for C* and D*); hydraulic changes from 29,094 to 29,067 bytes (0.0928% savings) with 5/64 wins, below both continuation thresholds.

## Lowest aggregate direct-method byte totals

Rankings below sum complete serialized bytes over each source's fixed object set. They are per-source algorithm comparisons; no mean compression ratio or cross-source pooling is used.

| Gate | Source | Lowest direct method(s) | Bytes | Next direct methods |
|---|---|---|---:|---|
| joint_relL2_and_range_normalized_Linf | uci_791 | sz3_rel | 370,578 | sz3_abs (370,781), piecewise_linear_outer_zstd (396,924), dense_shuffle_zstd (431,520), dense_shuffle_zstd_outer_zstd (435,035) |
| joint_relL2_and_range_normalized_Linf | uci_447 | sz3_abs | 79,583 | sz3_rel (79,596), dct_outer_zstd (160,982), dst_outer_zstd (162,722), piecewise_linear_outer_zstd (176,787) |
| relL2_only | uci_791 | piecewise_linear_outer_zstd | 233,554 | sz3_abs (248,563), sz3_rel (248,570), dense_shuffle_zstd (291,442), dense_shuffle_zstd_outer_zstd (295,026) |
| relL2_only | uci_447 | piecewise_linear_outer_zstd | 33,790 | sz3_abs (37,423), sz3_rel (37,435), piecewise_linear (40,593), dct_outer_zstd (44,988) |

The full 22-row method rankings for every source/channel/gate are in `P10_M4_RANKINGS_PER_SOURCE_CHANNEL.csv`. `C*` and `D*` are exhaustive selector rows and appear alongside direct methods; they are not deployable predictors.

## Work executed and custody

- Source-independence attestation dated November 25, 2026 is included as `P10_M4_SOURCE_INDEPENDENCE_ATTESTATION.md` (SHA-256 `e4ea1708e3eeb65e11435c743423551038f44b8ada32c982a23ca62a0d0766d0`); the copied approved file inventory is `P10_M4_APPROVED_CANDIDATE_SHA256.txt`.
- Authorized candidate manifest: `c70476a7549b49215eaf3799ba25cbcae49cb366b716398807c82acd0166643d`; approved review ZIP SHA-256: `c7fcc72cfa2874a8f29393dcffdefe5a955722d4d209caa115202a23a8859819`.
- UCI 791 archive: 218,381,995 bytes; SHA-256 `aab991a970e58210de853bb8078ce0e63abb4d9412fdc5c79792dae3d8e1721a`; license CC BY 4.0; citation Davari, N., Veloso, B., Ribeiro, R., & Gama, J. (2021). MetroPT-3 Dataset [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5VW3R.
- UCI 447 archive: 76,601,704 bytes; SHA-256 `24128aad2ee45eea7e6b63ebbd9992cdf25d0483a2cebefbfc13bc69079af1f2`; license CC BY 4.0; citation Helwig, N., Pignanelli, E., & Schtze, A. (2015). Condition monitoring of hydraulic systems [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CW21.
- Source schemas: `PASS_SOURCE_STRUCTURE_MATCHES_REVIEWED_PARSER_CONTRACT`. MetroPT literal full header (first token intentionally empty) and 1,516,948 rows are pinned in the source receipt; all 17 hydraulic channel matrices contain 2,205 rows and sum to 43,680 values per cycle. Only the four approved hydraulic channels and seven approved MetroPT channels were parsed for selected coordinates.
- Fixed plan: 176 objects; 661,312 binary64 values; 20 unchanged direct methods; both gates; 7,040 direct rows; 704 C*/D* rows; 7,744 total; every row status `PASS`.
- Native ZFP fixed-accuracy, SZ3 ABS, SZ3 REL and FPZIP lossless candidates ran using the already pinned WSL implementations. Native series were encoded as full selected objects, without M2a 256-sample blocking. Selector streams and candidate reconstructions were independently decoded and checked.
- OS caps: Windows Job Object 2,147,483,648 bytes (successful-run peak from the Job receipt); WSL cgroup 1,073,741,824 bytes, swap disabled, task maximum 64. Runtime pins were freshly checked immediately before codecs. Detailed receipts and logs are retained.
- No historical reserved holdout, additional dataset, UCI source, GitHub repository, or cloud resource was accessed or changed. P10 remains development-only and not frozen.

## First-run operational failure and correction

The first actual run stopped when a 260-character Windows stream path exceeded the legacy path-length boundary. Its partial staging directory and Job/log evidence are retained and excluded from all result calculations. The second run used the same approved harness, source data, coordinates, methods, criteria, and parameters, with its output parent shortened by one path segment. It completed and passed the 7,744-row gate. No codec or scientific decision rule was changed.

## Interpretation and next experiment

Sparse curvature supplied no incremental primary-criterion savings on either approved industrial source. Its matched selector contribution was zero on every primary object. Under the secondary-only gate there were five small hydraulic TS1 wins, but aggregate savings were only 27 bytes out of 29,094 and the predetermined primary criteria remain failed. Preserve this negative result and close this sparse-curvature continuation branch on these inputs; do not retune against these same samples.

Recommended next experiment: independently review this evidence and, only if a new source class is justified, propose a new development protocol and separately authorize a previously unseen dataset. Keep the current M4 sources as consumed development evidence and do not reuse them for a confirmatory claim.

## Files

- `P10_M4_CASES.csv`: complete 7,744-row case table, complete-byte accounting, errors, timings, stream hashes and stream paths.
- `P10_M4_SUMMARY.json`: exact harness summary, including source/channel totals and re-decode counts.
- `P10_M4_MATCHED_ABLATION.csv`: all 352 paired C*/D* object/gate comparisons (704 individual selector evaluations).
- `P10_M4_RECONSTRUCTION_ERROR_MEASUREMENTS.csv`: reconstruction metrics for every direct and selector row.
- `P10_M4_RANKINGS_PER_SOURCE_CHANNEL.csv`, `P10_M4_RUNTIME_SUMMARY.csv`, and `P10_M4_METHOD_WINNERS.json`: aggregate rankings and runtimes.
- `P10_M4_SOURCE_RECEIPT.json`, `P10_M4_EVALUATION_RECEIPT.json`, acquisition/schema reports, runtime verification, execution receipts, complete streams, and decoder logs are included in the workspace evidence manifest.
