"""LRSC operator-output V3-P0 scoping diagnostic.

Reuses historical Phase II v2 development data.
Does not generate fresh datasets or final-test data.
Not a compression codec.
"""
import csv
import hashlib
import json
import sys
import traceback
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
OLD = ROOT / "results/phase2_v2/p3e"
P1 = ROOT / "results/phase2_v2/p1"
OUT = ROOT / "results/lrsc_operator_output_v3/p0"

M = 99
THETA = 0.08


def sha(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def stencil(z):
    return (
        0.5*(np.roll(z, 1)+np.roll(z, -1))
        - z
    )


def masked_preimage(x):
    left = np.roll(x, 1)
    right = np.roll(x, -1)

    j = x - np.minimum(
        np.minimum(left, x), right
    )

    stress = 0.5*(
        (x-left)**2 + (x-right)**2
    )

    mask = stress > THETA

    return mask*j, mask


def recover_from_output_only(y):
    """Recover zero-majority sparse z from y=L(z).

    L has constant vectors in its nullspace.
    Setting the median to zero resolves that gauge
    when more than half the true z entries are zero.
    """
    spectrum = np.fft.fft(y)

    q = np.arange(M)
    eigenvalue = np.cos(2*np.pi*q/M)-1.0

    coefficients = np.zeros(M, dtype=complex)

    coefficients[1:] = (
        spectrum[1:]/eigenvalue[1:]
    )

    zero_mean_z = np.fft.ifft(coefficients).real

    return zero_mean_z - np.median(zero_mean_z)


def main():
    data_path = P1/"development_windows_v2.npy"
    index_path = P1/"development_index_v2.json"

    index = json.loads(
        index_path.read_text(encoding="utf-8-sig")
    )
    previous = json.loads(
        (OLD/"p3e_summary.json")
        .read_text(encoding="utf-8-sig")
    )

    if sha(data_path) != index["data_sha256"]:
        raise RuntimeError("Development data changed")

    with (OLD/"p3e_cases.csv").open(
        newline="", encoding="utf-8-sig"
    ) as f:
        old_cases = list(csv.DictReader(f))

    data = np.load(data_path, allow_pickle=False)

    assert data.shape == (96, 99)
    assert len(index["rows"]) == len(old_cases) == 96
    assert previous["final_test_windows_evaluated"] == 0

    rows = []

    for i, x in enumerate(data):
        record = index["rows"][i]
        old = old_cases[i]

        assert record["index"] == i
        assert int(old["index"]) == i
        assert record["family"] == old["family"]

        z, mask = masked_preimage(x)

        # Direct spatial calculation.
        y = stencil(z)

        # Original LRSC spectral-stencil calculation.
        q = np.arange(M)
        eigenvalue = np.cos(2*np.pi*q/M)-1.0

        y_spectral = np.fft.ifft(
            eigenvalue*np.fft.fft(z)
        ).real

        identity_difference = float(
            np.max(np.abs(y-y_spectral))
        )

        if identity_difference > 1e-10:
            raise AssertionError(
                f"Spectral/stencil mismatch: {i}"
            )

        # Important: recovery uses y only, not x or z.
        recovered = recover_from_output_only(y)

        recovered_output = stencil(recovered)

        y_norm = float(np.linalg.norm(y))
        z_norm = float(np.linalg.norm(z))

        output_error = float(
            np.linalg.norm(y-recovered_output)
        )

        if y_norm > 1e-12:
            output_error /= y_norm

        preimage_error = float(
            np.linalg.norm(z-recovered)
        )

        if z_norm > 1e-12:
            preimage_error /= z_norm

        s = int(np.count_nonzero(z))

        # Median recovery is only asserted where the
        # actual preimage has a strict zero majority.
        majority_sparse = s < M/2

        if majority_sparse:
            if output_error > 1e-8:
                raise AssertionError(
                    f"Source-blind output recovery failed: {i}"
                )
            if preimage_error > 1e-8:
                raise AssertionError(
                    f"Sparse preimage recovery failed: {i}"
                )

        nonzero_target = y_norm > 1e-12

        if nonzero_target != (
            old["target_nonzero"].lower() == "true"
        ):
            raise AssertionError(
                f"P3E target classification mismatch: {i}"
            )

        if int(old["stress_active_nodes"]) != int(mask.sum()):
            raise AssertionError(
                f"P3E stress-mask mismatch: {i}"
            )

        threshold = max(
            1e-12,
            1e-10*float(np.max(np.abs(y)))
        )

        output_support = int(np.count_nonzero(
            np.abs(y) > threshold
        ))

        if output_support > 3*s:
            raise AssertionError(
                "Three-site support bound failed"
            )

        rows.append({
            "index": i,
            "family": record["family"],
            "seed": record["seed"],
            "step": record["step"],
            "nonzero_target": nonzero_target,
            "stress_active_nodes": int(mask.sum()),
            "sparse_preimage_nonzeros": s,
            "operator_output_nonzeros": output_support,
            "zero_majority_preimage": majority_sparse,
            "spectral_identity_max_difference": (
                identity_difference
            ),
            "source_blind_output_error": output_error,
            "source_blind_preimage_error": preimage_error,
        })

    assert len(rows) == 96

    zero_cases = sum(
        not r["nonzero_target"] for r in rows
    )
    nonzero_cases = len(rows)-zero_cases

    if (zero_cases, nonzero_cases) != (84, 12):
        raise AssertionError(
            "Historical P3E counts do not match"
        )

    with (OUT/"stencil_cases.csv").open(
        "x", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    active = [r for r in rows if r["nonzero_target"]]

    report = {
        "status": "V3_P0_SCOPING_ONLY",
        "historical_development_cases": 96,
        "new_development_cases": 0,
        "final_test_cases_evaluated": 0,
        "zero_operator_outputs": zero_cases,
        "nonzero_operator_outputs": nonzero_cases,
        "spectral_spatial_identity_passed": True,
        "zero_majority_cases": sum(
            r["zero_majority_preimage"] for r in rows
        ),
        "nonzero_case_mean_preimage_nonzeros": float(
            np.mean([
                r["sparse_preimage_nonzeros"]
                for r in active
            ])
        ),
        "nonzero_case_mean_output_nonzeros": float(
            np.mean([
                r["operator_output_nonzeros"]
                for r in active
            ])
        ),
        "maximum_source_blind_output_error": max(
            r["source_blind_output_error"] for r in rows
        ),
        "maximum_source_blind_preimage_error": max(
            r["source_blind_preimage_error"] for r in rows
        ),
        "source_sha256": sha(Path(__file__)),
        "historical_data_sha256": sha(data_path),
        "scope": (
            "Algebraic and numerical feasibility only. "
            "No quantized coefficients, serialized file "
            "sizes, or codec superiority established."
        ),
        "next_required_controls": [
            "Zero-output baseline",
            "Direct sparse output coding",
            "Sparse preimage coding",
            "FP16/FP32 and Zstandard",
            "Independent decoder",
            "Nondegenerate prospective evaluation data",
            "Complete index and coefficient byte accounting"
        ],
    }

    (OUT/"stencil_summary.json").write_text(
        json.dumps(report, indent=2)+"\n",
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nPASS: V3-P0 SPARSE-STENCIL SCOPING")
    print("Historical development cases: 96")
    print("New final-test cases evaluated: 0")
    print("Compression codec: NOT IMPLEMENTED")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
