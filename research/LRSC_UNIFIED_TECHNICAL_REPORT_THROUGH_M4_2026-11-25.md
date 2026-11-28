# Finite spectral certificates, enumerative support packing, and an empirical limit of sparse-curvature numerical compression

**Unified technical research report — 25 November 2026**  
Status: completed experimental branch; technical report draft for external review. Not a peer-reviewed publication, formal preregistration, or claim of compression novelty.

## Abstract

This study investigated whether a finite odd-ring spectral construction could lead to competitive numerical compression. The mathematical and codec results have distinct scopes. The original mathematical research reports a spectral-rank theorem and a finite subset-selection certificate K=11 for a specified benchmark (M=99, A=0.5, theta=0.08, relative complex L2 tolerance 0.001). It is not a general-purpose compression bound. In derived-operator-output experiments, generic enumerative support coding reduced 142 previously selected streams from 12,251 to 11,125 bytes (9.19%) without changing their earlier reconstructed binary64 outputs. This gain persisted under common secondary compression, whereas the tested LRSC-specific mask did not beat its generic control. A separate endpoint-conditioned sparse-curvature codec reconstructed original numerical signals and was evaluated against established numerical codecs. Synthetic data showed favorable affine and piecewise-linear examples; historical weather, stock and CO2 data did not show incremental curvature savings under the primary joint error gate. A final bounded test on two previously unseen industrial telemetry sources comprised 176 objects, 661,312 original numerical values and 7,744 recorded evaluations, all passing their respective reconstruction gates. Under the predetermined joint relative-L2 and range-normalized maximum-error limit of 0.001, adding sparse curvature to an exhaustive selector saved zero bytes on either source, with zero strict wins. Both sources failed the predeclared continuation criteria. We therefore close development of the tested sparse-curvature hybrid. These findings establish a scoped generic format optimization and a reproducible empirical limitation of the tested implementation; they do not establish a universally inferior mathematical representation, nor LRSC-specific compression superiority.

## Research questions and claims

1. Does the original spectral result imply a practical compression advantage? The experiments do not establish that implication.
2. Can the existing sparse support representation be serialized more efficiently? Yes, in the previously explored derived-output experiments, through generic combinatorial support coding.
3. Does the later sparse-curvature raw-signal codec provide additional byte savings when competing against strong conventional alternatives? The synthetic evidence suggested a narrow opportunity. The two real-data stages rejected the continuation hypothesis within the tested design.

The mathematical theorem, generic packing technique and raw-signal codec must not be conflated. No independent priority or novelty review of the theorem is undertaken here.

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
| P10-M4 | 7,744 recorded cases on 176 objects from two newly acquired industrial sources; zero primary-gate marginal curvature savings | Predeclared bounded prospective evaluation, not a universal negative result |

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


## M4: bounded independent industrial telemetry experiment

### Design and data custody

The candidate was reviewed before acquisition, with fixed numerical coordinates, unchanged M3b codec/search implementations, matched control membership, and explicit continuation thresholds. The user's 25 November 2026 attestation states that neither industrial dataset had previously been downloaded, inspected or used by the user. Available historical provenance was reported consistent with that statement. This supports a previously unseen-source evaluation relative to the documented research, not a proof that no unrecorded exposure ever occurred.

The acquired sources and citations are:

- UCI 791, MetroPT-3 Dataset, Davari, Veloso, Ribeiro and Gama (2021), DOI https://doi.org/10.24432/C5VW3R. CC BY 4.0 as recorded in the source receipt. Archive SHA-256 `aab991a970e58210de853bb8078ce0e63abb4d9412fdc5c79792dae3d8e1721a`.
- UCI 447, Condition Monitoring of Hydraulic Systems, Helwig, Pignanelli and Schütze (2015), DOI https://doi.org/10.24432/C5CW21. CC BY 4.0 as recorded in the source receipt. Archive SHA-256 `24128aad2ee45eea7e6b63ebbd9992cdf25d0483a2cebefbfc13bc69079af1f2`.

| Source | Selected objects | Samples | Raw numerical binary64 bytes |
|---|---:|---:|---:|
| MetroPT-3 | 112 | 458,752 | 3,670,016 |
| Hydraulic | 64 | 202,560 | 1,620,480 |
| Total | 176 | 661,312 | 5,290,496 |

