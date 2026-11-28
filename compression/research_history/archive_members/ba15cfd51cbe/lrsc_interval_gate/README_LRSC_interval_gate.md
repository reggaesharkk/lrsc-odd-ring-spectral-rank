# LRSC fixed-point interval gate

Research benchmark: Prince Upadhyay, LRSC v1.1.1, \(M=99\), \(k=49\), \(\theta=0.08\), \(A=0.5\). This is a new exploratory verification companion; the frozen releases remain unchanged.

Run `python3 lrsc_interval_certificate.py` from this package directory. Requires Python 3 and NumPy. The `source/` directory contains the archived v1.1.1 operator source and recorded exhaustive log used for comparison. The verifier does not compile or rerun its exhaustive search.

The verifier builds rational fixed-point intervals at scale \(10^{35}\). It encloses \(\pi\) using Machin's identity and alternating arctangent series, encloses sine and cosine by Taylor series with a proven remainder less than one grid unit, propagates outward-rounded integer intervals through the mask, DFT, channel construction and Gram coefficients, then compares the true enclosures to the exact rational values of the archived double coefficients. It independently bounds the directly reconstructed \(K=10\) selected subset and the explicit \(K=11\) witness. The latter **provably passes** relative residual \(0.001\) within the stated mathematical model.

The script also checks all ten cardinality counts and displayed minima in the **archived** log against a conservative numerical margin. This check is conditional on faithful execution of the archived exhaustive program and on a search score error smaller than \(10^{-9}\). It is not a new certified exhaustive search. Counts alone do not prove coverage; the lexicographic recursion in `source/exhaustive_search.cpp` must be reviewed for exactly-once traversal. A formal certificate for \(K_{0.001}=11\) still needs a verified exhaustive execution or a separately audited integer/interval branch-and-bound certificate, plus an explicit search arithmetic proof. The `all_K_le_10_certified_exclusion` field therefore remains `false`.

The output JSON records interval endpoints as **scaled integers**, so the critical comparisons can be reproduced without rounding decimal displays. The scalar widths shown as floats are diagnostics only; assertions and the witness test operate on integers or exact rational fractions.
