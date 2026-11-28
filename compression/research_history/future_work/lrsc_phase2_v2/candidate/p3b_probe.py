"""P3B: one-step inverse-transport compression study."""
import csv
import hashlib
import json
import math
import struct
import sys
import traceback
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
import zstandard as zstd

from p3b_decoder import decode

ROOT = Path(r"D:\2111")
V2 = ROOT / "future_work/lrsc_phase2_v2"
P1 = ROOT / "results/phase2_v2/p1"
P2 = ROOT / "results/phase2_v2/p2"
OUT = ROOT / "results/phase2_v2/p3b"

N = 99
TOL = 0.001
HEADER = struct.Struct("<4sBBH")
MODES = {
    0: "identity",
    1: "ungated_transport",
    2: "gated_transport",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def forward(u, gated):
    right = np.roll(u, -1)
    left = np.roll(u, 1)
    flux = u - right

    if gated:
        flux = flux * (
            np.abs(flux) > 0.06
        )

    return (
        u
        - 0.08*(flux-np.roll(flux, 1))
        + 0.01*(left-2*u+right)
    )


def invert_one_step(x, gated):
    """Fixed-point inverse; no generator seed or step used."""
    u = np.asarray(x, dtype=np.float64).copy()

    for _ in range(100):
        estimate = forward(u, gated)
        updated = x - (estimate-u)

        if not np.isfinite(updated).all():
            return None

        if np.linalg.norm(updated-u) < 1e-13:
            u = updated
            break

        u = updated

    return u


def encode(x, mode):
    if mode not in MODES:
        raise ValueError("Unknown mode")

    x = np.asarray(x, dtype=np.float64)

    if x.shape != (N,) or not np.isfinite(x).all():
        raise ValueError("Invalid signal")

    if mode == 0:
        latent = x
    else:
        latent = invert_one_step(
            x, gated=(mode == 2)
        )

        if latent is None:
            return None

    if np.max(np.abs(latent)) > 65504:
        return None

    payload = struct.pack(
        "<99e", *[float(v) for v in latent]
    )

    compressed = zstd.ZstdCompressor(
        level=9
    ).compress(payload)

    body = (
        HEADER.pack(b"P3B1", 1, mode, N)
        + compressed
    )

    return body + struct.pack(
        "<I", zlib.crc32(body) & 0xffffffff
    )


def error(x, reconstructed):
    numerator = float(np.linalg.norm(x-reconstructed))
    denominator = float(np.linalg.norm(x))

    if denominator == 0:
        return 0.0 if numerator == 0 else math.inf

    return numerator / denominator


def check_blob(signal, blob):
    y = np.asarray(
        decode(bytes(blob)), dtype=np.float64
    )

    if y.shape != (N,) or not np.isfinite(y).all():
        raise AssertionError("Independent decoding failed")

    relative = error(signal, y)

    damaged = bytearray(blob)
    damaged[-1] ^= 1

    try:
        decode(damaged)
    except ValueError:
        pass
    else:
        raise AssertionError("Corrupted bitstream accepted")

    return relative


def smoke_tests():
    n = np.arange(N, dtype=np.float64)

    examples = (
        np.zeros(N),
        np.ones(N),
        1.0 + 0.1*np.sin(2*np.pi*3*n/N),
        1.0 + 0.2*np.cos(2*np.pi*17*n/N),
    )

    for signal in examples:
        for mode in MODES:
            blob = encode(signal, mode)
            assert blob is not None
            assert check_blob(signal, blob) <= TOL

    try:
        decode(b"bad")
    except ValueError:
        pass
    else:
        raise AssertionError("Malformed file accepted")

    print("PASS: P3B DECODER / CORRUPTION SMOKE TESTS")


def main():
    smoke_tests()

    summary_file = OUT/"p3b_summary.json"
    cases_file = OUT/"p3b_cases.csv"

    if summary_file.exists() or cases_file.exists():
        raise RuntimeError("P3B evidence exists")

    data_path = P1/"development_windows_v2.npy"
    index_path = P1/"development_index_v2.json"
    baseline_path = P2/"p2_v2_cases.csv"

    index = json.loads(
        index_path.read_text(encoding="utf-8-sig")
    )

    baseline_summary = json.loads(
        (P2/"p2_v2_summary.json")
        .read_text(encoding="utf-8-sig")
    )

    contract = json.loads(
        (V2/"EXPERIMENT_CONTRACT_v2.json")
        .read_text(encoding="utf-8-sig")
    )

    if sha(data_path) != index["data_sha256"]:
        raise RuntimeError("Development data changed")

    if contract["generate_final_test_now"] is not False:
        raise RuntimeError("Holdout gate violation")

    if baseline_summary["windows"] != 96:
        raise RuntimeError("Invalid baseline report")

    with baseline_path.open(
        encoding="utf-8-sig", newline=""
    ) as f:
        baseline_rows = list(csv.DictReader(f))

    data = np.load(data_path, allow_pickle=False)

    assert data.shape == (96, N)
    assert len(baseline_rows) == len(index["rows"]) == 96

    rows = []
    mode_passing = Counter()

    for i, signal in enumerate(data):
        baseline = baseline_rows[i]
        metadata = index["rows"][i]

        assert int(baseline["index"]) == i
        assert int(metadata["index"]) == i
        assert baseline["family"] == metadata["family"]
        assert int(baseline["seed"]) == metadata["seed"]
        assert int(baseline["step"]) == metadata["step"]

        sizes = {}
        errors = {}

        for mode, name in MODES.items():
            blob = encode(signal, mode)

            if blob is None:
                sizes[name] = None
                errors[name] = None
                continue

            measured_error = check_blob(signal, blob)

            if measured_error <= TOL:
                sizes[name] = len(blob)
                errors[name] = measured_error
                mode_passing[name] += 1
            else:
                sizes[name] = None
                errors[name] = measured_error

        baseline_bytes = int(
            baseline["encoded_bytes"]
        )

        nonlrsc = [baseline_bytes]
        if sizes["identity"] is not None:
            nonlrsc.append(sizes["identity"])
        if sizes["ungated_transport"] is not None:
            nonlrsc.append(sizes["ungated_transport"])

        best_without_gate = min(nonlrsc)

        best_with_gate = min(
            nonlrsc + (
                [sizes["gated_transport"]]
                if sizes["gated_transport"] is not None
                else []
            )
        )

        rows.append({
            "index": i,
            "seed": metadata["seed"],
            "step": metadata["step"],
            "family": metadata["family"],
            "baseline_bytes": baseline_bytes,
            "identity_bytes": sizes["identity"],
            "ungated_bytes": sizes["ungated_transport"],
            "gated_bytes": sizes["gated_transport"],
            "identity_error": errors["identity"],
            "ungated_error": errors["ungated_transport"],
            "gated_error": errors["gated_transport"],
            "best_without_gate": best_without_gate,
            "best_with_gate": best_with_gate,
            "gated_strict_win": (
                sizes["gated_transport"] is not None
                and sizes["gated_transport"] < best_without_gate
            ),
        })

    with cases_file.open(
        "x", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    summary = {}

    for family in contract["families"]:
        group = [
            r for r in rows
            if r["family"] == family
        ]

        summary[family] = {
            "windows": len(group),
            "gated_passing": sum(
                r["gated_bytes"] is not None
                for r in group
            ),
            "ungated_passing": sum(
                r["ungated_bytes"] is not None
                for r in group
            ),
            "gated_strict_wins": sum(
                r["gated_strict_win"]
                for r in group
            ),
            "mean_baseline_bytes": float(np.mean([
                r["baseline_bytes"] for r in group
            ])),
            "mean_best_without_gate": float(np.mean([
                r["best_without_gate"] for r in group
            ])),
            "mean_best_with_gate": float(np.mean([
                r["best_with_gate"] for r in group
            ])),
        }

    baseline_total = sum(
        r["baseline_bytes"] for r in rows
    )
    ablation_total = sum(
        r["best_without_gate"] for r in rows
    )
    gated_total = sum(
        r["best_with_gate"] for r in rows
    )

    assert baseline_total == (
        baseline_summary["total_baseline_bytes"]
    )

    report = {
        "status": "P3B_EXPLORATORY_NOT_FROZEN",
        "development_windows": 96,
        "final_windows_evaluated": 0,
        "tolerance": TOL,
        "operator": (
            "One-step periodic threshold-gated "
            "flux divergence plus diffusion"
        ),
        "model_threshold": 0.06,
        "latent_quantization": "float16",
        "entropy_coder": "Zstandard level 9",
        "mode_pass_counts": dict(mode_passing),
        "baseline_total_bytes": baseline_total,
        "best_without_gate_total_bytes": ablation_total,
        "best_with_gate_total_bytes": gated_total,
        "gated_additional_savings_bytes": (
            ablation_total-gated_total
        ),
        "total_savings_vs_baseline_pct": (
            100*(baseline_total-gated_total)/baseline_total
        ),
        "source_sha256": {
            "runner": sha(Path(__file__)),
            "decoder": sha(
                Path(__file__).with_name("p3b_decoder.py")
            ),
            "development_data": sha(data_path),
            "p2_cases": sha(baseline_path),
        },
        "interpretation": (
            "Operator-derived exploratory experiment, "
            "not proof of original LRSC theorem or "
            "general compression superiority"
        ),
        "summary": summary,
    }

    summary_file.write_text(
        json.dumps(report, indent=2)+"\n",
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nPASS: P3B 96 DEVELOPMENT WINDOWS")
    print("Final holdout evaluated: 0")
    print("P3 candidate: NOT FROZEN")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