MetroPT selects 16 fixed 4,096-row intervals per each of seven channels. Hydraulic selects 16 fixed cycles per each of PS1, EPS1, FS1 and TS1, retaining the native cycle lengths of 6,000, 6,000, 600 and 60 respectively. Samples are parsed in file order into finite binary64 numerical values; no normalization, imputation, resampling or cross-channel concatenation is part of the tested input representation. MetroPT's empty first header token is preserved in the schema contract. No sampling-rate inference is made given conflicting catalog statements. The numerical values alone constitute the compression target; reconstructing full original CSV files, timestamps, labels and decimal spellings is not claimed. Objects within a source are dependent observations, not independent experiments.

### Representation and error metrics

P10 stores endpoints a and b and sparse interior second differences d_i = x_(i-1) - 2x_i + x_(i+1). For a length-n block, set t_i = a + (b-a)i/(n-1). The interior residual satisfies the Dirichlet tridiagonal system A r = -d, with A having diagonal 2 and adjacent entries -1. Hence x = t + r; equivalently r is obtained by a double integration with endpoint adjustment. The actual decoder uses a specified ordered O(n) reconstruction rather than dense inversion. Quantization, support positions, headers, scale parameters where applicable, and raw64 fallback are charged in the encoded format. An OMP-based search fits signal-space error rather than merely operator residual. This representation is distinct from the original odd-ring theorem and from the P2C sparse preimage of a derived output.

For original signal x and decoded signal xhat, primary acceptance requires both relative L2 = ||xhat-x||2/||x||2 and range-normalized maximum error = ||xhat-x||infinity/(max(x)-min(x)) to be at most 0.001, using the pinned implementation's zero-denominator conventions. Secondary acceptance requires relative L2 alone to be at most 0.001. MAE and absolute maximum error are also recorded. These are common error-cap comparisons, not interpolated exactly matched achieved distortion curves or BD-rate measurements.

### Comparators and selection

The 20 direct methods consist of 16 classical representations (affine, constant/near-constant, piecewise linear, DCT, DST, sparse curvature, shuffled dense quantization, and lossless Zstd, each with/without its outer Zstd variant) and four native methods: ZFP fixed accuracy (1.0.1), SZ3 ABS and REL (3.3.2), and FPZIP lossless (1.3.0). Native methods operate on whole selected objects. Classical methods use their existing 256-value block behavior and natural tails. Complete inner serialized stream sizes are charged, including native framing. C* selects the shortest valid full stream among 18 non-curvature choices; D* adds the two curvature choices. Both pay the same 13-byte selector envelope. Ties are resolved by the pinned mode-ID and payload-hash order. These are exhaustive selection opportunities, not practical learned or real-time selectors. Distribution of decoder libraries and software, source metadata and full-file reconstruction are outside the numeric-stream byte totals.

The fixed plan requires 176 objects x 2 criteria x 20 direct methods = 7,040 direct records, plus 704 selector records. Continuation requires, on each source separately, at least 5% savings of D* relative to C* and at least 25% strict object wins under the primary joint gate. All required reconstruction checks must pass. These author-selected practical thresholds are not significance tests. A failure closes this implementation branch without data substitution or secondary-only rescue.

### Results

| Criterion | Source | Best direct method | Direct bytes | C* bytes | D* bytes | Strict D* wins |
|---|---|---|---:|---:|---:|---:|
| Joint | MetroPT | SZ3 REL | 370,578 | 297,154 | 297,154 | 0/112 |
| Joint | Hydraulic | SZ3 ABS | 79,583 | 74,318 | 74,318 | 0/64 |
| Relative L2 only | MetroPT | Piecewise linear + outer Zstd | 233,554 | 186,299 | 186,299 | 0/112 |
| Relative L2 only | Hydraulic | Piecewise linear + outer Zstd | 33,790 | 29,094 | 29,067 | 5/64 |

The primary matched effect is exactly zero bytes on every object. Neither source meets either continuation threshold (28 and 16 strict wins respectively required). Under the secondary gate, hydraulic savings are 27 bytes, 0.0928% of C*, localized to five temperature-channel objects. MetroPT is unchanged. The secondary result fails the proposed primary criterion and the performance thresholds. The five winning temperature reconstructions have normalized maximum errors between approximately 0.1506 and 0.1854 (150–185 times the primary bound). This is a concrete example of why average relative error alone is inadequate when local error matters.

