# Historical development results outside the 50-comparison grid

This note indexes additional results found in the local Windows, Downloads and Ubuntu WSL research archive. They are historical results, not new executions from the synchronization work. The established [50-comparison grid](synthetic/wins.csv) and its four highlighted signal examples remain unchanged.

Every result below is development-only. Synthetic or mock results do not establish performance on naturally observed signals. Real-series-derived operator outputs are distinct from the original measurements. Generic sparse coding is not LRSC-specific. These records are preserved alongside the counter-results in which conventional methods or dense representations win.

## Generic operator-output development

| Stage | Recorded result | Scope and limit |
| --- | --- | --- |
| P2B | Across 96 development cases at relative-L2 tolerance 0.001, the generic sparse periodic-Laplacian representation totaled 11,038 bytes versus 13,785 bytes for the best tested non-preimage choices, a 2,747-byte (19.93%) reduction. | Generic representation, not LRSC-specific. No final or holdout cases were evaluated. [Summary](research_history/results/lrsc_operator_output_v3/p2_baselines/p2b_summary.json) · [Case table](research_history/results/lrsc_operator_output_v3/p2_baselines/p2b_cases.csv) |
| P2C | On the same 96-case development set, totals were 11,038 bytes for the P2B baseline, 10,910 bytes for the best P2C mode without run coding, and 10,681 bytes with it. Run coding contributed 229 additional bytes saved; the total decrease from baseline was 357 bytes (3.23%). | Development pilot; no final or holdout cases. [Summary](research_history/results/lrsc_operator_output_v3/p2_candidate/p2c_summary.json) |
| P2F | For 142 operator outputs derived from three previously acquired public series, reported totals were 16,220 direct bytes, 12,408 after P2B selection, and 12,169 after P2C selection. The maximum recorded relative error was below 0.001. | Original measurements were not compressed. The candidate was not frozen; per-window selection over variants is optimistic; series windows are dependent. [Summary](research_history/future_work/lrsc_operator_output_v3/p10_m3b_real_regime/references/p2f_audit/p2f_summary.json) |
| P2Q | The synthetic comparator-development summary reports 11,262 bytes for P2M versus 14,225 for dense FP16 plus zlib, 2,963 bytes (20.83%) lower at the stated 0.001 error gate. | 96 historical development windows; the preregistration was not frozen. This is a development comparator, not prospective evidence. [Summary](research_history/results/lrsc_operator_output_v3/p2q_comparator_development/p2q_summary.json) · [Protocol](research_history/future_work/lrsc_operator_output_v3/comparator_p2q/P2Q_PROTOCOL.md) |
| P2S | The synthetic mock-runner preflight reports 11,802 bytes for P2M versus 17,686 for dense FP16 plus zlib, a 5,884-byte (33.27%) difference. | Interface fixture only; not a new-data rate-distortion evaluation. [Runner contract](research_history/future_work/lrsc_operator_output_v3/synthetic_p2s/P2S_SYNTHETIC_RUNNER_CONTRACT.json) |

## Ubuntu integration and native scientific codecs

P2AC I1-R2 recorded 2,893 bytes versus 3,462 bytes for dense FP16 plus zlib on the injected integration fixture, a 569-byte difference with selector overhead excluded. P5 and P6 tied their controls. These are integration and mock/development records, not evidence of general source compression. The Linux implementations, result tables and verification records are indexed in [`wsl-p2ac/README.md`](wsl-p2ac/README.md).

P10-M2b2 tested ZFP fixed accuracy, SZ3 ABS, SZ3 REL and lossless FPZIP on 13 synthetic binary64 signals. All 520 successful records used independent decoding. The least-total-byte native baseline at each threshold was:

| Threshold | Relative-L2-only winner | Joint relative L2 and range-normalized maximum winner |
| ---: | --- | --- |
| 0.1 | SZ3 REL · 3,517 B | SZ3 REL · 3,686 B |
| 0.01 | SZ3 REL · 6,135 B | SZ3 REL · 6,782 B |
| 0.001 | ZFP fixed accuracy · 13,724 B | SZ3 REL · 16,214 B |
| 0.0001 | ZFP fixed accuracy · 16,524 B | ZFP fixed accuracy · 19,788 B |
| 0.00001 | ZFP fixed accuracy · 19,380 B | ZFP fixed accuracy · 22,820 B |

These totals are from the 13-signal synthetic development set and include the documented framing. They do not show that a native codec wins on other signals. The [full summary](research_history/future_work/lrsc_operator_output_v3/p10_m2b2/P10_M2B2_SUMMARY.json) retains all native totals and the frozen M2a/M2b1 comparisons. M2b1 found that DST/DCT and shuffled Zstandard beat sparse curvature in aggregate; M2b2 does not revise those earlier results.

## Preserve the counter-results

The existing experiment table in [`README.md`](README.md) retains M2a/M2b1, M3a/M3b and M4. In particular, the M3b and M4 primary real-series tests found no incremental sparse-curvature savings under their specified joint error gates. The development results above do not overturn that conclusion. P10 remains development work; its protocol was not preregistered or frozen.
