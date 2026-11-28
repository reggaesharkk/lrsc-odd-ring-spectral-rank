<div align="center">

# LRSC · Certified Spectral Reduction

**Odd-ring spectral mathematics · exact subset optimization · numerical reconstruction · compression research**

[![Frozen mathematical archive](https://img.shields.io/badge/OSF-frozen%20theorem-255B91)](https://doi.org/10.17605/OSF.IO/NM5BW)
[![Joint certificate](https://img.shields.io/badge/Joint%20minimum-25%20of%2050-087E8B)](research/LRSC_S2_Research_Package/)
[![Independent exclusion](https://img.shields.io/badge/Exact%20coverage-499.745%20trillion-255B91)](research/LRSC_S2_Independent_Audit/)
[![Compression research](https://img.shields.io/badge/Benchmark%20wins-50%20configurations-087E8B)](compression/synthetic/wins.csv)

[Mathematics](#mathematical-certificates) · [Compression wins](#verified-compression-wins) · [Milestones](#research-milestones) · [Recovery and joint approximation](#recovery-and-joint-approximation) · [Reproduce](#reproduction) · [Research archive](#research-archive-and-next-steps)

</div>

LRSC studies the information retained by Fourier channels after masking and applying a local redistribution stencil on an odd ring. I developed this mathematical research alongside numerical compression experiments, exact interval certification, and independent Windows/Ubuntu verification. The archive preserves the successful results **and** the limitations discovered during development.

## Research at a glance

| Mathematical achievement | Engineering and experimental achievement |
|---|---|
| **41** exact channel-space dimensions at the specified benchmark | **67.55%** fewer bytes than the tested SZ3 ABS alternative on a piecewise-linear synthetic signal |
| **11** minimum channels for the output-only error gate | **50** winning synthetic signal/gate/tolerance comparisons |
| **25** minimum channels for the simultaneous field/output error gate | **9.19%** smaller archived derived-output streams, preserving earlier decoded values |
| **499,744,650,202,436** subsets accounted for by exact exclusion; **10,733,652** nodes visited | **661,312** industrial numerical samples; **7,744** evaluation records; no incremental primary curvature savings |

These quantities describe distinct, scoped experiments and certificates. They are not a universal compression ratio, a claim of industrial superiority, or an infinite-dimensional theorem.

## Mathematical certificates

Three quantities answer different questions on the fixed benchmark with $M=99$, $k_{\\rm idx}=49$, $A=1/2$ and $\\theta=0.08$.

| Question | Certified value | Evidence |
|---|---:|---|
| Dimension spanned by the post-stencil channels | 41 active reflection orbits | [Frozen rank theorem](odd-ring-rank-theorem/v1.2/) · [Archival DOI](https://doi.org/10.17605/OSF.IO/NM5BW) |
| Fewest channels approximating stencil output to relative L2 error 0.001 | 11 | [Finite certificate](finite-benchmark/k001-certificate/) |
| Fewest channels approximating both the masked field and output to the same tolerance | 25 of 50 | [S2 certificate](research/LRSC_S2_Research_Package/) · [Independent exclusion](research/LRSC_S2_Independent_Audit/) |

```mermaid
flowchart LR
  J[Selected Fourier channels J] --> W[Masked field approximation]
  W --> E[Post-stencil approximation]
  W --> F[Field error gate]
  E --> G[Output error gate]
  F --> S2[Joint S2 certificate]
  G --> S2
```

[Historical experiment directory](compression/README.md) · [Original mathematical archives](OSF_LINKS.md) · [P10-M4 code and reviewed result tables](compression/p10_m4/README.md) · [Ubuntu P2AC and P0–P8 records](compression/wsl-p2ac/README.md)

## Verified Compression Wins

At joint relative L2 and range-normalized maximum error ≤ 0.001, four synthetic signals used fewer complete bytes than the smallest passing conventional representation in the recorded comparison. The bars show competing bytes (light) and codec bytes (dark) on the same scale.

| Synthetic signal | Samples | Smallest competitor | Competitor → codec bytes | Saving | Measured relative L2 / normalized maximum |
|---|---:|---|---:|---:|---|
| Affine | 1,025 | DST + outer Zstandard | 164 → 89 | 45.73% | 0 / 0 |
| Piecewise linear | 1,025 | SZ3 ABS | 302 → 98 | 67.55% | 0.00003569 / 0.00005077 |
| Near-zero blocks | 1,025 | DST + outer Zstandard | 286 → 251 | 12.24% | 0.00029257 / 0.00050957 |
| Short tail | 258 | DST | 104 → 58 | 44.23% | 0 / 0 |

![Complete stream byte comparison](compression/wins.svg)

The affine and short-tail streams encoded zero curvature blocks. The architecture can select anchors and raw tails as well as curvature impulses. The [50 winning signal/gate/tolerance comparisons](compression/synthetic/wins.csv) include baseline errors, both size ratios, header, descriptor, CRC, anchors, coefficients and raw bytes. Recalculate them with `python compression/synthetic/compare.py` from the [M2a](compression/synthetic/P10_M2A_CASES.csv), [spectral and shuffle](compression/synthetic/P10_M2B1_CASES.csv) and [native](compression/synthetic/native.csv) records. To regenerate M2a with NumPy installed, run `python compression/p10_m2a/run_m2a.py --output fresh-m2a` using a new output directory.

The separate [historical development results](compression/HISTORICAL_DEVELOPMENT_WINS.md) collect additional P2B/P2C, P2F, P2Q/P2S, Ubuntu P2AC, and P10-M2b2 native-codec outcomes outside that grid. They are clearly marked as synthetic, fixture-only, or real-series-derived development results. This archive does not change the 50 comparisons or the negative M3b/M4 conclusions. [Reviewed research-history files](compression/research_history/README.md) and [Ubuntu cross-platform evidence](compression/wsl-p2ac/README.md) preserve the corresponding source and provenance.

## Research milestones

| Historical experiment | Accounting unit and outcome |
|---|---|
| [P2AC I1-R2 / P5–P6](compression/wsl-p2ac/README.md) | Injected-fixture integration saved 569 bytes against dense FP16 plus zlib with selection overhead excluded. P5 and P6 masked-policy experiments tied their controls. |
| [P2M](compression/LOCAL_VALIDATION.json) | 142 derived operator outputs, 16,524 → 12,251 bytes (25.86%). The reconstruction target was the derived output. |
| [P7](compression/P7_SCIENTIFIC_DECISION.md) | Generic support coding, 4,126 → 3,536 bytes (14.30%). The fixed LRSC mask cost 63 more bytes than generic coding. The rotated mask also captured a share near its coverage. |
| [P8](compression/P8_RESEARCH_DECISION.md) | Repacking 117 sparse and 25 dense streams, 12,251 → 11,125 bytes (9.19%) with unchanged reconstructed binary64 values. |
| [P9](compression/P9_SECONDARY_COMPRESSION_SUMMARY_AS_TEXT.txt) | After framing and Brotli, 10,293 → 9,518 bytes (7.53%). |
| [M2a](compression/p10_m2a/README.md) | Across 13 synthetic series, 100,464 raw bytes → 50,624 at the primary gate (49.61%). |
| [M3a](compression/P10_M3A_CASES.csv) | The matched synthetic selector improved from 7,392 to 6,960 bytes (5.84%). |
| [M3b](compression/P10_M3B_SUMMARY.json) | Ten historical measurement series. Zero primary incremental savings and 50 bytes saved under relative L2 alone. |
| [M4](compression/P10_M4_SCIENTIFIC_DECISION.json) | Both primary selectors used 371,472 bytes across 176 industrial objects. Hydraulic relative-L2-only savings were 27 bytes. The tested curvature branch closed. |

## Recovery and joint approximation

[S1](research/LRSC_S1_Masked_Field_Recovery/) gives an inverse for the known mask with an inactive anchor. For longest active run $L$, the sharp active-output infinity-norm amplification is $\lfloor(L+1)^2/4\rfloor$. At the benchmark it equals 1,681. The published eleven-channel witness gives relative output error 0.00096237 and field error 0.05163109. A small output residual can therefore coexist with a substantial field residual.

[S2](research/LRSC_S2_Research_Package/LRSC_S2_RESEARCH_REPORT.md) retains channels 0–16 and 42–49. The field error is enclosed in [0.000998203625614, 0.000998203625615] and the output error in [0.000909025075580, 0.000909025075581]. The alternate integer traversal excluded all 499,744,650,202,436 subsets of sizes 0–24 in 10,733,652 visited nodes. Positive amplitude rescales both targets and channels equally throughout the [certified same-mask region](finite-benchmark/AMPLITUDE_REGION.md). For the S2 benchmark, the certified mask cell includes $0.284825373294024500 \\le \\theta/A^2 < 0.353387229492707745$, with $A>0$. This extension does not establish the joint minimum in different mask cells. Channel count measures support size. Storage cost also depends on indices, coefficients and framing.

## Reproduction

Use a scratch copy for scripts that regenerate artifacts. Run the S1 package's `python s1_verify.py`. In the S2 package run `bash reproduce.sh` under Linux or WSL with Python 3 and a C++17 compiler. Follow the [alternate audit instructions](research/LRSC_S2_Independent_Audit/README.md) to independently regenerate the integer boxes, run the lexicographic traversal and compare its transcript. [Fresh Windows and WSL records](research/verification/) include the S1, theorem companion, output-certificate transcript checks, parameter-cell check, S2 tests and independent search.

## Research archive and next steps

| Start here | Contents |
|---|---|
| [Frozen theorem and supplements](odd-ring-rank-theorem/) | Original theorem, clarification, errata and replication |
| [Finite certificates](finite-benchmark/) | Exact output-only minima and parameter-cell evidence |
| [S1 recovery](research/LRSC_S1_Masked_Field_Recovery/) | Known-mask inverse, error amplification and verifier |
| [S2 and independent audit](research/LRSC_S2_Independent_Audit/) | Joint approximation, witness and complete exclusion |
| [Compression stage directory](compression/README.md) | Historical implementations, comparisons and protocols |
| [Historical development wins](compression/HISTORICAL_DEVELOPMENT_WINS.md) | Additional engineering results and their scopes |
| [Cross-platform source history](compression/research_history/README.md) | Curated source, reports, and reproducibility evidence |
| [Ubuntu evidence](compression/wsl-p2ac/README.md) | Independent Linux development and verification |
| [Industrial closure](compression/p10_m4/README.md) | Final industrial evaluation and decision |

The [P2–P10 report](research/LRSC_UNIFIED_TECHNICAL_REPORT_THROUGH_M4_2026-11-25.md) traces the operator-output and raw-signal experiments. Generic support packing reduced 142 archived streams from 12,251 to 11,125 bytes. On 176 industrial telemetry objects, adding sparse curvature saved zero bytes and gave zero strict wins under the primary joint gate. This closed the tested codec branch. The linked report gives both source totals and the predeclared decision rule.

The finite certificates illustrate how to reduce a numerical representation subject to simultaneous observable and latent-field constraints. Open problems include how the optimum varies across mask transitions, whether stronger admissible bounds reduce the search cost, and which geometries admit sharp recovery bounds. [SharkByte](https://github.com/reggaesharkk/SharkByte) provides a separate setting for testing actual byte costs. [Riemann](https://github.com/reggaesharkk/riemann-bandwidth1-verification) and [Navier–Stokes](https://github.com/reggaesharkk/navier-stokes-bridge-audit) investigations could use similar interval accounting for finite approximations. Their analytic conjectures remain separate from these finite certificates. [Portfolio research map](https://github.com/reggaesharkk/Reggae-shark-universe-)


<p align="center"><a href="https://github.com/reggaesharkk/Reggae-shark-universe-"><img src="https://raw.githubusercontent.com/reggaesharkk/Reggae-shark-universe-/main/assets/universe_bar.svg" alt="Reggae Shark Universe — public research map" width="100%" /></a></p>

<p align="center"><a href="https://github.com/reggaesharkk/Reggae-shark-universe-">Public research map</a> &nbsp;·&nbsp; <a href="https://github.com/reggaesharkk?tab=repositories">All public repositories</a> &nbsp;·&nbsp; <a href="https://orcid.org/0009-0002-1170-4487">ORCID</a></p>

> I keep each project’s evidence, scope, and open questions alongside the work.

---

# LRSC Odd-Ring Spectral Rank Theorem

> **Rights boundary — effective 1 October 2026:** New author-owned original material first published here from this date is **All Rights Reserved** by default. Earlier express licenses remain in force for the material they cover. Read [the rights policy](RIGHTS_POLICY_2026_10_01.md) and the [shared portfolio evidence standard](https://github.com/reggaesharkk/Reggae-shark-universe-/blob/main/PORTFOLIO_EVIDENCE_AND_RIGHTS_STANDARD_2026_10_01.md).

**Prince Upadhyay — Independent Research**

I keep the frozen LRSC odd-ring spectral rank theorem here, alongside its
proof clarification and a separate finite subset-selection certificate.

## Frozen rank theorem

Version 1.2 proves, for the specified single-step near-Nyquist local
redistribution map on an odd cyclic lattice and under the stated masking
conditions, that the rank of the conjugate-balanced post-stencil channel
family equals the number of active reflection orbits. This structural theorem
does **not** imply a universal fixed-unit compression number.

- Frozen theorem: [`odd-ring-rank-theorem/v1.2/`](odd-ring-rank-theorem/v1.2/)
- Proof clarification: [`odd-ring-rank-theorem/v1.2.1-supplement/`](odd-ring-rank-theorem/v1.2.1-supplement/)
- Additive errata + independent replication: [`odd-ring-rank-theorem/v1.2.2-supplement/`](odd-ring-rank-theorem/v1.2.2-supplement/)
- Frozen v1.2 OSF DOI: [10.17605/OSF.IO/NM5BW](https://doi.org/10.17605/OSF.IO/NM5BW)

The v1.2 materials remain frozen. The v1.2.1 supplement clarifies the proof
without replacing the archived theorem. The v1.2.2 supplement records two
non-substantive textual corrections, an independent recomputation, and a
terminology clarification without rewriting either earlier release.

## Separate fixed-benchmark certificate

[`finite-benchmark/k001-certificate/`](finite-benchmark/k001-certificate/)
contains a reproducible computer-assisted certificate for one specified LRSC
instance: \(M=99\), \(k_{\rm idx}=49\), \(\theta=0.08\), \(A=0.5\). Its interval
construction and exact-integer searches exclude every subset of at most ten
channels at relative complex \(L_2\) error \(10^{-3}\); a directly enclosed
eleven-channel witness passes. Thus \(K_{0.001}=11\) **for this fixed instance**.

Read the [certificate and trust boundary](finite-benchmark/k001-certificate/CERTIFICATE.md)
before citing the result. The directory includes all source files, exported
integer coefficients, complete search outputs, hashes, and reproduction
commands. A [ZIP snapshot](finite-benchmark/k001-certificate/LRSC_K11_exact_integer_certificate_2026-09-26.zip)
is provided for convenience. The earlier [threshold error budget](finite-benchmark/THRESHOLD_ERROR_BUDGET.md)
records the prospective numerical margin analysis; the completed integer
certificate supersedes its then-open search task.

This finite benchmark does not establish a general LRSC compression theorem
or Navier–Stokes regularity. It is separate from the frozen v1.2 rank theorem.

At the same fixed \(M,k_{\rm idx},A\), a [certified threshold plateau](finite-benchmark/THETA_ROBUSTNESS.md)
extends the finite conclusion to every
\(\theta\in[0.071206344,0.088346807]\) because the active mask is unchanged.
The [amplitude-region corollary](finite-benchmark/AMPLITUDE_REGION.md) also
covers \(A\in[0.475795,0.529975]\) at \(\theta=0.08\) and an explicit
two-parameter region at fixed \(M,k_{\rm idx}\).


## Rank versus finite subset cardinality

The matrix theorem and the fixed-benchmark subset problem use different
quantities. `rank(V)=p` is the channel-space rank; `K_{0.001}` is the
minimum number of selected channels needed to meet the fixed residual
threshold.

For the three documented M=99 mask cells:

| theta | rank(V) | K_0.001 |
|---:|---:|---:|
| 0.07 | 42 | 14 |
| 0.08 | 41 | 11 |
| 0.09 | 40 | 12 |

The rigorous theta=0.07 certificate is
[`finite-benchmark/theta07-rank14/CERTIFICATE.md`](finite-benchmark/theta07-rank14/CERTIFICATE.md);
the historical directory name is retained for stable links. Future-facing
text uses “minimum passing channel cardinality” rather than calling
`K_{0.001}` a rank.
