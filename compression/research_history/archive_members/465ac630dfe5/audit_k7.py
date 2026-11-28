#!/usr/bin/env python3
"""Memory-safe exhaustive K=7 audit for the stated M=99 LRSC operator.

Requires Python 3, NumPy, and a C++17 compiler (g++ by default). The search
enumerates all combinations in compiled code and never materializes them.
The result is a numerical exhaustive certificate, not an interval proof.
"""
from __future__ import annotations

import ctypes
import itertools
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

M, K_IDX, THETA, A = 99, 49, 0.08, 0.50
K_MAX = 7


class Result(ctypes.Structure):
    _fields_ = [
        ("count", ctypes.c_uint64),
        ("best", ctypes.c_double),
        ("second", ctypes.c_double),
        ("best_indices", ctypes.c_int * 7),
        ("second_indices", ctypes.c_int * 7),
    ]


def operator_arrays():
    i = np.arange(M)
    k = 2.0 * np.pi * K_IDX / M
    x = 1.0 + A * np.cos(k * i)
    left, right = np.roll(x, 1), np.roll(x, -1)
    j = x - np.minimum(np.minimum(left, x), right)
    stress = 0.5 * ((x - left) ** 2 + (x - right) ** 2)
    mask = (stress > THETA).astype(float)

    hm = np.fft.fft(mask) / M
    hj = np.fft.fft(j) / M
    hy = np.fft.fft(mask * j) / M
    q = np.arange(M)
    stencil = np.cos(2.0 * np.pi * q / M) - 1.0
    target = stencil * hy
    norm_target = np.linalg.norm(target)

    # Rows V_r are the displayed scalar DC channel and conjugate-balanced
    # channel pairs, in the same normalized DFT convention as target.
    V = np.zeros((M // 2 + 1, M), dtype=np.complex128)
    V[0] = stencil * (hj[0] * np.roll(hm, 0))
    for r in range(1, M // 2 + 1):
        rc = M - r
        V[r] = stencil * (
            hj[r] * np.roll(hm, r) + hj[rc] * np.roll(hm, rc)
        )

    closure = np.linalg.norm(target - V.sum(axis=0)) / norm_target
    # The norm on C^M equals the real dot product on concatenated real/imag.
    E = np.concatenate((target.real, target.imag))
    R = np.concatenate((V.real, V.imag), axis=1)
    c = float(E @ E)
    f = np.asarray(-2.0 * (R @ E), dtype=np.float64)
    gram = np.asarray(R @ R.T, dtype=np.float64)
    return x, j, mask, target, V, norm_target, closure, c, f, gram


def direct_error(target, V, norm_target, subset):
    residual = target - np.sum(V[list(subset)], axis=0)
    return float(np.linalg.norm(residual) / norm_target)


def main():
    source = Path(__file__).with_name("k7_exhaustive.cpp")
    lib_path = Path(__file__).with_name("k7_exhaustive.so")
    compiler = os.environ.get("CXX", "g++")
    subprocess.run(
        [compiler, "-O3", "-std=c++17", "-shared", "-fPIC", str(source), "-o", str(lib_path)],
        check=True,
    )
    lib = ctypes.CDLL(str(lib_path))
    lib.exhaustive_k7.argtypes = [ctypes.c_int,
        ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double), ctypes.c_double]
    lib.exhaustive_k7.restype = Result

    _, _, mask, target, V, norm_target, closure, c, f, gram = operator_arrays()
    f_c = f.ctypes.data_as(ctypes.POINTER(ctypes.c_double))
    q_c = gram.ctypes.data_as(ctypes.POINTER(ctypes.c_double))
    results = {}
    for cardinality in range(1, K_MAX + 1):
        found = lib.exhaustive_k7(cardinality, f_c, q_c, c)
        best = tuple(int(found.best_indices[t]) for t in range(cardinality))
        second = tuple(int(found.second_indices[t]) for t in range(cardinality))
        best_direct = direct_error(target, V, norm_target, best)
        second_direct = direct_error(target, V, norm_target, second)
        expected = math.comb(50, cardinality)
        print(f"K={cardinality}: expected={expected}; visited={found.count}; best_subset={best}; direct_error={best_direct:.17g}; second_error={second_direct:.17g}; threshold_pass={best_direct <= 0.001}")
        if found.count != expected:
            raise SystemExit(f"FAIL at K={cardinality}: enumerated {found.count}, expected {expected}")
        if abs(best_direct - math.sqrt(max(0.0, found.best)) / norm_target) > 2e-12:
            raise SystemExit(f"FAIL at K={cardinality}: direct-vector check disagrees with Gram score")
        results[cardinality] = (best_direct, best, found)

    found = results[7][2]
    best = results[7][1]
    best_direct = results[7][0]
    second = tuple(int(found.second_indices[t]) for t in range(7))
    second_direct = direct_error(target, V, norm_target, second)
    claimed_a = (0, 1, 2, 46, 47, 48, 49)
    claimed_b = (0, 1, 3, 46, 47, 48, 49)
    archived = (0, 1, 45, 46, 47, 48, 49)

    print("LRSC K=7 MEMORY-SAFE EXHAUSTIVE AUDIT")
    print(f"M={M}; k_idx={K_IDX}; theta={THETA}; A={A}; channels=50; N_act={int(mask.sum())}")
    print(f"closure_relative={closure:.17g}")
    print(f"K7_combinations_expected={math.comb(50, 7)}; K7_combinations_visited={found.count}")
    print(f"global_min_subset={best}; quadratic_squared_residual={found.best:.17g}")
    print(f"global_min_direct_error={best_direct:.17g}; percent={100*best_direct:.15g}%")
    print(f"second_subset={second}; second_direct_error={second_direct:.17g}")
    print(f"quadratic_objective_gap={found.second-found.best:.17g}")
    for label, subset in [("Google_claim_A", claimed_a), ("Google_claim_B", claimed_b), ("archived_v1_0", archived)]:
        print(f"{label}_subset={subset}; direct_error={direct_error(target,V,norm_target,subset):.17g}")
    print(f"threshold_0.001_pass={best_direct <= 0.001}")
    print("STATUS=PASS (all subsets for K=1..7 enumerated; finite-precision numerical certificate only)")


if __name__ == "__main__":
    main()
