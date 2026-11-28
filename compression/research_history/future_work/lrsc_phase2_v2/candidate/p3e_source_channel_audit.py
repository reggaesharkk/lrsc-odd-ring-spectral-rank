"""P3E: source-dependent LRSC channel audit.

Numerical diagnostic only, not a compression codec.
Uses Phase II v2 development signals exclusively.
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
V2 = ROOT / "future_work/lrsc_phase2_v2"
P1 = ROOT / "results/phase2_v2/p1"
OUT = ROOT / "results/phase2_v2/p3e"

M = 99
STRESS_THETA = 0.08
WITNESS = (0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49)


def sha(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def lrsc_channels(x):
    """Original LRSC formula applied to a supplied source."""
    x = np.asarray(x, dtype=np.float64)

    if x.shape != (M,) or not np.isfinite(x).all():
        raise ValueError("Expected 99 finite samples")

    left = np.roll(x, 1)
    right = np.roll(x, -1)

    j = x - np.minimum(
        np.minimum(left, x), right
    )

    stress = 0.5 * (
        (x-left)**2 + (x-right)**2
    )
    mask = (stress > STRESS_THETA).astype(float)

    hm = np.fft.fft(mask) / M
    hj = np.fft.fft(j) / M
    hy = np.fft.fft(mask*j) / M

    q = np.arange(M)
    stencil = np.cos(2*np.pi*q/M) - 1.0

    target = stencil * hy

    V = np.zeros((50, M), dtype=np.complex128)
    V[0] = stencil * hj[0] * hm

    for r in range(1, 50):
        V[r] = stencil * (
            hj[r] * np.roll(hm, r)
            + hj[M-r] * np.roll(hm, M-r)
        )

    return target, V, mask, stress


def fixed_mean_counterexample():
    """Two distinct equal-mean signals with zero LRSC output."""
    n = np.arange(M)

    a = 1 + 0.01*np.cos(2*np.pi*7*n/M)
    b = 1 + 0.01*np.sin(2*np.pi*7*n/M)

    ya, _, ma, sa = lrsc_channels(a)
    yb, _, mb, sb = lrsc_channels(b)

    distance = float(np.linalg.norm(a-b))

    assert distance > 0.01
    assert abs(float(a.mean()-b.mean())) < 1e-12

    assert np.count_nonzero(ma) == 0
    assert np.count_nonzero(mb) == 0

    assert np.linalg.norm(ya) < 1e-12
    assert np.linalg.norm(yb) < 1e-12

    return {
        "distinct_input_l2_distance": distance,
        "difference_between_means": float(
            abs(a.mean()-b.mean())
        ),
        "first_max_stress": float(sa.max()),
        "second_max_stress": float(sb.max()),
        "first_target_norm": float(np.linalg.norm(ya)),
        "second_target_norm": float(np.linalg.norm(yb)),
        "same_operator_output": True,
    }


def main():
    data_path = P1 / "development_windows_v2.npy"
    index_path = P1 / "development_index_v2.json"

    metadata = json.loads(
        index_path.read_text(encoding="utf-8-sig")
    )
    contract = json.loads(
        (V2/"EXPERIMENT_CONTRACT_v2.json")
        .read_text(encoding="utf-8-sig")
    )

    if sha(data_path) != metadata["data_sha256"]:
        raise RuntimeError("Development data hash mismatch")

    if contract["generate_final_test_now"] is not False:
        raise RuntimeError("Final-test gate mismatch")

    data = np.load(data_path, allow_pickle=False)

    assert data.shape == (96, 99)
    assert len(metadata["rows"]) == 96

    rows = []

    for i, x in enumerate(data):
        info = metadata["rows"][i]
        assert info["index"] == i

        target, channels, mask, stress = lrsc_channels(x)

        closure = float(np.linalg.norm(
            target - channels.sum(axis=0)
        ))

        if closure > 1e-10:
            raise AssertionError(
                f"Channel closure failed: {i}"
            )

        shifted, _, _, _ = lrsc_channels(x + 0.5)

        shift_difference = float(np.max(
            np.abs(target-shifted)
        ))

        if shift_difference > 1e-10:
            raise AssertionError(
                f"Constant-shift invariance failed: {i}"
            )

        target_norm = float(np.linalg.norm(target))
        target_is_nonzero = target_norm > 1e-12

        # The original fixed-instance K11 witness is
        # applied only as an exploratory comparison.
        # No certification transfers to new sources.
        if target_is_nonzero:
            witness_error = float(
                np.linalg.norm(
                    target - channels[list(WITNESS)].sum(axis=0)
                ) / target_norm
            )
        else:
            witness_error = None

        rows.append({
            "index": i,
            "seed": info["seed"],
            "step": info["step"],
            "family": info["family"],
            "stress_active_nodes": int(mask.sum()),
            "maximum_stress": float(stress.max()),
            "target_norm": target_norm,
            "target_nonzero": target_is_nonzero,
            "channel_closure_absolute": closure,
            "constant_shift_difference": shift_difference,
            "k11_target_error": witness_error,
        })

    assert len(rows) == 96

    with (OUT/"p3e_cases.csv").open(
        "x", encoding="utf-8", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    families = {}

    for family in contract["families"]:
        group = [
            r for r in rows if r["family"] == family
        ]
        nonzero = [
            r for r in group if r["target_nonzero"]
        ]

        families[family] = {
            "windows": len(group),
            "windows_with_active_stress_mask": sum(
                r["stress_active_nodes"] > 0 for r in group
            ),
            "mean_active_stress_nodes": float(np.mean([
                r["stress_active_nodes"] for r in group
            ])),
            "nonzero_operator_targets": len(nonzero),
            "k11_passing_operator_targets": sum(
                r["k11_target_error"] <= 0.001
                for r in nonzero
            ),
            "mean_k11_error_on_nonzero_targets": (
                float(np.mean([
                    r["k11_target_error"] for r in nonzero
                ]))
                if nonzero else None
            ),
        }

    report = {
        "status": "P3E_DIAGNOSTIC_NOT_CODEC",
        "development_windows": len(rows),
        "final_test_windows_evaluated": 0,
        "original_lrsc_stress_threshold": STRESS_THETA,
        "phase2_v2_transport_gate_threshold": 0.06,
        "channel_closure_verified": True,
        "constant_shift_invariance_verified": True,
        "fixed_mean_noninjectivity_counterexample": (
            fixed_mean_counterexample()
        ),
        "family_results": families,
        "source_sha256": sha(Path(__file__)),
        "development_data_sha256": sha(data_path),
        "limitations": [
            "No encoded bitstream",
            "No input reconstruction from LRSC output",
            "Source-dependent dictionary unavailable to an ordinary decoder unless represented or transmitted",
            "Original K11 certificate does not transfer to arbitrary inputs",
            "Zero operator targets are not counted as successful relative-error approximations"
        ],
    }

    (OUT/"p3e_summary.json").write_text(
        json.dumps(report, indent=2)+"\n",
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nPASS: P3E 96 DEVELOPMENT WINDOWS")
    print("Final holdout evaluated: 0")
    print("P3 candidate: NOT FROZEN")


if __name__ == "__main__":
    main()
