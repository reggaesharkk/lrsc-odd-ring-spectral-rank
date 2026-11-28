"""Finite floating-point checks for the LRSC odd-ring theorem draft.

This is corroboration only; the family theorem is proved analytically.
Requires NumPy. It checks local-min closed forms and several finite ranks.
"""
from __future__ import annotations

import math
import numpy as np


def field(M: int, amplitude: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    k = (M - 1) // 2
    i = np.arange(M)
    x = 1 + amplitude * np.cos(2 * np.pi * k * i / M)
    direct = x - np.minimum(np.minimum(np.roll(x, 1), x), np.roll(x, -1))
    t = np.where(i <= k, i, i - M)
    u = np.abs(t)
    closed = np.zeros(M)
    even = (u % 2 == 0)
    closed[even & (u == 0)] = amplitude * (1 + np.cos(np.pi / M))
    nz = even & (u > 0)
    closed[nz] = amplitude * (
        np.cos(np.pi * u[nz] / M) + np.cos(np.pi * (u[nz] - 1) / M)
    )
    return direct, closed


def channel_matrix(M: int, active_orbits: set[int], amplitude: float = 1.0) -> np.ndarray:
    k = (M - 1) // 2
    _, j = field(M, amplitude)
    mask = np.array([min(i, M - i) in active_orbits for i in range(M)], dtype=float)
    jhat = np.fft.fft(j) / M
    W = np.empty((M, k + 1), dtype=float)
    W[:, 0] = (jhat[0].real * mask)
    for r in range(1, k + 1):
        W[:, r] = 2 * jhat[r].real * mask * np.cos(2 * np.pi * r * np.arange(M) / M)
    s = np.cos(2 * np.pi * np.arange(M) / M) - 1
    V = np.fft.ifft(s[:, None] * np.fft.fft(W, axis=0), axis=0).real
    return V


def numerical_rank(A: np.ndarray) -> int:
    singular = np.linalg.svd(A, compute_uv=False)
    if not len(singular) or singular[0] == 0:
        return 0
    return int(np.sum(singular > 1e-9 * singular[0]))


def main() -> None:
    rings = (9, 11, 13, 21, 51, 99, 101, 127)
    cases = 0
    for M in rings:
        direct, closed = field(M)
        error = float(np.max(np.abs(direct - closed)))
        assert error < 2e-12, (M, error)
        k = (M - 1) // 2
        p_values = sorted({1, max(1, k - 2), k})
        for p in p_values:
            active = set(range(1, p + 1))
            rank = numerical_rank(channel_matrix(M, active))
            assert rank == p, (M, p, rank)
            cases += 1
    print(f"finite local-min checks: {len(rings)} rings PASS")
    print(f"finite stencil-rank diagnostics: {cases} cases PASS")
    print("LIMIT: floating-point finite corroboration; not a proof for all odd M")


if __name__ == "__main__":
    main()
