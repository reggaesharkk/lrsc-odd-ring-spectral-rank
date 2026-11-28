#!/usr/bin/env python3
"""Independent numerical audit of the locked LRSC one-step formulas.

This is a floating-point implementation check, not an interval proof. It does
not modify or replace the frozen LRSC v1.1 or v1.2 releases.
"""
from __future__ import annotations

import math
import numpy as np


M = 99
K_IDX = 49
THETA = 0.08
AMPLITUDES = (0.1415, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50)
ABS_TOL = 2e-12


def build_state(A: float):
    i = np.arange(M)
    kappa = 2.0 * np.pi * K_IDX / M
    X = 1.0 + A * np.cos(kappa * i)
    left, right = np.roll(X, 1), np.roll(X, -1)
    j = X - np.minimum(np.minimum(left, X), right)
    stress = 0.5 * ((X - left) ** 2 + (X - right) ** 2)
    mask = (stress > THETA).astype(float)
    Y = mask * j

    # Normalized forward DFT convention: xhat[q] = (1/M) sum_i x[i] exp(-2 pi i q i/M).
    mhat = np.fft.fft(mask) / M
    jhat = np.fft.fft(j) / M
    yhat = np.fft.fft(Y) / M
    q = np.arange(M)
    stencil = np.cos(2.0 * np.pi * q / M) - 1.0
    return i, kappa, X, j, stress, mask, Y, mhat, jhat, yhat, stencil


def direct_normalized_convolution(mhat: np.ndarray, jhat: np.ndarray) -> np.ndarray:
    """For normalized forward DFTs, (m*j)hat[q] = sum_r mhat[q-r] jhat[r]."""
    return np.array([
        sum(mhat[(q - r) % M] * jhat[r] for r in range(M))
        for q in range(M)
    ])


