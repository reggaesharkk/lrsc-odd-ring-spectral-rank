"""P3C: multi-step operator feasibility, development only.

Not a final encoded bitstream or a formal compression claim.
"""
import csv
import hashlib
import json
import sys
import traceback
from collections import Counter
from pathlib import Path

import numpy as np
import zstandard as zstd

ROOT = Path(r"D:\2111")
V2 = ROOT / "future_work/lrsc_phase2_v2"
P1 = ROOT / "results/phase2_v2/p1"
P2 = ROOT / "results/phase2_v2/p2"
P3B = ROOT / "results/phase2_v2/p3b"
OUT = ROOT / "results/phase2_v2/p3c"

sys.path.insert(0, str(V2 / "candidate"))

from p3b_probe import invert_one_step
from p3b_decoder import transport

STEPS = (1, 2, 4, 8, 16)
TOL = 0.001
HEADER_BYTES = 13


def sha(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def relative_error(x, y):
    denominator = np.linalg.norm(x)
    numerator = np.linalg.norm(x-y)

    if denominator == 0:
        return 0.0 if numerator == 0 else float("inf")

    return float(numerator / denominator)


def candidate(x, gated, steps):
    latent = x.copy()

    for _ in range(steps):
        latent = invert_one_step(latent, gated)

        if latent is None or not np.isfinite(latent).all():
            return None

    if np.max(np.abs(latent)) > 65504:
        return None

    raw = latent.astype("<f2").tobytes()

    # Replay using the independently implemented
    # forward operator from the P3B decoder.
    reconstructed = np.frombuffer(
        raw, dtype="<f2"
    ).astype(np.float64)

    for _ in range(steps):
        reconstructed = np.asarray(
            transport(reconstructed.tolist(), gated),
            dtype=np.float64
        )

        if not np.isfinite(reconstructed).all():
            return None

    err = relative_error(x, reconstructed)

    if err > TOL:
        return None

    compressed = zstd.ZstdCompressor(
        level=9
    ).compress(raw)

    return {
        "steps": steps,
        "estimated_bytes": HEADER_BYTES + len(compressed),
        "error": err,
    }


def main():
    data_path = P1 / "development_windows_v2.npy"
    index_path = P1 / "development_index_v2.json"
    cases_path = P2 / "p2_v2_cases.csv"

    index = json.loads(
        index_path.read_text(encoding="utf-8-sig")
    )

    old = json.loads(
        (P3B / "p3b_summary.json")
        .read_text(encoding="utf-8-sig")
    )

    if sha(data_path) != index["data_sha256"]:
        raise RuntimeError("Development dataset changed")

    for filename, field in (
        ("p3b_probe.py", "runner"),
        ("p3b_decoder.py", "decoder")
    ):
        current = sha(V2 / "candidate" / filename)

        if current != old["source_sha256"][field]:
            raise RuntimeError("P3B source changed")

    if sha(cases_path) != old["source_sha256"]["p2_cases"]:
        raise RuntimeError("P2 cases changed")

    data = np.load(data_path, allow_pickle=False)

    with cases_path.open(
        encoding="utf-8-sig", newline=""
    ) as f:
        cases = list(csv.DictReader(f))

    assert data.shape == (96, 99)
    assert len(cases) == len(index["rows"]) == 96

    compressor_results = []
    records = []

    for i, x in enumerate(data):
        baseline = cases[i]
        meta = index["rows"][i]

        assert int(baseline["index"]) == i
        assert meta["index"] == i
        assert baseline["family"] == meta["family"]

        baseline_size = int(baseline["encoded_bytes"])
        available = {False: [], True: []}

        for gated in (False, True):
            for steps in STEPS:
                result = candidate(x, gated, steps)

                if result is not None:
                    available[gated].append(result)

        best_ungated = min(
            available[False],
            key=lambda r: r["estimated_bytes"],
            default=None
        )

        best_gated = min(
            available[True],
            key=lambda r: r["estimated_bytes"],
            default=None
        )

        without = min(
            [baseline_size] +
            (
                [best_ungated["estimated_bytes"]]
                if best_ungated else []
            )
        )

        with_gate = min(
            [without] +
            (
                [best_gated["estimated_bytes"]]
                if best_gated else []
            )
        )

        records.append({
            "index": i,
            "seed": meta["seed"],
            "step": meta["step"],
            "family": meta["family"],
            "baseline_bytes": baseline_size,
            "best_ungated_estimated_bytes": (
                best_ungated["estimated_bytes"]
                if best_ungated else None
            ),
            "best_gated_estimated_bytes": (
                best_gated["estimated_bytes"]
                if best_gated else None
            ),
            "best_ungated_steps": (
                best_ungated["steps"] if best_ungated else None
            ),
            "best_gated_steps": (
                best_gated["steps"] if best_gated else None
            ),
            "best_without_gate": without,
            "best_with_gate": with_gate,
            "gated_additional_saving": without-with_gate,
        })

        if (i+1) % 16 == 0:
            print(f"Evaluated {i+1}/96", flush=True)

    assert len(records) == 96

    with (OUT/"p3c_cases.csv").open(
        "x", encoding="utf-8", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(records[0])
        )
        writer.writeheader()
        writer.writerows(records)

    families = {}

    for family in (
        "masked_redistribution",
        "ungated_transport_control",
        "phase_randomized_control"
    ):
        group = [r for r in records if r["family"] == family]

        families[family] = {
            "cases": len(group),
            "gated_wins_beyond_ungated": sum(
                r["gated_additional_saving"] > 0
                for r in group
            ),
            "gated_additional_saving_bytes": sum(
                r["gated_additional_saving"]
                for r in group
            ),
            "mean_baseline_bytes": float(np.mean([
                r["baseline_bytes"] for r in group
            ])),
            "mean_best_with_gate_estimated_bytes": float(
                np.mean([
                    r["best_with_gate"] for r in group
                ])
            ),
        }

    baseline_total = sum(
        r["baseline_bytes"] for r in records
    )
    without_total = sum(
        r["best_without_gate"] for r in records
    )
    with_total = sum(
        r["best_with_gate"] for r in records
    )

    if baseline_total != 18035:
        raise AssertionError("P2 baseline total changed")

    report = {
        "status": "P3C_FEASIBILITY_NOT_AN_ENCODED_CODEC",
        "development_windows": 96,
        "final_windows_evaluated": 0,
        "step_candidates": list(STEPS),
        "tolerance": TOL,
        "estimated_header_bytes": HEADER_BYTES,
        "baseline_total_bytes": baseline_total,
        "best_without_gate_estimated_bytes": without_total,
        "best_with_gate_estimated_bytes": with_total,
        "additional_gated_savings_estimated_bytes": (
            without_total-with_total
        ),
        "estimated_total_saving_pct": (
            100*(baseline_total-with_total)/baseline_total
        ),
        "per_window_selection_overhead_included": False,
        "full_bitstream_implemented": False,
        "source_sha256": sha(Path(__file__)),
        "development_data_sha256": sha(data_path),
        "family_results": families,
        "interpretation": (
            "Optimistic feasibility screen only. All viable "
            "latents were forward-replayed after FP16 rounding. "
            "No P3C bitstream or independent P3C decoder exists. "
            "The estimates exclude cross-codec selection overhead."
        )
    }

    (OUT/"p3c_summary.json").write_text(
        json.dumps(report, indent=2)+"\n",
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nPASS: P3C DEVELOPMENT FEASIBILITY")
    print("Final holdout evaluated: 0")
    print("P3 candidate: NOT FROZEN")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
