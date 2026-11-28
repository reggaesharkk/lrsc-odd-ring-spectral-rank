"""P3A mask-aware predictive coding versus matched ablation."""
import csv
import hashlib
import json
import math
import struct
import traceback
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
import zstandard as zstd

from p3a_decoder import decode

ROOT = Path(r"D:\2111")
P1 = ROOT / "results/phase2_v2/p1"
P2 = ROOT / "results/phase2_v2/p2"
OUT = ROOT / "results/phase2_v2/p3a"
V2 = ROOT / "future_work/lrsc_phase2_v2"

N = 99
HEADER = struct.Struct("<4sBBH")
THRESHOLD = 0.06
TOL = 0.001


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encode(x, mode):
    """Create an actual self-contained P3L1 bitstream."""
    if mode not in (0, 1):
        raise ValueError("Invalid predictor mode")

    x = np.asarray(x, dtype=np.float64)

    if x.shape != (N,) or not np.isfinite(x).all():
        raise ValueError("Expected 99 finite samples")

    quantized = struct.pack(
        "<99e", *[float(value) for value in x]
    )

    # Check equivalence with the frozen FP16 baselines.
    if quantized != x.astype("<f2").tobytes():
        raise AssertionError("FP16 conversion disagrees")

    values = struct.unpack("<99e", quantized)
    bits = struct.unpack("<99H", quantized)

    residuals = []

    for i in range(2, N):
        a, b = values[i-1], values[i-2]

        linear = (
            mode == 0 or abs(a-b) > THRESHOLD
        )

        predictor = 2*a-b if linear else a

        predictor_bits = struct.unpack(
            "<H", struct.pack("<e", predictor)
        )[0]

        residuals.append(
            bits[i] ^ predictor_bits
        )

    residual_data = struct.pack(
        "<97H", *residuals
    )

    compressed = zstd.ZstdCompressor(
        level=9
    ).compress(residual_data)

    body = (
        HEADER.pack(b"P3L1", 1, mode, N)
        + quantized[:4]
        + compressed
    )

    crc = struct.pack(
        "<I", zlib.crc32(body) & 0xffffffff
    )

    return body + crc


def relative_error(x, y):
    denominator = float(np.linalg.norm(x))
    numerator = float(np.linalg.norm(x-y))

    if denominator == 0:
        return 0 if numerator == 0 else math.inf

    return numerator / denominator


