"""Experimental LRSC dictionary span diagnostic.
Not a codec or a reproduction of the exhaustive K11 certificate.
"""
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np

M = 99
K_IDX = 49
A = 0.5
N = np.arange(M)
ANGLES = 2 * np.pi * K_IDX * N / M

x = 1.0 + A * np.cos(ANGLES)
left = np.roll(x, 1)
right = np.roll(x, -1)

j = x - np.minimum(np.minimum(left, x), right)
stress = 0.5 * ((x - left)**2 + (x - right)**2)

hj = np.fft.fft(j) / M
q = np.arange(M)
stencil = np.cos(2 * np.pi * q / M) - 1.0

rng = np.random.default_rng(2026)

signals = {
    "constant": np.ones(M),
    "one_tone": np.cos(2 * np.pi * 5 * N / M),
    "near_nyquist": np.cos(2 * np.pi * 49 * N / M),
    "random": rng.standard_normal(M),
    "impulse": np.eye(1, M, 0).ravel(),
}

results = []

for theta, expected_rank, expected_active in [
    (0.07, 42, 83),
    (0.08, 41, 81),
    (0.09, 40, 79),
]:
    mask = (stress > theta).astype(float)
    hm = np.fft.fft(mask) / M
    hy = np.fft.fft(mask * j) / M

    target_spectrum = stencil * hy
    V = np.zeros((50, M), dtype=np.complex128)

    V[0] = stencil * hj[0] * hm

    for r in range(1, 50):
        V[r] = stencil * (
            hj[r] * np.roll(hm, r)
            + hj[M-r] * np.roll(hm, M-r)
        )

    # Convert canonical spectral channels to spatial vectors.
    D = np.fft.ifft(V, axis=1).real.T
    target = np.fft.ifft(target_spectrum).real

    closure = float(
        np.linalg.norm(target - D.sum(axis=1))
        / np.linalg.norm(target)
    )

    U, singular_values, _ = np.linalg.svd(
        D, full_matrices=False
    )

    rank = int(np.sum(
        singular_values > singular_values[0] * 1e-10
    ))

    assert int(mask.sum()) == expected_active
    assert rank == expected_rank
    assert closure < 1e-10

    basis = U[:, :rank]

    def projection_error(signal):
        reconstructed = basis @ (basis.T @ signal)
        return float(
            np.linalg.norm(signal - reconstructed)
            / np.linalg.norm(signal)
        )

    errors = {
        name: projection_error(signal)
        for name, signal in signals.items()
    }
    errors["LRSC_fixed_target"] = projection_error(target)

    # An exact diagnostic of the missing DC component.
    assert abs(errors["constant"] - 1.0) < 1e-8

    result = {
        "theta": theta,
        "active_nodes": int(mask.sum()),
        "dictionary_rank": rank,
        "full_channel_closure_error": closure,
        "projection_error": errors,
        "max_dictionary_column_mean": float(
            np.max(np.abs(np.mean(D, axis=0)))
        ),
    }

    if theta == 0.08:
        witness = [
            0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49
        ]

        selected = D[:, witness]

        unit_reconstruction = np.sum(selected, axis=1)

        fitted_coefficients = np.linalg.lstsq(
            selected, target, rcond=1e-12
        )[0]

        fitted_reconstruction = (
            selected @ fitted_coefficients
        )

        result["K11_unit_weight_error"] = float(
            np.linalg.norm(target - unit_reconstruction)
            / np.linalg.norm(target)
        )

        result["K11_fitted_weight_error"] = float(
            np.linalg.norm(target - fitted_reconstruction)
            / np.linalg.norm(target)
        )

    results.append(result)

report = {
    "experiment": "LRSC_v1_dictionary_span",
    "scope": (
        "Floating-point exploratory diagnostic; "
        "not a codec or a mathematical certificate"
    ),
    "python": sys.version,
    "numpy": np.__version__,
    "platform": platform.platform(),
    "script_sha256": hashlib.sha256(
        Path(__file__).read_bytes()
    ).hexdigest(),
    "results": results,
}

destination = Path(r"D:\2111\results\v1\span_feasibility.json")
destination.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

print(json.dumps(report, indent=2))
print("\nPASS: canonical ranks and closure checked")
print("Saved:", destination)
