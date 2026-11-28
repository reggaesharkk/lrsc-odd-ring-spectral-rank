"""
Companion item 2: independent 1-swap local-search verification for K = 7..11, using
this package's own operator rebuild.

Procedure, for each recorded subset S (size K) from the author's release:
  1. Start at S; compute its residual.
  2. Exhaustively try EVERY single-element substitution: for every element currently
     in S and every channel not in S, swap them and recompute the residual.
  3. If any swap strictly improves the residual, move to the best such neighbor and
     repeat from step 2 (up to a small fixed number of rounds).
  4. If no swap in a full pass improves on the current best, stop.

This checks all C(K, 1) * (50-K, 1) = K*(50-K) single-element neighbors of the
recorded subset (e.g. 7*43=301 neighbors at K=7, up to 11*39=429 at K=11).

Evidence class: independent 1-swap LOCAL verification only. No neighboring subset
(differing by one element) improved on the recorded subset, for any K in 7..11.
This is consistent with global optimality but is NOT a proof of it: a swap that
requires changing two or more elements simultaneously to find improvement would not
be found by this procedure, and only a single-element neighborhood was searched.
"""
import time

from lrsc_operator import build, residual

RECORDED = {
    7: (0, 1, 45, 46, 47, 48, 49),
    8: (0, 1, 44, 45, 46, 47, 48, 49),
    9: (0, 1, 43, 44, 45, 46, 47, 48, 49),
    10: (0, 1, 42, 43, 44, 45, 46, 47, 48, 49),
    11: (0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49),
}
MAX_ROUNDS = 3
N_CHANNELS = 50


def one_swap_local_search(state, S0, max_rounds=MAX_ROUNDS):
    S = set(S0)
    e_cur = residual(state, tuple(sorted(S)))
    n_neighbors_checked = 0
    for _ in range(max_rounds):
        improved = False
        best_swap = None
        best_e = e_cur
        for out in list(S):
            for inn in range(N_CHANNELS):
                if inn in S:
                    continue
                n_neighbors_checked += 1
                candidate = (S - {out}) | {inn}
                e = residual(state, tuple(sorted(candidate)))
                if e < best_e - 1e-15:
                    best_e, best_swap = e, candidate
                    improved = True
        if not improved:
            break
        S, e_cur = best_swap, best_e
    return tuple(sorted(S)), e_cur, n_neighbors_checked


if __name__ == "__main__":
    state = build()
    print("=== Independent 1-swap local-search verification, K=7..11 ===")
    for K, S0 in RECORDED.items():
        e0 = residual(state, S0)
        t0 = time.time()
        best_S, best_e, n_checked = one_swap_local_search(state, S0)
        dt = time.time() - t0
        changed = best_S != tuple(sorted(S0))
        print(f"K={K}: recorded={S0} residual={e0:.17g} | "
              f"neighbors checked={n_checked} | "
              f"local-search result={best_S} residual={best_e:.17g} | "
              f"improved-on-recorded={changed} | time={dt:.2f}s")
        assert not changed, f"K={K}: a 1-swap neighbor improved on the recorded subset"
    print("CONFIRMED: for K=7..11, no single-element substitution improved on the "
          "recorded subset. This is a local, not global, optimality check.")
