# LRSC: finite spectral mathematics, generic support coding, and limits of sparse-curvature compression

Research record — 25 November 2026. Technical summary for independent review; not a peer-reviewed paper or a release authorization.

## Abstract

This research investigated whether a finite odd-ring spectral construction could lead to competitive numerical compression. The mathematical work and codec experiments have distinct scopes. The original mathematical work reports a rank theorem and a finite subset certificate K=11 for a specified benchmark (M=99, A=0.5, theta=0.08, relative complex L2 tolerance 0.001). That certificate is not a universal compression bound. In exploratory derived-operator-output experiments, generic enumerative support coding reduced previously selected 142-stream storage from 12,251 to 11,125 bytes (9.19%) without changing earlier reconstructed binary64 values; the gain persisted under common secondary compression. Matched LRSC-specific masks did not outperform generic controls. A later, separate raw-signal codec represented finite signals through endpoints and sparse second differences, with decoded signal-space error checks and a separately implemented wire decoder. Synthetic examples showed favorable affine and piecewise-linear regimes. Against stronger baselines on ten previously explored original numerical series (14,058 samples), however, adding curvature to an exhaustive selector saved no bytes under the primary joint relative-L2 and range-normalized maximum-error limit of 0.001. Under relative L2 alone it saved 50 bytes (0.35%) on one series. The evidence supports a reproducible generic format optimization and a bounded negative result for the tested raw-signal implementation, not LRSC-specific compression superiority or generalization. Further development of this hybrid is closed; a separate targeted telemetry evaluation is proposed, not authorized for acquisition.

## Contributions and evidence boundaries

| Phase | Recorded outcome | Scope |
|---|---|---|
| Mathematical research | Odd-ring spectral rank and fixed finite K=11 certificate | Separate mathematical artifact; see https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank for definitions and proof. This report does not re-prove it. |
| P2M | 12,251 B vs 16,524 B dense FP16+zlib, 25.86% reduction | Previously explored 99-value derived operator outputs; dense fallback part of selector |
| P4 | Sparse-preimage encoder did not invoke LRSC channel rank certificate | Attribution audit |
| P5–P6 | 96 synthetic development vectors; even-channel expressibility problem followed by failed size advantage when odd components included | Tested LRSC-specific constructions only |
| P7 | 4,126 B original index coding vs 3,536 B generic combinatorial coding; 3,599 B LRSC mask vs 3,601 B rotated control | 64 eligible synthetic vectors; generic support coding |
| P8 | 12,251 -> 11,125 B; 117 sparse streams repacked, 25 dense unchanged; reports of identical decoded values | Repacking prior lossy reconstructions, not lossless original measurements |
| P9 | P2M+container+Brotli-11 10,293 B vs P8+same container+Brotli-11 9,518 B | 775 B difference; local experiment, not raw-file compression |
| P10-M0/M1 | Reconstruction preflight and 192 fixed wire fixture matches across Windows/Ubuntu | M0 generated sinusoidal inputs had three unresolved hash differences; M1 fixed-input parity only |
| P10-M2a | 624 synthetic evaluations per platform, primary raw-signal size 50,624 B vs 100,464 B raw | Synthetic 13-series corpus |
| P10-M2b1/b2 | Strong spectral/shuffle/native comparators; 1,248 and 520 recorded evaluations respectively | Same synthetic corpus; ZFP 1.0.1, SZ3 3.3.2, FPZIP 1.3.0 |
| P10-M3a | Serialized strong selector 7,392 B without curvature, 6,960 B with it | 432 B, 5.84% incremental synthetic gain; exhaustive search and dependencies excluded |
| P10-M3b | 480 recorded cases across ten original measurement series | Three previously explored sources; not independent evaluation |

P10 is a new nonperiodic endpoint-conditioned sparse-curvature representation, not an application of the original odd-ring rank certificate. It must not be marketed as LRSC-specific novelty. Two of the four synthetic wins (affine and short-tail) also used zero curvature impulses. A simple piecewise-linear control is important for attributing any remaining effect.

## M3b result at joint tau=0.001

| Method | Serialized bytes |
|---|---:|
| Raw binary64 input (numeric values only) | 112,464 |
| Sparse curvature | 112,994 |
| Curvature + Zstd | 28,055 |
| Lossless Zstd | 27,599 |
| ZFP | 22,792 |
| DST + outer Zstd | 20,944 |
| Shuffled floating point + Zstd | 17,150 |
| SZ3 REL | 16,757 |
| Selector C (without curvature) | 15,883 |
| Selector D (with curvature) | 15,883 |

All 58 256-sample/short-tail blocks selected raw64 in the M2a joint-gate regime diagnostics; no tested curvature candidate passed in those blocks. All ten series tied in the matched C/D joint comparison. Under relative-L2-only, C=14,429 B and D=14,379 B, with the entire 50 B saving on adjusted CO2. This does not establish that the same relative-L2-only stream fails the joint gate without inspecting that stream's measured max error; it establishes that no marginal saving survived the joint-gate experiment. The selector is exhaustive over candidates, not an efficient learned or production selector. The report gives common-threshold comparisons, not exact equal-distortion or BD-rate results. Full CSV content, timestamps, and decoder software distribution are not represented by the numeric payload byte totals.

## Reproducibility and review limits

The included M3B_REPORT_LEVEL_REAUDIT.json documents a new independent report-level audit: 8 uploaded files match recorded lengths/hashes; 480 distinct case records match input and stream metadata and their listed gates; 58 block records and 20 ablation records were inspected. The 892-entry manifest was parsed; only the eight uploaded file bytes could be independently hashed here. The original local compressed payloads and M3b source files were not supplied for this replay. Earlier milestones are summarized from the recorded historical experiments, not independently re-executed by this document. Toolchain and source-specific claims are bounded to recorded versions/builds. No production throughput, peer review, mathematical novelty priority, or universal negative result follows.

Primary local evidence: P10_M3B_TECHNICAL_REPORT.md, P10_M3B_CASES.csv, P10_M3B_SUMMARY.json, P10_M3B_ABLATION.csv, P10_M3B_REGIME_BLOCKS.csv, P10_M3B_INPUT_MANIFEST.json, P10_M3B_ENVIRONMENT.json and P10_M3B_EVIDENCE_SHA256.txt. Earlier project records: LRSC_LOCAL_WORK_README_2026-11-24.md; LRSC_PROJECT_PROGRESS_TO_P9_2026-11-23.md; P10_M2B2_TECHNICAL_REPORT.md. Preserve source/version references and negative evidence when preparing a public submission. Do not include local usernames or sensitive paths in public reports unless necessary.

## Decision

Close development of the existing sparse-curvature hybrid, without changing its code or tuning it on M3b data. Retain generic support packing as a separate engineering result, and the spectral theorem as a separate mathematical result. A single bounded independent telemetry study may test the remaining domain hypothesis, using a frozen implementation and strong matched controls; it is not a guarantee of success. If the proposed independent study fails its predeclared continuation rule, close this compression branch rather than search for another favorable corpus. Publication readiness is subject to external technical review, proof/novelty review, dependency/licensing audit, and complete reproducibility evidence. No GitHub or OSF publication is authorized by this report.
