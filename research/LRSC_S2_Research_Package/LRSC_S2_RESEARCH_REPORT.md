# LRSC-S2 joint field/output approximation: research report

**Date:** 25 November 2026  
**Scope:** fixed odd-ring benchmark and the same-mask amplitude/threshold cell  
**Status:** exact minimum established for this scope by a finite computer-assisted certificate

## Result

For the channel definition in the LRSC repository at

\[
M=99,\qquad k_{\rm idx}=49,\qquad A=0.5,\qquad \theta=0.08,
\]

the minimum number of fixed Fourier channels needed to meet **both** relative
\(L_2\) error limits is

\[
\boxed{K_{\mathrm{joint}}=25}.
\]

The errors are measured against the masked field \(w=mj\) and its post-stencil
output \(E=Sw\), each with its own denominator. The certified 25-channel
subset is

\[
S=\{0,1,\ldots,16\}\;\cup\;\{42,43,\ldots,49\}.
\]

Its certified relative-error intervals are

| Target | Certified relative \(L_2\) interval | Requirement |
|---|---:|---:|
| Masked field \(w\) | [0.000998203625614, 0.000998203625615] | \(\le 0.001\) |
| Post-stencil output \(E\) | [0.000909025075580, 0.000909025075581] | \(\le 0.001\) |

The field result is close to the limit, so use the interval certificate rather
than the rounded decimal when checking it. Two separately written exact
interval programs certify the witness. A fixed-point integer branch-and-bound
excludes every subset with 11 through 24 retained channels. The repository's
existing exact output-only certificate excludes 0 through 10 channels; a
jointly feasible subset must also satisfy its output constraint. These pieces
give the exact minimum for this fixed benchmark.

This is a theorem about a finite, specified channel family and two specified
norm constraints. It is not a bit-rate result, a general-purpose compression
claim, or a change to the original LRSC rank theorem.

## Claim boundaries

Keep these three quantities separate:

| Quantity | Value at the fixed benchmark | What it says |
|---|---:|---|
| Original odd-ring theorem rank \(\operatorname{rank}(V)\) | 41 | Dimension of the post-stencil channel span for the 41 active reflection orbits |
| Existing output-only minimum \(K_{0.001}^{\mathrm{out}}\) | 11 | Minimum subset size for the post-stencil output alone |
| New joint minimum \(K_{\mathrm{joint}}\) | 25 | Minimum subset size satisfying both field and output limits |

The theorem's rank result does not imply a minimum binary subset size. The
v1.2.2 supplement explicitly distinguishes rank from finite subset
cardinality. The old K=11 output witness is still an output witness; its
S1-certified field error is about 5.1631%, and the new exclusion covers every
subset of sizes 11 through 24 under both constraints.

No final holdout or historical compression holdout was opened. No local D:
drive was accessed. The public repositories were read only; no repository or
historical research artifact was modified. No paid cloud resource was used.

## Sources inspected

### Supplied S1 research package

The uploaded S1 ZIP SHA-256 matched its attached manifest:

`3c87874224f6672ffcc19349d1de3d095923e095f3bc024781be5d2a8edfe247`.

The internal hashes for `README.md`, `s1_verify.py`, and `S1_RESULTS.json`
matched. I reran `s1_verify.py`; it reproduced the three published witness
intervals and the exact masked-inverse checks. S1 establishes the exact
masked-field definition, the 5.1631% field error for the published K=11
output witness, and the warning that this does not exclude every K=11 subset.

### Public LRSC repository

The files below were inspected read only. Blob hashes identify the source
versions viewed; links point to the public repository.