The tested conventional piecewise-linear + outer Zstd implementation produces the smallest aggregate direct streams on both sources under relative-L2-only. This is a useful measured baseline observation, not a new curvature-specific algorithm or an exact matched-distortion superiority claim. Under the stricter joint gate, SZ3 wins the direct-method totals on both sources. The best direct codec need not win every object. The exhaustive selectors improve the aggregate sizes by combining conventional alternatives; curvature makes no incremental primary contribution.

### Execution and independent evidence audit

The successful execution receipt records PASS_COMPLETE and a 2 GiB Windows Job Object with 171,700,224-byte peak job memory; WSL used a 1 GiB memory cgroup with zero swap and a 64-task maximum, with no measured WSL peak reported. The first real run failed due to Windows path length and was preserved separately. The successful rerun shortened the output path without changing the approved scientific algorithms, data, coordinates, criteria or thresholds. The historical holdouts were reported untouched. No cloud resources were required. The overall P10 research remains development-only and is not a registered confirmatory study, even though the M4 sampling and implementation were bound to an approved candidate before data acquisition.

The report-level audit performed for this closure independently hashes all nine uploaded manifest-covered files and the evidence manifest. It checks 7,744 CSV rows against their recorded error caps and manifest stream SHA-256/size references. All 352 object/criterion groups contain 20 distinct candidate methods; all 704 C*/D* choices and envelope sizes match the specified minimum-and-tie calculation. Aggregate results and strict-win counts were recalculated from the uploaded tables. This is independent verification of the supplied records, not a replay of the full benchmark. The raw archives, runtime binaries and compressed/decoded payload bytes from the real run were not supplied to this audit. Codex reports local verification of all 18,295 persistent files and 22 archive members; that complete local verification is not independently repeated here.

## Reproducibility and evidence index

The main M4 evidence is retained in the local research workspace, with the completed run and failed staging preserved separately. Primary files:

- `P10_M4_TECHNICAL_REPORT.md`, `P10_M4_CASES.csv`, `P10_M4_SUMMARY.json`.
- `P10_M4_MATCHED_ABLATION.csv`, `P10_M4_RANKINGS_PER_SOURCE_CHANNEL.csv`, `P10_M4_RECONSTRUCTION_ERROR_MEASUREMENTS.csv`.
- `P10_M4_SOURCE_RECEIPT.json`, `P10_M4_EXECUTION_RECEIPT.json`, `P10_M4_ENVIRONMENT.json`, `P10_M4_EVIDENCE_SHA256.txt`.
- Approved candidate manifest SHA-256: `c70476a7549b49215eaf3799ba25cbcae49cb366b716398807c82acd0166643d`.
- Approved candidate ZIP SHA-256: `c7fcc72cfa2874a8f29393dcffdefe5a955722d4d209caa115202a23a8859819`.
- Real evaluation evidence manifest SHA-256: `36cf0082a88a4b31ecc64c61bb889f1e624809a87371bfb09d447abf6d165092`.

Earlier experiments and source attribution are documented in `LRSC_LOCAL_WORK_README_2026-11-24.md`, `LRSC_PROJECT_PROGRESS_TO_P9_2026-11-23.md`, the P10 protocol drafts and M0–M3b evidence. The original spectral research is separately documented at https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank. Earlier milestones are summarized from their historical records and not independently re-executed for this report.

## Limitations and research closure

The evidence supports a negative result for this implementation, fixed comparator set, object plan and primary error criterion. It does not prove that every sparse-curvature algorithm, industrial signal or possible application of the original theorem must fail. The 176 objects come from two physical systems, not 176 independent source systems. The study does not establish throughput superiority, generalization across other domains, formal statistical significance, independent mathematical novelty, a universal lower bound or competitive lossless raw-file compression. The positive generic packing result remains an optimization of prior lossy derived-output streams, not a theorem-specific breakthrough. External scientific review and full artifact/licensing review remain necessary before publication.

**Final decision: close the tested P10 sparse-curvature hybrid branch.** Preserve the unfavorable results and all original evidence. Do not tune against consumed M4 samples, change continuation rules, seek replacement datasets to rescue this branch, or imply that the LRSC theorem itself was disproved. Retain the generic support-packing implementation and numerical verification harness as independent reusable engineering artifacts. A materially different research mechanism may be pursued under a new protocol, with its own explicit attribution, strong baselines and separate acquisition approval. No new data acquisition, cloud provisioning, GitHub modification or publication is authorized by this report.

A worthwhile next research direction is to identify a direct computational application of the original finite spectral certificate, or a verification problem where deterministic numerical checking has a distinct measurable benefit. These are proposed directions, not new experimental results.
