# LRSC exhaustive subset audit, cardinalities 1–7

## Scope

This bundle independently enumerates every subset of the 50 displayed LRSC
channels for each exact cardinality from 1 through 7 at the locked benchmark
`M=99`, `k_idx=49`, `theta=0.08`, `A=0.50`. It does not search cardinality 8.
It does not modify or replace any frozen LRSC release.

The operator is implemented from the displayed definitions:

* `j_i = X_i - min(X_{i-1}, X_i, X_{i+1})`;
* `m_i = 1[C_i > theta]`, with
  `C_i = ((X_i-X_{i-1})^2 + (X_i-X_{i+1})^2)/2`;
* `Y_i=m_i*j_i` and `target_q=(cos(2*pi*q/M)-1)*FFT(Y)_q/M`;
* channel 0 uses the scalar `hat_j[0]`; channels 1–49 use the
  conjugate-balanced pair `hat_j[r]*hat_m[q-r] + hat_j[M-r]*hat_m[q-(M-r)]`.

Forward transforms use NumPy's convention `FFT(x)/M`. The search forms the
real Gram matrix of the 50 complex channel vectors and enumerates combinations
recursively in C++17. It does not allocate a combinations table. Each reported
minimum and runner-up is recomputed from the original complex vectors in
Python after the compiled exhaustive scan.

## Reproduce

Run from this directory:

```sh
python3 audit_k7.py
```

Requirements: Python 3, NumPy, and `g++` (or set `CXX` to a C++17 compiler).
The script compiles `k7_exhaustive.cpp` to a temporary shared object next to
itself. The shared object is generated output and is not included in the source
bundle.

## Result

All cardinalities 1–7 were enumerated, with the expected combination counts.
The global minimum at cardinality 7 is
`{0,1,45,46,47,48,49}`, whose independently recomputed relative residual is
`0.001735356145187642` (0.1735356145%). It exceeds the `0.001` target.
The direct residual for the disputed subset `{0,1,2,46,47,48,49}` is
`0.0029954427926693612`, not `0.001712404512`.

Therefore, for this operator and these parameters, the exhaustive finite-
precision calculation finds no qualifying subset of size at most 7. Including
the empty subset (relative residual 1), this supports `K_{0.001} >= 8` as a
double-precision exhaustive numerical result.

## Evidence status and limitations

This is a complete enumeration with direct-vector spot checks of the minima.
It is not an interval-arithmetic, rational, or formally verified floating-point
certificate. The quadratic scores and direct residuals use IEEE double
precision. The runner-up margin and independent direct recomputation are
reported to expose score separation, but this bundle does not provide a
machine-checked bound on every floating-point rounding error. It also does not
establish a result for other ring sizes, thresholds, amplitudes, or operators.

The Drive folder “Google and gpt history” was inspected: its first 100 listed
items are screenshots (23 JPEG and 77 PNG), not executable code or a text run
log. The screenshots provide conversational history, not reproducibility
source. The archived v1.0 K=7 record names the same winner and residual as this
independent run; this bundle does not rely on that record for the search.
