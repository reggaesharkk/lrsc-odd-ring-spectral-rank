# LRSC research index

LRSC studies how much information a family of Fourier channels retains after masking and applying a local redistribution stencil on an odd ring. Three quantities answer different questions on the benchmark with $M=99$, $A=1/2$ and $\theta=0.08$.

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

### Recovery and joint approximation

[S1](research/LRSC_S1_Masked_Field_Recovery/) gives an inverse for the known mask with an inactive anchor. For longest active run $L$, the sharp active-output infinity-norm amplification is $\lfloor(L+1)^2/4\rfloor$. At the benchmark it equals 1,681. The published eleven-channel witness gives relative output error 0.00096237 and field error 0.05163109. A small output residual can therefore coexist with a substantial field residual.

[S2](research/LRSC_S2_Research_Package/LRSC_S2_RESEARCH_REPORT.md) retains channels 0–16 and 42–49. The field error is enclosed in [0.000998203625614, 0.000998203625615] and the output error in [0.000909025075580, 0.000909025075581]. The alternate integer traversal excluded all 499,744,650,202,436 subsets of sizes 0–24 in 10,733,652 visited nodes. Positive amplitude rescales both targets and channels equally throughout the [certified same-mask region](finite-benchmark/AMPLITUDE_REGION.md). Channel count measures support size. Storage cost also depends on indices, coefficients and framing.

### Reproduction

Use a scratch copy for scripts that regenerate artifacts. Run the S1 package's `python s1_verify.py`. In the S2 package run `bash reproduce.sh` under Linux or WSL with Python 3 and a C++17 compiler. Follow the [alternate audit instructions](research/LRSC_S2_Independent_Audit/README.md) to independently regenerate the integer boxes, run the lexicographic traversal and compare its transcript. [Fresh Windows and WSL records](research/verification/) include the S1, theorem companion, output-certificate transcript checks, parameter-cell check, S2 tests and independent search.

### Compression and applications

The [P2–P10 report](research/LRSC_UNIFIED_TECHNICAL_REPORT_THROUGH_M4_2026-11-25.md) traces the operator-output and raw-signal experiments. Generic support packing reduced 142 archived streams from 12,251 to 11,125 bytes. On 176 industrial telemetry objects, adding sparse curvature saved zero bytes and gave zero strict wins under the primary joint gate. This closed the tested codec branch. The linked report gives both source totals and the predeclared decision rule.

The finite certificates illustrate how to reduce a numerical representation subject to simultaneous observable and latent-field constraints. Open problems include how the optimum varies across mask transitions, whether stronger admissible bounds reduce the search cost, and which geometries admit sharp recovery bounds. SharkByte provides a separate setting for testing actual byte costs. Riemann and Navier–Stokes investigations could use similar interval accounting for finite approximations. Their analytic conjectures remain separate from these finite certificates. [Portfolio research map](https://github.com/reggaesharkk/Reggae-shark-universe-)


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