| File | Inspected content | Git blob SHA-1 |
|---|---|---|
| [Repository README](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/README.md) | Scope and release lineage | `5d40ec92b2dd615f86946f843534b849697af3cf` |
| [v1.2 theorem](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/odd-ring-rank-theorem/v1.2/THEOREM_v1_2.md) | Analytic odd-ring rank statement and proof | `3316e2f0b8ff356d06d253a310234fafe9623d14` |
| [v1.2.1 proof clarification](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/odd-ring-rank-theorem/v1.2.1-supplement/LRSC_v1_2_1_Proof_Clarification_Supplement.tex) | DFT convention, channel construction, finite Fourier sums, proof map | `e3646b867194b70dd722a851dd2d9a30d0f769e3` |
| [v1.2.1 README](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/odd-ring-rank-theorem/v1.2.1-supplement/README.txt) | Scope and finite-verification caveat | `d446b88a259bd4087db980c44d458ef2e72df987` |
| [v1.2.2 supplement](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/odd-ring-rank-theorem/v1.2.2-supplement/README.md) and [errata](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/odd-ring-rank-theorem/v1.2.2-supplement/ERRATA.md) | Rank/cardinality distinction, two explanatory corrections, finite cells | `7e1cea12710e8709fe211bbc02a1cb19567e3ef1`; `ea7bd98d16406cacf0c13c0df4b9c57ef6e55529` |
| [Independent benchmark builder](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/odd-ring-rank-theorem/v1.2.2-supplement/source/part2_build.py) | Real-space target and 50 real paired channels | `23da34516abf3a4b93fcd1a18976d8e95b24b264` |
| [K=11 certificate](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/finite-benchmark/k001-certificate/CERTIFICATE.md) | Existing output-only exact certificate and trust boundary | `bbaf09bfef916e3d19177cfaa6f4a223bd9c7e8d` |
| [Exact K≤10 search](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/finite-benchmark/k001-certificate/exact_exhaustive.cpp) and [K=10 independent traversal](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/finite-benchmark/k001-certificate/independent_bitmask_check.cpp) | Exact-integer enumeration and separate Gosper traversal | `919b2966aa02e1eba953cf07d7d3ae192155f995`; `339f40c10654d7238476f51553f628f7dbc275e8` |
| [K≤10 search output](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/finite-benchmark/k001-certificate/exact_integer_search_output.txt) | Counts and best lower scores | `ec94c96d73f0e5b70c0129670e4a11c8e5a2a822` |

The original K≤10 exhaustive search was **not rerun** here. Its result is used
as the already-published output-only lower bound, as authorized by the task.
The new K=11–24 exclusion and K=25 witness are newly computed in this work.

### SharkByte engineering references

Read-only inspection of public `reggaesharkk/SharkByte` source informed the
verification design:

