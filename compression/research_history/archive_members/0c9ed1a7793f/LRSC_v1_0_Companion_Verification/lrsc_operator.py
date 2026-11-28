"""
Shared operator construction for the LRSC v1.0 companion verification.

This module rebuilds the locked LRSC single-step operator exactly as specified in the
author's release (README.md / TECHNICAL_REPORT_v1_0.md), independently of the author's
verify_lrsc_certificate_v1_0.py script. It is used by both companion scripts below.

Locked baseline: M=99, k_idx=49, theta=0.08, A=0.50, 50 conjugate-balanced channels.
"""
import numpy as np

M = 99
K_IDX = 49
THETA = 0.08
A = 0.50
N_CHANNELS = 50


def build():
    i = np.arange(M)
    k = 2 * np.pi * K_IDX / M
    X = 1.0 + A * np.cos(k * i)
    left = np.roll(X, 1)
    right = np.roll(X, -1)
    j = X - np.minimum(np.minimum(left, X), right)
    Csq = 0.5 * ((X - left) ** 2 + (X - right) ** 2)
    m = (Csq > THETA).astype(float)

    hm = np.fft.fft(m) / M
    hj = np.fft.fft(j) / M
    hy = np.fft.fft(m * j) / M

    q = np.arange(M)
    stencil = np.cos(2 * np.pi * q / M) - 1
    E = stencil * hy
    n = np.linalg.norm(E)

    V = np.zeros((N_CHANNELS, M), complex)
    V[0] = stencil * (hj[0] * hm)
    for r in range(1, N_CHANNELS):
        rc = M - r
        V[r] = stencil * (hj[r] * np.roll(hm, r) + hj[rc] * np.roll(hm, rc))

    return {"X": X, "m": m, "j": j, "E": E, "n": n, "V": V, "N_act": int(m.sum())}


def residual(state, subset):
    E, n, V = state["E"], state["n"], state["V"]
    return np.linalg.norm(E - V[list(subset)].sum(axis=0)) / n


def closure_error(state):
    E, n, V = state["E"], state["n"], state["V"]
    return np.linalg.norm(E - V.sum(axis=0)) / n
