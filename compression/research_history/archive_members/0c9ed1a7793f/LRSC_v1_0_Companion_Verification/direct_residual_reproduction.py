"""
Companion item 5: independent direct reproduction of the release's headline numbers,
using this package's own operator rebuild (lrsc_operator.py), not the author's script.

Reproduces: N_act, full-channel closure error, and the K=1..11 residuals from the
author's recorded subset ledger (the subset *identities* are taken from the release;
the *residual values* are computed independently here).
"""
from lrsc_operator import build, residual, closure_error

RECORDED_LEDGER = {
    1: (49,),
    2: (48, 49),
    3: (0, 1, 49),
    4: (0, 1, 48, 49),
    5: (0, 1, 3, 48, 49),
    6: (0, 1, 46, 47, 48, 49),
    7: (0, 1, 45, 46, 47, 48, 49),
    8: (0, 1, 44, 45, 46, 47, 48, 49),
    9: (0, 1, 43, 44, 45, 46, 47, 48, 49),
    10: (0, 1, 42, 43, 44, 45, 46, 47, 48, 49),
    11: (0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49),
}
THRESHOLD = 0.001

if __name__ == "__main__":
    state = build()
    print("=== Independent direct reproduction (companion script, not the author's) ===")
    print("N_act =", state["N_act"])
    print("closure_error =", format(closure_error(state), ".17g"))
    for K, S in RECORDED_LEDGER.items():
        e = residual(state, S)
        print(f"K={K:2d} subset={S} residual={e:.17g} "
              f"{'PASS' if e <= THRESHOLD else 'FAIL'}")
    e10 = residual(state, RECORDED_LEDGER[10])
    e11 = residual(state, RECORDED_LEDGER[11])
    assert state["N_act"] == 81
    assert closure_error(state) < 1e-14
    assert e10 > THRESHOLD
    assert e11 <= THRESHOLD
    print(f"CONFIRMED: K10 residual {e10:.17g} > {THRESHOLD}; "
          f"K11 residual {e11:.17g} <= {THRESHOLD}.")
