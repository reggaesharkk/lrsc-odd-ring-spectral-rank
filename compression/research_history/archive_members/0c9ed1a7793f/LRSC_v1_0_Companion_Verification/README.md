# LRSC v1.0 — Independent Companion Verification

**Verifier:** Claude (Anthropic), at the author's request.
**Verifies:** `LRSC_Single_Step_Spectral_Certificate_v1_0.zip` (author: Prince Upadhyay,
Independent Research), specifically the frozen-candidate release
`LRSC_Single_Step_Spectral_Certificate_v1.0/`.

**This package modifies nothing in the original release.** It is a separate,
independent artifact. It rebuilds the LRSC operator from the specification in the
author's README / technical report using its own code (`lrsc_operator.py`), not the
author's `verify_lrsc_certificate_v1_0.py`, and checks the author's numbers against
that independent rebuild.

## What was independently reproduced (item 5)

Using this package's own operator rebuild:

| Quantity | Independently reproduced value | Author's claim |
|---|---|---|
| N_act | 81 | 81 |
| full-channel closure error | 2.3808015585084204e-16 | ≈ 2.4e-16 |
| K=10 residual (recorded subset) | 0.0010398206190990441 | > 0.001 (FAIL) |
| K=11 residual (recorded subset) | 0.00096236912766441347 | ≤ 0.001 (PASS) |

All K=1..11 direct residuals were reproduced for the author's recorded subsets; see
`direct_residual_reproduction.py` and its output in `verify_output_companion_v1_0.txt`.

**One floating-point formatting difference, not a discrepancy:** at K=7 this run's
last printed digit differs from the author's shipped `verify_output_v1_0.txt`
(`...1876423` here vs `...187642` there) — a difference of 1 part in ~10^16 that
first appears only in the 17th significant digit. Both this run and the author's
release use IEEE 754 double precision; the discrepancy is consistent with ordinary
platform/BLAS floating-point rounding, not an error in either computation.

## Global-optimality evidence, described precisely (item 3)

- **K = 1 through 6: independently exhaustive global verification.** Every possible
  subset of the given size was scored (50, 1,225, 19,600, 230,300, 2,118,760, and
  15,890,700 subsets respectively — C(50,K) in each case). The subset reported as the
  global minimizer is the true minimizer for that K among all size-K subsets, subject
  only to floating-point arithmetic. In every case it matches the author's recorded
  subset and residual exactly.

- **K = 7 through 11: independent 1-swap local verification only.** For each of the
  author's recorded subsets, every single-element substitution (removing one channel
  currently in the subset and replacing it with one channel not in the subset — 301 to
  429 neighbors depending on K) was tried. No such substitution improved the residual
  for any K in this range.

  **This is NOT a proof of global optimality for K = 7..11.** A 1-swap local search
  only rules out improvement from single-element moves; it cannot rule out a better
  subset that differs from the recorded one in two or more elements simultaneously.
  Full exhaustive enumeration at these sizes is combinatorially out of reach here
  (C(50,11) ≈ 3.7×10^11). This package makes no global-optimality claim for K=7..11
  and does not treat the local-search result as one.

- **On the author's own K=7 exhaustive claim:** the author's README states that K=7
  was also exhaustively verified across all C(50,7) = 99,884,400 subsets in their own
  original work. This package did not independently re-run that exhaustive search —
  for K=7 this package's own evidence is the 1-swap local check described above, not
  an independent exhaustive one. The table above lists exactly what each K's evidence
  class is; K=7 is grouped with K=8..11 (local only), not with K=1..6 (exhaustive),
  in this package's own results.

## Unresolved target the author identified

An independent global certificate that **no K≤10 subset achieves relative error ≤
0.001** would, combined with the already-established K=11 subset that does pass,
establish minimality (K₀.₀₀₁ = 11) rigorously. This package does not attempt that
certificate — proving a tight lower bound over all C(50,10) ≈ 1.03×10^10 (and smaller
K) subsets requires either exhaustive search at a scale beyond what was run here, or
an analytic argument outside the scope of this verification pass.

## Files in this package

| File | Purpose |
|---|---|
| `lrsc_operator.py` | Shared, independent rebuild of the LRSC operator (spec-driven, not copied from the author's script). |
| `direct_residual_reproduction.py` | Item 5: reproduces N_act, closure error, and K=1..11 residuals. |
| `exhaustive_search_K1_6.py` | Item 1: brute-force global search, K=1..6, reporting subsets searched and the global optimum per K. |
| `local_search_K7_11.py` | Item 2: documented 1-swap local search, K=7..11, reporting the recorded subset, every-neighbor procedure, best result, and confirmation of no improvement. |
| `run_all.py` | Runs all three scripts in sequence, producing one combined log. |
| `verify_output_companion_v1_0.txt` | Raw console output of `python3 run_all.py` (captured verbatim, item 4). |
| `ENVIRONMENT.txt` | Python / numpy / platform versions used for this run (item 4). |
| `README.md` | This report. |
| `SHA256SUMS.txt` | SHA-256 hashes of every other file in this package. |

## How to reproduce

```
python3 run_all.py
```

Requires Python 3 and numpy only (see `ENVIRONMENT.txt` for the exact versions used
here). No files from the original author release are required to run this package,
since `lrsc_operator.py` rebuilds the operator independently from the published
specification.