def centered_dirichlet_mask(mask: np.ndarray) -> tuple[np.ndarray, int, int, int]:
    """Predict mask DFT via s=(2*k_idx*i mod M), for a centered odd block."""
    a = (2 * K_IDX) % M
    if math.gcd(a, M) != 1:
        raise ValueError("The modular phase map is not a permutation for these inputs.")
    b = pow(a, -1, M)
    n_active = int(mask.sum())
    if n_active % 2 != 1:
        raise AssertionError(f"Expected a centered odd phase block; got N_act={n_active}.")
    L = (n_active - 1) // 2
    i = np.arange(M)
    phase = (a * i) % M
    centered_phase = (phase + M // 2) % M - M // 2
    expected_mask = (np.abs(centered_phase) <= L).astype(float)
    if not np.array_equal(expected_mask, mask):
        raise AssertionError("Threshold mask is not the predicted centered modular block.")

    predicted = np.empty(M, dtype=float)
    for q in range(M):
        ell = (q * b) % M
        predicted[q] = (
            n_active / M if ell == 0
            else math.sin(n_active * math.pi * ell / M)
            / (M * math.sin(math.pi * ell / M))
        )
    return predicted, a, b, L


def audit_amplitude(A: float) -> dict[str, float | int]:
    i, kappa, X, j, stress, mask, Y, mhat, jhat, yhat, stencil = build_state(A)
    n_active = int(mask.sum())
    norm_exact = float(np.linalg.norm(stencil * yhat))

    # One-step map in physical coordinates and its normalized DFT.
    X_after = X - Y + 0.5 * np.roll(Y, 1) + 0.5 * np.roll(Y, -1)
    delta_hat_direct = np.fft.fft(X_after - X) / M
    delta_hat_stencil = stencil * yhat

    # Independently evaluate normalized product convolution.
    yhat_from_convolution = direct_normalized_convolution(mhat, jhat)

    # Conjugate-balanced channel rows, indexed 0..49.
    channels = np.zeros((M // 2 + 1, M), dtype=complex)
    channels[0] = stencil * (jhat[0] * mhat)
    for r in range(1, M // 2 + 1):
        channels[r] = stencil * (
            jhat[r] * np.roll(mhat, r)
            + jhat[M - r] * np.roll(mhat, M - r)
        )

    dirichlet, a, b, L = centered_dirichlet_mask(mask)
    carrier = (
        jhat[K_IDX] * np.roll(mhat, K_IDX)
        + jhat[M - K_IDX] * np.roll(mhat, M - K_IDX)
    )
    delta_hat_carrier = stencil * carrier
    epsilon = (
        float(np.linalg.norm(delta_hat_stencil - delta_hat_carrier) / norm_exact)
        if norm_exact > 0.0 else math.nan
    )
    total_power = float(np.sum(np.abs(jhat) ** 2))
    carrier_power = float(abs(jhat[K_IDX]) ** 2 + abs(jhat[M - K_IDX]) ** 2)
    ac_power = float(np.sum(np.abs(jhat[1:]) ** 2))

    carrier_excluded = np.ones(M, dtype=bool)
    carrier_excluded[[0, K_IDX, M - K_IDX]] = False
    magnitudes = np.abs(delta_hat_stencil).copy()
    magnitudes[~carrier_excluded] = -1.0
    dominant_noncarrier_q = int(np.argmax(magnitudes))

    return {
        "A": A,
        "N_act": n_active,
        "f_act": n_active / M,
        "rho_all": carrier_power / total_power if total_power else math.nan,
        "rho_AC": carrier_power / ac_power if ac_power else math.nan,
        "epsilon_carrier": epsilon,
        "dominant_noncarrier_q": dominant_noncarrier_q,
        "modular_a": a,
        "modular_b": b,
        "phase_half_width_L": L,
        "closure_channels": float(
            np.linalg.norm(delta_hat_stencil - channels.sum(axis=0)) / norm_exact
        ) if norm_exact else math.nan,
        "closure_spatial_vs_stencil": float(
            np.linalg.norm(delta_hat_direct - delta_hat_stencil)
            / max(np.linalg.norm(delta_hat_direct), np.finfo(float).tiny)
        ),
        "convolution_abs_error": float(np.max(np.abs(yhat_from_convolution - yhat))),
        "dirichlet_abs_error": float(np.max(np.abs(dirichlet - mhat))),
    }


def main() -> None:
    alpha = math.pi / M
    kappa = 2.0 * math.pi * K_IDX / M
    onset = math.sqrt(THETA) / (1.0 - math.cos(kappa))

    # The sampled all-active boundary follows from min_i C_i(A=1); strict >
    # means all nodes activate only for A strictly greater than this value.
    i = np.arange(M)
    X_unit = np.cos(kappa * i)
    left_unit, right_unit = np.roll(X_unit, 1), np.roll(X_unit, -1)
    stress_unit = 0.5 * (
        (X_unit - left_unit) ** 2 + (X_unit - right_unit) ** 2
    )
    all_active_boundary = math.sqrt(THETA / float(np.min(stress_unit)))

    print("LRSC ONE-STEP FORMULA AUDIT v0.1")
    print(f"M={M}; k_idx={K_IDX}; theta={THETA}; channels={M // 2 + 1}")
    print("DFT=normalized forward; product convolution has no extra 1/M")
    print(f"A_on_locked={onset:.12f}")
    print(f"A_all_finite_sampled_boundary={all_active_boundary:.12f}")
    print("A       N_act f_act(%) rho_all(%) rho_AC(%) epsilon_carrier(%) dom_q closure_channels conv_abs dirichlet_abs")

    rows = [audit_amplitude(A) for A in AMPLITUDES]
    for row in rows:
        print(
            f"{row['A']:.4f} {row['N_act']:5d} {100*row['f_act']:9.3f} "
            f"{100*row['rho_all']:10.6f} {100*row['rho_AC']:9.6f} "
            f"{100*row['epsilon_carrier']:18.9f} {row['dominant_noncarrier_q']:5d} "
            f"{row['closure_channels']:.3e} {row['convolution_abs_error']:.3e} "
            f"{row['dirichlet_abs_error']:.3e}"
        )

    baseline = audit_amplitude(0.50)
    assert baseline["N_act"] == 81
    assert abs(baseline["closure_channels"]) < ABS_TOL
    assert abs(baseline["closure_spatial_vs_stencil"]) < ABS_TOL
    assert baseline["convolution_abs_error"] < ABS_TOL
    assert baseline["dirichlet_abs_error"] < ABS_TOL

    # Positive homogeneity of j implies amplitude-invariant normalized spectrum.
    j_reference = build_state(1.0)[3]
    rho_values = [float(row["rho_all"]) for row in rows]
    if max(rho_values) - min(rho_values) > ABS_TOL:
        raise AssertionError("Unmasked carrier power fraction changed with A>0.")
    for A in AMPLITUDES:
        j = build_state(A)[3]
        if np.max(np.abs(j / A - j_reference)) > ABS_TOL:
            raise AssertionError("Positive homogeneity j(A)=A*j(1) failed numerically.")

    # Locked near-Nyquist closed onset agrees with the sampled maximum stress.
    sampled_onset = math.sqrt(THETA / float(np.max(stress_unit)))
    assert abs(onset - sampled_onset) < ABS_TOL
    print(f"rho_all_range_pp={100*(max(rho_values)-min(rho_values)):.3e}")
    print("STATUS=PASS (floating-point verification only; not an interval proof)")


if __name__ == "__main__":
    main()
