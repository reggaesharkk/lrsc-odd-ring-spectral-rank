# LRSC S1 — Masked-field recovery and stability

**Date:** 25 November 2026. **Status:** mathematical follow-up, local computational verification; not a publication or literature-novelty claim.

## 1. Scope and sources

This is a separate investigation after closing P10 sparse-curvature compression development. It uses the original LRSC one-step operator, not the P10 codec, and does not use any empirical dataset. No historical holdouts or prospective data were accessed. No repository was modified.

Read-only repository sources inspected:

- [Repository README](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/README.md), Git blob `5d40ec92b2dd615f86946f843534b849697af3cf`: rank theorem scope and distinct finite subset result.
- [K11 certificate](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/finite-benchmark/k001-certificate/CERTIFICATE.md): fixed parameters, subset witness, normalized output objective, and existing exact enumeration claim.
- [v1.2.2 supplement](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/odd-ring-rank-theorem/v1.2.2-supplement/README.md): documented three threshold cells and distinction between rank and subset cardinality.
- [Independent theorem definitions](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/odd-ring-rank-theorem/v1.2.2-supplement/source/part1_theorem.py): masked Fourier channel construction and stencil.
- [Independent benchmark construction](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/odd-ring-rank-theorem/v1.2.2-supplement/source/part2_build.py), Git blob `23da34516abf3a4b93fcd1a18976d8e95b24b264`: exact three witness index sets and real-space normalization.
- [Existing interval verifier](https://github.com/reggaesharkk/lrsc-odd-ring-spectral-rank/blob/main/finite-benchmark/k001-certificate/lrsc_interval_certificate.py): historical outward-rounding construction. The S1 checker uses a separately written rational interval calculation in real space.

Only the source definitions and selected witnesses are used. The 13.4-billion-subset search was not repeated. The original minimum-cardinality conclusions are existing results, not conclusions newly proved here.

## 2. Exact masked inverse

On a cyclic ring of size M>=3, define S by

    (S w)_i = (w_(i-1) + w_(i+1))/2 - w_i.

Let I be a known binary mask support, with at least one inactive site, and assume w=0 outside I. For exact data e=S w, the active measurements alone determine w uniquely. This holds even without reflection symmetry. Under the existing rank theorem hypotheses, the LRSC post-stencil channel span is precisely the image of the reflection-even active-site space under S: inclusion follows from construction, and equality follows from the theorem's rank p and injectivity on masked fields.

Partition the active sites into contiguous cyclic runs, beginning immediately after an inactive site. For a run of length l, write q_j=-e_j on the run, and w_0=w_(l+1)=0 at its two inactive neighbors. Then

    2w_j-w_(j-1)-w_(j+1)=2q_j.

The unique solution is obtained in two linear passes:

    w_1 = [2/(l+1)] sum_{k=1}^l (l+1-k) q_k,
    w_(j+1) = 2w_j-w_(j-1)-2q_j.

To prove the formula, sum the first-difference recurrence w_(j+1)-w_j = w_j-w_(j-1)-2q_j, and impose w_(l+1)=0. The final boundary condition fixes w_1 uniquely. For several runs the systems are independent. This is O(M) arithmetic operations (not a claim of linear bit complexity for arbitrary-precision arithmetic). Inactive output samples are not required for this inversion, but may be checked for consistency by recomputing S w. The all-inactive mask gives w=0; the all-active mask has a constant nullspace and is excluded.

## 3. Stability theorem

Let L be the longest active run (nonempty support assumed below). On a run of length l the restricted negative stencil T_l=-S_II is tridiagonal with diagonal 1 and off-diagonals -1/2. Its sine eigenvectors have eigenvalues 1-cos(k*pi/(l+1)), k=1,...,l. Thus, for any masked perturbation u,

    ||S u||_2 >= ||(S u)_I||_2 >= [1-cos(pi/(L+1))] ||u||_2.

In particular, for two masked fields w and w_hat, when both use the same support,

    ||w-w_hat||_2 <= ||S(w-w_hat)||_2 / [1-cos(pi/(L+1))].

For active-only measurement perturbations eta_I, the inverse has exact induced L2 norm 1/[1-cos(pi/(L+1))]. This is an upper bound for the full-output error transfer, not necessarily its sharp norm. A rational upper bound is (L+1)^2/2, from sin(t)>=2t/pi for 0<=t<=pi/2.

The inverse entries on a run are nonnegative:

    (T_l^-1)_(j,k) = 2 min(j,k) [l+1-max(j,k)]/(l+1).

Their row sums equal j(l+1-j): equivalently, solving T_l v=1 gives v_j=j(l+1-j) with zero endpoints. Therefore the **exact active-only induced infinity norm** is

    ||T^-1||_infty = floor((L+1)^2/4).

This bound is attained by constant unit forcing on an active run of maximum length. The L2 and infinity norms concern perturbations of active output data, not the rank of the channel matrix. For reflection-even masks, the exact noiseless solution preserves reflection symmetry when the active data are reflection-even. The estimates do not assert stable recovery under arbitrary unknown masks or arbitrary multi-step nonlinear dynamics. The tridiagonal inverse and Poincare-type inequality are standard mathematics; no novelty is asserted for these formulas.

## 4. Certified witness error in two different spaces

Use exactly M=99, k_idx=49, A=1/2, X_t=1+A cos(2*pi*k_idx*t/M), j_t=X_t-min(X_(t-1),X_t,X_(t+1)), stress C_t=((X_t-X_(t-1))^2+(X_t-X_(t+1))^2)/2, m_t=1[C_t>theta]. Let w=m*j, E=S w, and w_J=m times the sum of the selected conjugate-balanced Fourier channels BEFORE applying S (DC weight 1; positive frequencies weight 2). The two errors are

    output = ||S(w-w_J)||_2 / ||S w||_2,
    field  = ||w-w_J||_2 / ||w||_2.

The repository's normalized DFT convention contributes the same 1/sqrt(M) factor to numerator and denominator in the output ratio (Parseval); the real-space ratio is exactly the same quantity. No fitting or new optimization of channel coefficients is performed.

| theta | published selected witness cardinality | active nodes | longest run | output relative L2 enclosure | masked-field relative L2 enclosure | exact active-only infinity amplification |
|---|---:|---:|---:|---|---|---:|
| 0.07 | 14 | 83 | 83 | [0.000974040815,0.000974040816] | [0.023285717765,0.023285717766] | 1764 |
| 0.08 | 11 | 81 | 81 | [0.000962369127,0.000962369128] | [0.051631091705,0.051631091706] | 1681 |
| 0.09 | 12 | 79 | 79 | [0.000947945578,0.000947945579] | [0.051831716964,0.051831716965] | 1600 |

In particular, the published eleven-channel witness at theta=0.08 passes the post-stencil 0.001 bound while the underlying masked-field error is strictly above 0.05. The two error percentages are approximately 0.09624% and 5.16311%. This does not contradict the certificate: it makes explicit the difference between approximating the stencil output and approximating its latent field. It does NOT prove that every eleven-channel subset fails in field space, nor that the original theorem is incorrect. No optimum in field space was computed.

## 5. Independent rational checker and trust boundary

The supplied `s1_verify.py` uses only Python's standard library and exact Fraction arithmetic. Machin's identity for pi and alternating rational arctan sums give an interval, rounded outward to a rational decimal grid. For each cosine residue the code evaluates a Taylor polynomial of degree 78 at the exact rational midpoint of the argument interval. The remainder is bounded by 4^80/80! (regard the polynomial as degree 79, with zero odd term); the cosine Lipschitz bound adds the argument radius. Round outward to a rational grid, then propagate rational intervals through stress, max, mask, Fourier cosine sums, stencil and squared norms. Exact squared comparisons prove output error below 0.001 in all three cases and field error above 0.001 in all three, with the theta=0.08 field error above 0.05. Decimal square-root brackets use integer square roots and outward rounding. All mathematical comparisons avoid floating-point arithmetic.

The checker also performs exact masked recovery and sharp infinity-bound checks on 669 arbitrary masks for M=5,7,9, and exact reflection-even recovery on 221 symmetric masks for M=9,11,13. All-active rejection is tested. These 890 test instances are not 890 independent real data experiments. The inverse proof is analytic and does not depend on the test count.

Reproduce:

    python3 s1_verify.py

`S1_RESULTS.json` records the exact rational endpoints for both squared error ratios, selected witness sets, counts, and bounds. The evidence depends on correct interpretation of the repository definitions, the stated Taylor/interval reasoning, and faithful Python execution; not a proof-assistant certificate. No cross-platform run was performed here. No compression improvement, practical speedup, or application-specific performance is claimed.

## 6. Research decision

The useful new deliverable is a certified metric-separation diagnostic plus an exact known-mask inverse and its stability bounds. A natural next mathematical task is to formulate a joint output/field subset objective and derive rigorous lower bounds for the required cardinality, or investigate whether mask geometry permits stable recovery in a specific intended application. Do not present the present witness as a general-purpose compressor. Do not reopen the closed P10 curvature branch. Establish a concrete reason to pursue a further experiment before using cloud compute or launching another exhaustive search.