| File | Technique reused as an engineering pattern | Blob SHA-1 |
|---|---|---|
| [Exact H3 replay](https://github.com/reggaesharkk/SharkByte/blob/main/tools/high_support/h3_verify.py) | Exact rational replay and integer-square-root enclosures | `6752dc232cb13c14dfdd642f8634b0878bb09454` |
| [Roundtrip certificate verifier](https://github.com/reggaesharkk/SharkByte/blob/main/tools/verify_roundtrip17_certificate.py) | Independent source-bound verification, strict schema checks, exact arithmetic | `0b80b57c8b2dcbdd3df3adeae54a6f1c790b1fbc` |
| [Verifier adversarial tests](https://github.com/reggaesharkk/SharkByte/blob/main/tests/test_verify_roundtrip17_certificate.py) | Tampering, malformed records, altered sources, and false-claim tests | `e71d65184fe640d16d06ea5d370b96deb9b7cac2` |
| [Bounded-support proof obligations](https://github.com/reggaesharkk/SharkByte/blob/main/docs/hadamard-certification-proof-obligations.md) | Explicit unsupported cases and fail-closed certification gates | inspected read only |

These are implementation patterns, not mathematical premises for LRSC-S2.

## Mathematical formulation

Let the ring indices be \(t\in\mathbb Z_{99}\). Define

\[
X_t=1+\tfrac12\cos(2\pi\,49t/99),\quad
j_t=X_t-\min(X_{t-1},X_t,X_{t+1}),
\]

\[
C_t=\tfrac12\big((X_t-X_{t-1})^2+(X_t-X_{t+1})^2\big),\quad
m_t=\mathbf 1[C_t>0.08],\quad w_t=m_tj_t.
\]

The post-stencil operator and target are

\[
(Sz)_t=\tfrac12(z_{t-1}+z_{t+1})-z_t,\qquad E=Sw.
\]

For \(r=0,\ldots,49\), let

\[
\widehat j_r=\frac1{99}\sum_{t=0}^{98}j_t\cos(2\pi rt/99),
\]

\[
U_0(t)=m_t\widehat j_0,\qquad
U_r(t)=2m_t\widehat j_r\cos(2\pi rt/99)\quad(r>0),
\qquad V_r=SU_r.
\]

Because \(j\) is real and reflection-even, these 50 real channels are exactly
the conjugate-balanced Fourier reconstruction: \(w=\sum_{r=0}^{49}U_r\) and
\(E=\sum_{r=0}^{49}V_r\).

For a selected channel subset \(S\), define its omitted set
\(T=\{0,\ldots,49\}\setminus S\). The two residuals are

\[
R_F(T)=\sum_{r\in T}U_r,\qquad
R_O(T)=\sum_{r\in T}V_r=SR_F(T).
\]

The objective is

\[
\begin{aligned}
K_{\rm joint}=\min_{x\in\{0,1\}^{50}}\;&50-\sum_r x_r\\
\text{subject to }&x^TG_Fx\le 10^{-6}\|w\|_2^2,\\
&x^TG_Ox\le 10^{-6}\|E\|_2^2,
\end{aligned}
\]

where \(x_r=1\) means channel \(r\) is omitted,
\((G_F)_{rs}=\langle U_r,U_s\rangle\), and
\((G_O)_{rs}=\langle V_r,V_s\rangle\). Both Gram matrices are positive
semidefinite. Equivalently, \(G_O=U^TS^TSU\). No coefficient is refit after
selection: this is a fixed-channel subset problem, not best-subspace
approximation with optimized real weights.

The DFT normalization divides every signal vector by the same \(\sqrt{99}\)
if normalized-DFT coordinates are used; that factor cancels in each relative
error. The implementation therefore computes real-space norms without that
factor.

## Symmetry and rank observations

At \(\theta=0.08\), the interval mask check gives 81 active sites, 41 active
reflection orbits, and reflection symmetry. The field and all channel columns
are even. Thus the 99-row matrices reduce to 50 orbit rows with weights 1 at
the fixed orbit and 2 elsewhere. The channel Gram matrices have rank at most
41, so they are singular as 50-by-50 matrices. This is why a global positive
smallest-eigenvalue argument cannot supply the lower bound.

The existing theorem proves \(\operatorname{rank}(V)=41\) here. It is a span
dimension statement. It neither requires 41 channels for a 0.001 approximation
nor guarantees that any specified 11-channel set also approximates \(w\).
Masking makes the Fourier atoms nonorthogonal on the active support; selecting
the largest unmasked Fourier coefficients alone is not an optimizer for the
two constrained Gram objectives.

## Rigorous lower-bound method

### 1. Existing output-only exclusion for K≤10

The public K=11 certificate gives a rigorous output-only pass at K=11 and
excludes every subset of cardinality at most 10 using outward-rounded interval
coefficients and exact-integer enumeration. Any jointly passing subset must
pass the output constraint, hence the same exclusion applies to the joint
problem. The repository reports 13,432,735,555 subsets through K=10 and a
separate K=10 bitmask traversal. This is inherited evidence; its 13.4-billion
enumeration was inspected but not rerun in this task.

### 2. New exact interval box branch-and-bound for K=11…24

For K from 11 to 24, the omitted set has cardinality
\(q=50-K\in\{39,\ldots,26\}\). The independent fixed-point verifier rebuilds
the mask, all \(U_r\), all \(V_r\), and both target norms from the definitions.
It exports outward coefficient intervals at integer scale \(B=10^{15}\).
The target thresholds stored in the file are **upper bounds** on
\(10^{-6}\|w\|^2B^2\) and \(10^{-6}\|E\|^2B^2\), which makes exclusion
conservative.

For a branch with already omitted prefix \(P\), a suffix \(R\) of unassigned
channels, and exactly \(k\) omissions still required, let
\([\ell_{rt},u_{rt}]\) enclose a channel's coordinate \(t\). For each field
coordinate the implementation computes

\[
L_t=\sum_{r\in P}\ell_{rt}
 +\min_{\substack{A\subseteq R\\|A|=k}}\sum_{r\in A}\ell_{rt},
\qquad
H_t=\sum_{r\in P}u_{rt}
 +\max_{\substack{A\subseteq R\\|A|=k}}\sum_{r\in A}u_{rt}.
\]

The lower and upper subset sums are computed by an exact suffix/cardinality
dynamic program. The minimizing subset may differ by coordinate; that only
widens the interval and remains a valid enclosure. Every feasible descendant
has its residual coordinate in \([L_t,H_t]\), so

\[
\sum_t\operatorname{dist}(0,[L_t,H_t])^2
\]

is a rigorous lower bound on the residual squared norm. The code applies this
bound separately to field and output and prunes a node when either lower bound
is strictly above that target's upper pass threshold. All arithmetic in the
search is integer arithmetic; squared sums use GNU/Clang `__int128` after
input-range checks. The interval source and manifest are part of the package.

The completed run visited 4,458,484 branch nodes over all 14 cardinalities.
No unpruned leaf, ambiguous leaf, or certified passing leaf remained:

| Retained K | Omitted q | Nodes | Field prunes | Output prunes | Leaves left | Result |
|---:|---:|---:|---:|---:|---:|---|
| 11 | 39 | 37 | 18 | 1 | 0 | certified excluded |
| 12 | 38 | 65 | 31 | 2 | 0 | certified excluded |
| 13 | 37 | 121 | 57 | 4 | 0 | certified excluded |
| 14 | 36 | 231 | 103 | 13 | 0 | certified excluded |
| 15 | 35 | 573 | 263 | 24 | 0 | certified excluded |
| 16 | 34 | 1,511 | 683 | 73 | 0 | certified excluded |
| 17 | 33 | 4,401 | 1,928 | 273 | 0 | certified excluded |
| 18 | 32 | 12,641 | 5,402 | 919 | 0 | certified excluded |
| 19 | 31 | 35,069 | 14,632 | 2,903 | 0 | certified excluded |
| 20 | 30 | 92,761 | 37,843 | 8,538 | 0 | certified excluded |
| 21 | 29 | 231,281 | 92,792 | 22,849 | 0 | certified excluded |
| 22 | 28 | 538,325 | 213,075 | 56,088 | 0 | certified excluded |
| 23 | 27 | 1,168,605 | 458,522 | 125,781 | 0 | certified excluded |
| 24 | 26 | 2,372,863 | 927,466 | 258,966 | 0 | certified excluded |

The recursion's include/skip branching partitions the exact-q subsets, and
each pruned box contains no feasible completion by the coordinate bound.
For q=26 through 39 the corresponding total is
499,731,217,466,880 subsets; the search closes these branches without visiting
their leaves. This is a finite computer-assisted exclusion, not a formal
proof-assistant proof. The C++ search was run once; the witness itself was
recomputed by two independent interval implementations.

### 3. K=25 witness

The primary verifier uses rational intervals with outward rounding on the
\(10^{-35}\) grid. It certifies the strict squared comparisons

\[
\|R_F\|_2^2 < 10^{-6}\|w\|_2^2,
\qquad
\|R_O\|_2^2 < 10^{-6}\|E\|_2^2.
\]

The independent verifier does not import that module. It rebuilds the model
using integer endpoints at scale \(10^{45}\), checks the mask and both strict
inequalities by exact cross multiplication, and confirms that its ratio
intervals lie inside the primary rational certificate intervals. It also
exports the integer channel enclosures used by the branch-and-bound search.

Together: K≤10 is excluded by the existing output-only certificate; K=11…24
are excluded by the new exact box search; K=25 has a certified joint witness.
Therefore the minimum is exactly 25 for this benchmark.

## Amplitude/threshold extension

For positive amplitude, \(j_t(A)=A j_t(1)\), every Fourier channel scales by
\(A\), and the stress scales by \(A^2\). Therefore the mask depends on the
ratio \(\theta/A^2\), while both relative errors are invariant under positive
amplitude scaling as long as the mask is unchanged.

The exact stress intervals certify that the same 81-site mask is fixed for
the following conservative mask cell:

\[
0.284825373294024500\;\leq\;\theta/A^2\;<\;0.353387229492707745.
\]

These are inward-rounded decimal limits; the JSON certificate also contains
the exact rational endpoints. Since the K=25 witness and every lower-bound
calculation depend on \(A\) only through a common positive scale once the mask
is fixed, **K_joint=25 holds throughout this certified cell for every A>0**.
This does not establish results for the different \(\theta=0.07\) or
\(\theta=0.09\) masks, nor outside this cell. No separate joint search was
run for those mask patterns.

## Literature comparison

The stencil is \(-\tfrac12\) times the combinatorial Laplacian of the cycle
graph, so the Fourier modes are its eigenvectors. Established graph-signal
compression commonly uses graph Fourier transforms, sparse or bandlimited
representations, graph sampling, coefficient quantization, and rate-distortion
objectives. For example, Hu et al. choose graph transforms using both
transform-coefficient sparsity and the cost of describing the transform;
Li et al. study joint graph-signal sampling and quantization for finite-bit
representations. Those formulations address bit rate and reconstruction
systems, whereas this LRSC result minimizes a fixed subset cardinality under
two relative-error constraints and does not encode a bitstream.

Cardinality-constrained quadratic optimization and branch-and-bound are
established techniques; Bertsimas and Shioda give tailored branch-and-bound
methods for convex quadratic cardinality problems. The specific two-Gram,
fixed-coefficient LRSC instance and the coordinatewise interval box
certificate here are an application of that general optimization setting.
No literature novelty claim is made. Meet-in-the-middle was considered but
not needed: the exact box search closed the required K=11…24 range, while a
full vector-sum meet-in-the-middle table would have to manage 50-dimensional
residuals rather than one scalar key.

## Engineering audit and remaining risks

| Risk | Audit decision / control |
|---|---|
| Confusing rank 41 with subset cardinality 11 or 25 | Reported as three different quantities; theorem rank is not used as the finite minimum proof. |
| Treating the published K=11 output witness as proof every K=11 set fails field error | Rejected. The new q=39 search excludes all 11-channel subsets jointly. |
| Using an orthogonal top-coefficient argument after masking | Rejected. Masking couples Fourier atoms; the search uses their actual masked spatial intervals. |
| Losing a factor of 2 in real conjugate pairing or DFT normalization | Channels are reconstructed from the inspected `part2_build.py`; r=0 is unpaired, r=1…49 carry factor 2; relative real-space norms cancel the common DFT factor. |
| Threshold ties or unstable mask classification | Both verifiers classify every stress interval strictly relative to exact \(2/25\), and fail closed on overlap. The amplitude extension uses an inner certified mask cell. |
| Overflow in the C++ lower-bound sums | Input intervals are range checked at 2×10^15; any 50-term partial coordinate sum is below 10^17, and the 99-coordinate squared sum is below 10^36, within signed 128-bit range. |
| A node-limited run being presented as an exclusion | The C++ status is proof only when the q search completes with no leaves. The recorded 20,000,000-node cap completed every q; an incomplete run is explicitly labeled as such. |
| Trusting generated intervals without a separate check | Primary rational and independent fixed-point verifiers rebuild the K=25 witness; the latter generates the B&B interval input. |
| Heuristic vectorized stencil handling | An initial NumPy prototype rolled a 99×50 channel matrix as a flattened array. The exact verifier exposed the output-score mismatch; the prototype was corrected to roll along the node axis, and no pre-fix heuristic scores are used. The final K=25 claim rests on interval arithmetic and exact integer search. |
| Portability of `__int128` | The exact search source targets GCC/Clang on Linux/WSL/GCE. MSVC needs a checked multiprecision-integer port; no Windows C++ run was performed. |
| General-purpose compression implications | Not claimed. This metric is channel count, not stored bytes or rate-distortion. |

The closest remaining verification improvement is a second, independently
written traversal of the K=11…24 branch-bound proof. The included independent
implementation fully recomputes the witness and interval source, but the
large-cardinality exclusion search itself currently has one C++ traversal.
The branch recurrence and run counters are explicit in the source and log.

## Independent test matrix and recorded outcomes

`test_s2_joint.py` has seven checks. The captured test log reports all seven
passing. The complete table is:

| Test / check | Method | Outcome | What it validates |
|---|---|---|---|
| S1 archive integrity | SHA-256 comparison against the supplied manifest | pass | The inspected S1 inputs are the attached package. |
| S1 verifier rerun | Exact rational script | pass | Published .07/.08/.09 witness intervals and inverse checks reproduce. |
| K=25 primary witness | Rational interval reconstruction | pass | Mask, channel set, field error and output error. |
| K=25 independent witness | Separate fixed-point integer interval reconstruction | pass | Independently enclosed ratios and exact threshold decisions. |
| K=11 published witness as joint | Primary verifier negative case | rejected | It fails the field constraint; the existing output pass does not imply joint pass. |
| K=11…24 exclusion | C++ exact interval box search, q=26…39 | completed; no leaves | Every subset cardinality in this range is excluded. |
| Input and artifact safeguards | Partition/index checks, mask symmetry, log coverage, exact-ratio assertions | all pass | Bad indices or incomplete/missing q coverage cannot be silently accepted. |
| K=25 discovery heuristic | NumPy single-swap search, seeded | candidate found, then exact-certified | Search is candidate discovery only; not used in the proof. |

No Windows or cross-platform rerun was performed. The branch-and-bound
conclusion is a computer-assisted proof with an auditable exact traversal, not
a proof-assistant-checked theorem.

## Reproduction

The package uses Python 3 standard-library arithmetic for both certificates,
GCC or Clang with C++17 for the exact cardinality search, and NumPy only for
the optional heuristic. It completed in the available environment; no GCE
instance is needed.

From this directory:

```sh
python3 s2_certify.py --omit 17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41 --output S2_WITNESS_K25.json
python3 s2_independent_verify.py --certificate S2_WITNESS_K25.json --export-bb S2_BB_INTERVALS.txt
g++ -O3 -std=c++17 -Wall -Wextra -Wconversion s2_exact_box_bb.cpp -o s2_exact_box_bb
./s2_exact_box_bb S2_BB_INTERVALS.txt 20000000
python3 -m unittest -v test_s2_joint
sha256sum -c SHA256SUMS.txt
```

Optional candidate discovery (NumPy required):

```sh
python3 s2_search_heuristic.py --omit-count 25 --starts 200 --steps 100 --seed 20261125
```

The search log is `logs/S2_BB_SEARCH.log`; the witness logs and test log are
under `logs/`. The SHA-256 manifest covers the complete source, generated
interval input, exact result JSON, report, README, and logs.

## External research references

1. Dimitris Bertsimas and Romy Shioda, “Algorithm for cardinality-constrained
   quadratic optimization,” *Computational Optimization and Applications*
   (2009), DOI [10.1007/s10589-007-9126-9](https://doi.org/10.1007/s10589-007-9126-9).
2. Wei Hu, Gene Cheung, Antonio Ortega, and Oscar C. Au, “Multiresolution
   Graph Fourier Transform for Compression of Piecewise Smooth Images,”
   *IEEE Transactions on Image Processing* 24(1), 419–433 (2015), DOI
   [10.1109/TIP.2014.2378055](https://doi.org/10.1109/TIP.2014.2378055).
3. Pei Li, Nir Shlezinger, Haiyang Zhang, Baoyun Wang, and Yonina C. Eldar,
   “Graph Signal Compression by Joint Quantization and Sampling,”
   *IEEE Transactions on Signal Processing* 70, 4512–4527 (2022), DOI
   [10.1109/TSP.2022.3205474](https://doi.org/10.1109/TSP.2022.3205474); preprint
   [arXiv:2110.12387](https://arxiv.org/abs/2110.12387).
