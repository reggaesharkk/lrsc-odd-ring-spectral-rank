"""P3D: original LRSC spectral-dictionary feasibility.

Development-only numerical diagnostic, not an encoded codec.

Formula reference:
reggaesharkk/lrsc-odd-ring-spectral-rank
finite-benchmark/k001-certificate/source/audit_k1_to_k10.py

The fixed-instance K11 certificate applies to its original
target and unit channel weights, not to fitted new signals.
"""
import csv
import hashlib
import json
import sys
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
V2 = ROOT / "future_work/lrsc_phase2_v2"
P1 = ROOT / "results/phase2_v2/p1"
P2 = ROOT / "results/phase2_v2/p2"
OUT = ROOT / "results/phase2_v2/p3d"

M = 99
TOL = 0.001
WITNESS = (0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49)


def sha(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def lrsc_dictionary():
    i = np.arange(M)
    x = 1.0 + 0.5*np.cos(2*np.pi*49*i/M)

    left = np.roll(x, 1)
    right = np.roll(x, -1)

    j = x - np.minimum(
        np.minimum(left, x), right
    )

    stress = 0.5*(
        (x-left)**2 + (x-right)**2
    )

    mask = (stress > 0.08).astype(float)

    hm = np.fft.fft(mask)/M
    hj = np.fft.fft(j)/M
    hy = np.fft.fft(mask*j)/M

    q = np.arange(M)
    stencil = np.cos(2*np.pi*q/M)-1.0

    target = stencil*hy

    V = np.zeros((50, M), dtype=np.complex128)

    V[0] = stencil*hj[0]*hm

    for r in range(1, 50):
        V[r] = stencil*(
            hj[r]*np.roll(hm, r)
            + hj[M-r]*np.roll(hm, M-r)
        )

    # DFT coefficients above are normalized by 1/M.
    # Convert channels back to 99 real-space samples.
    B = np.fft.ifft(M*V, axis=1).real.T
    y = np.fft.ifft(M*target).real

    closure = float(
        np.linalg.norm(B.sum(axis=1)-y)
        / np.linalg.norm(y)
    )

    witness_error = float(
        np.linalg.norm(
            B[:, WITNESS].sum(axis=1)-y
        ) / np.linalg.norm(y)
    )

    rank = int(np.linalg.matrix_rank(B))

    if rank != 41:
        raise AssertionError(
            f"Original LRSC rank mismatch: {rank}"
        )

    if closure > 1e-10:
        raise AssertionError(
            "Original LRSC channel closure failed"
        )

    if witness_error > TOL:
        raise AssertionError(
            "Original LRSC K11 witness failed"
        )

    return B, {
        "rank": rank,
        "active_mask_nodes": int(mask.sum()),
        "closure_error": closure,
        "original_k11_witness_error": witness_error,
    }


def dct_dictionary():
    n = np.arange(M)[:, None]
    k = np.arange(1, 51)[None, :]

    return np.sqrt(2/M)*np.cos(
        np.pi*(n+0.5)*k/M
    )


def omp_residual(y, dictionary, count):
    # Normalize columns for comparable pursuit scores.
    norms = np.linalg.norm(dictionary, axis=0)
    assert np.all(norms > 0)

    A = dictionary/norms[None, :]

    selected = []
    residual = y.copy()

    for _ in range(count):
        scores = np.abs(A.T @ residual)

        if selected:
            scores[selected] = -np.inf

        index = int(np.argmax(scores))

        if not np.isfinite(scores[index]):
            break

        selected.append(index)

        coefficients = np.linalg.lstsq(
            A[:, selected], y, rcond=1e-12
        )[0]

        residual = y - A[:, selected] @ coefficients

    return residual


def full_span_residual(y, dictionary):
    coefficients = np.linalg.lstsq(
        dictionary, y, rcond=1e-12
    )[0]

    return y-dictionary@coefficients


def main():
    data_path = P1/"development_windows_v2.npy"
    index_path = P1/"development_index_v2.json"
    baseline_path = P2/"p2_v2_cases.csv"

    index = json.loads(
        index_path.read_text(encoding="utf-8-sig")
    )

    baseline_report = json.loads(
        (P2/"p2_v2_summary.json")
        .read_text(encoding="utf-8-sig")
    )

    if sha(data_path) != index["data_sha256"]:
        raise AssertionError("Development data changed")

    if baseline_report["windows"] != 96:
        raise AssertionError("P2 scope mismatch")

    if baseline_report["final_test_windows_evaluated"] != 0:
        raise AssertionError("Holdout scope mismatch")

    data = np.load(data_path, allow_pickle=False)

    with baseline_path.open(
        newline="", encoding="utf-8-sig"
    ) as f:
        cases = list(csv.DictReader(f))

    assert data.shape == (96, 99)
    assert len(cases) == len(index["rows"]) == 96

    B, reference = lrsc_dictionary()
    C = dct_dictionary()

    rows = []

    for i, signal in enumerate(data):
        info = index["rows"][i]
        baseline = cases[i]

        assert info["index"] == i
        assert int(baseline["index"]) == i
        assert info["family"] == baseline["family"]

        # A separately transmitted DC value would have
        # a byte cost in any future actual codec.
        centered = signal-signal.mean()

        norm_signal = float(np.linalg.norm(signal))
        norm_centered = float(np.linalg.norm(centered))

        if norm_signal <= 0 or norm_centered <= 0:
            raise AssertionError("Unexpected zero norm")

        result = {
            "index": i,
            "family": info["family"],
            "seed": info["seed"],
            "step": info["step"],
            "p2_baseline_bytes": int(
                baseline["encoded_bytes"]
            ),
        }

        for name, dictionary in (
            ("lrsc", B),
            ("dct50", C),
        ):
            for count in (11, 24):
                residual = omp_residual(
                    centered, dictionary, count
                )

                result[f"{name}_k{count}_error"] = float(
                    np.linalg.norm(residual)/norm_signal
                )

                result[f"{name}_k{count}_center_error"] = float(
                    np.linalg.norm(residual)/norm_centered
                )

            residual = full_span_residual(
                centered, dictionary
            )

            result[f"{name}_full_span_error"] = float(
                np.linalg.norm(residual)/norm_signal
            )

        rows.append(result)

    with (OUT/"p3d_cases.csv").open(
        "x", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    family_results = {}

    for family in (
        "masked_redistribution",
        "ungated_transport_control",
        "phase_randomized_control"
    ):
        group = [
            r for r in rows if r["family"] == family
        ]

        family_results[family] = {
            "windows": len(group),
            "lrsc_k11_passing": sum(
                r["lrsc_k11_error"] <= TOL for r in group
            ),
            "dct50_k11_passing": sum(
                r["dct50_k11_error"] <= TOL for r in group
            ),
            "lrsc_k24_passing": sum(
                r["lrsc_k24_error"] <= TOL for r in group
            ),
            "dct50_k24_passing": sum(
                r["dct50_k24_error"] <= TOL for r in group
            ),
            "lrsc_full_span_passing": sum(
                r["lrsc_full_span_error"] <= TOL
                for r in group
            ),
            "mean_lrsc_k11_error": float(np.mean([
                r["lrsc_k11_error"] for r in group
            ])),
            "mean_dct50_k11_error": float(np.mean([
                r["dct50_k11_error"] for r in group
            ])),
            "mean_lrsc_full_span_error": float(np.mean([
                r["lrsc_full_span_error"] for r in group
            ])),
        }

    report = {
        "status": "P3D_NUMERICAL_PREFLIGHT_NOT_CODEC",
        "development_windows": len(rows),
        "final_windows_evaluated": 0,
        "tolerance": TOL,
        "reference": reference,
        "dictionary_comparison": (
            "50 original LRSC channel atoms versus "
            "50 non-DC orthonormal DCT atoms"
        ),
        "coefficient_method": (
            "FP64 OMP plus least-squares projection"
        ),
        "full_encoded_bytes_measured": False,
        "fixed_k11_certificate_transferred": False,
        "source_sha256": sha(Path(__file__)),
        "development_data_sha256": sha(data_path),
        "family_results": family_results,
        "limitations": (
            "Numerical approximation only. Fitted weights "
            "are not the fixed LRSC certificate's unit "
            "channel weights. No quantization, coefficient "
            "headers, indices or bitstream are accounted for."
        ),
    }

    (OUT/"p3d_summary.json").write_text(
        json.dumps(report, indent=2)+"\n",
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nPASS: P3D 96 DEVELOPMENT WINDOWS")
    print("Final holdout evaluated: 0")
    print("P3 candidate: NOT FROZEN")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
