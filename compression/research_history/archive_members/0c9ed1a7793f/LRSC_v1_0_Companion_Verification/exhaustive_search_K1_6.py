"""
Companion item 1: independent EXHAUSTIVE global search over all size-K subsets of the
50 channels, for K = 1..6, using this package's own operator rebuild.

Evidence class: independently exhaustive global verification (every possible subset of
each size is scored; the reported minimizer is the true global optimum for that K,
subject only to floating-point arithmetic).
"""
import itertools
import time
from math import comb

from lrsc_operator import build, residual

K_RANGE = range(1, 7)

if __name__ == "__main__":
    state = build()
    print("=== Independent exhaustive global search, K=1..6 ===")
    for K in K_RANGE:
        n_subsets = comb(50, K)
        t0 = time.time()
        best_S, best_e = None, float("inf")
        for S in itertools.combinations(range(50), K):
            e = residual(state, S)
            if e < best_e:
                best_e, best_S = e, S
        dt = time.time() - t0
        print(f"K={K}: searched {n_subsets:,} subsets in {dt:.1f}s -> "
              f"global optimum {best_S}, residual={best_e:.17g}")