def main():
    if (OUT/"p3a_summary.json").exists():
        raise RuntimeError("Existing results; refusing overwrite")

    data_path = P1/"development_windows_v2.npy"
    index_path = P1/"development_index_v2.json"
    baseline_path = P2/"p2_v2_cases.csv"
    report_path = P2/"p2_v2_summary.json"

    index = json.loads(
        index_path.read_text(encoding="utf-8-sig")
    )
    baseline_report = json.loads(
        report_path.read_text(encoding="utf-8-sig")
    )

    if sha(data_path) != index["data_sha256"]:
        raise RuntimeError("Development data hash mismatch")

    if baseline_report["windows"] != 96:
        raise RuntimeError("Incorrect baseline scope")

    with baseline_path.open(
        newline="", encoding="utf-8-sig"
    ) as file:
        baseline_rows = list(csv.DictReader(file))

    data = np.load(data_path, allow_pickle=False)

    assert data.shape == (96, 99)
    assert len(baseline_rows) == 96
    assert len(index["rows"]) == 96
    assert baseline_report["final_test_windows_evaluated"] == 0

    records = []

    for i, original in enumerate(data):
        baseline = baseline_rows[i]
        info = index["rows"][i]

        assert int(baseline["index"]) == i
        assert int(info["index"]) == i
        assert baseline["family"] == info["family"]
        assert int(baseline["seed"]) == info["seed"]
        assert int(baseline["step"]) == info["step"]

        sizes = {}
        errors = {}

        for mode, name in (
            (0, "linear_ablation"),
            (1, "gated_predictor")
        ):
            blob = encode(original, mode)

            reconstructed = np.asarray(
                decode(blob), dtype=np.float64
            )

            # The two modes must reproduce the same
            # quantized signal, not merely pass tolerance.
            np.testing.assert_array_equal(
                reconstructed,
                original.astype("<f2").astype(np.float64)
            )

            error = relative_error(
                original, reconstructed
            )

            if error > TOL:
                raise AssertionError(
                    f"Error limit exceeded: {i}, {name}"
                )

            damaged = bytearray(blob)
            damaged[-1] ^= 1

            try:
                decode(damaged)
            except ValueError:
                pass
            else:
                raise AssertionError(
                    "Corrupted bitstream accepted"
                )

            sizes[name] = len(blob)
            errors[name] = error

        baseline_bytes = int(baseline["encoded_bytes"])

        records.append({
            "index": i,
            "seed": info["seed"],
            "step": info["step"],
            "family": info["family"],
            "baseline_bytes": baseline_bytes,
            "linear_ablation_bytes": sizes["linear_ablation"],
            "gated_predictor_bytes": sizes["gated_predictor"],
            "gated_beats_ablation": (
                sizes["gated_predictor"] <
                sizes["linear_ablation"]
            ),
            "gated_beats_baseline": (
                sizes["gated_predictor"] < baseline_bytes
            ),
            "ablation_beats_baseline": (
                sizes["linear_ablation"] < baseline_bytes
            ),
            "relative_l2_error": errors["gated_predictor"]
        })

    assert len(records) == 96

    with (OUT/"p3a_cases.csv").open(
        "x", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(records[0])
        )
        writer.writeheader()
        writer.writerows(records)

    summary = {}

    for family in (
        "masked_redistribution",
        "ungated_transport_control",
        "phase_randomized_control"
    ):
        group = [
            r for r in records if r["family"] == family
        ]

        summary[family] = {
            "cases": len(group),
            "gated_smaller_than_ablation": sum(
                r["gated_beats_ablation"] for r in group
            ),
            "gated_smaller_than_baseline": sum(
                r["gated_beats_baseline"] for r in group
            ),
            "ablation_smaller_than_baseline": sum(
                r["ablation_beats_baseline"] for r in group
            ),
            "mean_baseline_bytes": float(np.mean([
                r["baseline_bytes"] for r in group
            ])),
            "mean_gated_bytes": float(np.mean([
                r["gated_predictor_bytes"] for r in group
            ])),
            "mean_ablation_bytes": float(np.mean([
                r["linear_ablation_bytes"] for r in group
            ])),
        }

    baseline_total = sum(
        r["baseline_bytes"] for r in records
    )

    assert baseline_total == (
        baseline_report["total_baseline_bytes"]
    )

    hybrid_total = sum(
        min(r["baseline_bytes"], r["gated_predictor_bytes"])
        for r in records
    )

    report = {
        "status": "P3A_EXPLORATORY_NOT_FROZEN",
        "development_cases": len(records),
        "final_test_cases_evaluated": 0,
        "mask_threshold": THRESHOLD,
        "fp16_quantization": True,
        "baseline_total_bytes": baseline_total,
        "best_with_gated_total_bytes": hybrid_total,
        "bytes_saved": baseline_total-hybrid_total,
        "percent_saved": (
            100*(baseline_total-hybrid_total)/baseline_total
        ),
        "zstandard_version": zstd.__version__,
        "source_hashes": {
            "encoder_runner": sha(Path(__file__)),
            "independent_decoder": sha(
                Path(__file__).with_name("p3a_decoder.py")
            ),
            "development_data": sha(data_path),
            "p2_baseline_cases": sha(baseline_path),
        },
        "scope": (
            "Exploratory threshold-gated causal prediction; "
            "not the frozen LRSC spectral theorem or a "
            "completed LRSC channel ablation."
        ),
        "summary": summary,
    }

    (OUT/"p3a_summary.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nPASS: P3A 96 DEVELOPMENT CASES")
    print("Final holdout evaluated: 0")
    print("P3 candidate: NOT FROZEN")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
