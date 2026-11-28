"""P2 foundation: development data, four complete baseline formats."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from p2_encoder import MODES, encode
from p2_decoder import decode

ROOT = Path(r"D:\2111")
OUT = ROOT / "results/phase2/p2_foundation"
PHASE = ROOT / "future_work/lrsc_phase2"
DATA = ROOT / "results/phase2/development_windows.npy"
INDEX = ROOT / "results/phase2/development_index.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative_error(x, reconstructed):
    difference = np.linalg.norm(x - reconstructed)
    norm = np.linalg.norm(x)

    if norm == 0:
        return 0.0 if difference == 0 else float("inf")

    return float(difference / norm)


def main():
    if (OUT / "p2_summary.json").exists():
        raise RuntimeError("P2 evidence already exists")

    metadata = json.loads(INDEX.read_text(encoding="utf-8-sig"))
    contract = json.loads(
        (PHASE / "EXPERIMENT_CONTRACT_v1.json")
        .read_text(encoding="utf-8-sig")
    )

    if sha(DATA) != metadata["data_sha256"]:
        raise RuntimeError("Development dataset hash mismatch")

    if sha(PHASE / "development/phase2_generator_v1.py") != (
        metadata["generator_sha256"]
    ):
        raise RuntimeError("Generator hash mismatch")

    x = np.load(DATA, allow_pickle=False)

    assert x.shape == (96, 99)
    assert x.dtype == np.float64
    assert len(metadata["rows"]) == 96
    assert contract["generate_final_test_now"] is False

    tolerance = float(contract["relative_l2_tolerance"])
    rows = []

    for i, signal in enumerate(x):
        passing = []

        for mode in MODES:
            blob = encode(signal, mode)

            if blob is None:
                continue

            restored = np.asarray(
                decode(blob), dtype=np.float64
            )

            assert restored.shape == (99,)
            assert np.isfinite(restored).all()

            error = relative_error(signal, restored)

            if error <= tolerance:
                passing.append({
                    "mode": MODES[mode],
                    "bytes": len(blob),
                    "error": error,
                    "blob": blob,
                })

        if not passing:
            raise AssertionError(f"No passing baseline: {i}")

        winner = min(
            passing, key=lambda record: record["bytes"]
        )

        # Test corruption rejection using actual binary bytes.
        damaged = bytearray(winner["blob"])
        damaged[-1] ^= 1

        try:
            decode(damaged)
        except ValueError:
            pass
        else:
            raise AssertionError("Corruption accepted")

        rows.append({
            "index": i,
            "family": metadata["rows"][i]["family"],
            "winning_mode": winner["mode"],
            "encoded_bytes": winner["bytes"],
            "relative_l2_error": winner["error"],
            "raw_float64_bytes": int(signal.nbytes),
        })

    with (OUT / "p2_cases.csv").open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    summary = {}

    for family in contract["families"]:
        subset = [
            row for row in rows
            if row["family"] == family
        ]

        summary[family] = {
            "cases": len(subset),
            "winner_counts": dict(Counter(
                row["winning_mode"] for row in subset
            )),
            "mean_encoded_bytes": sum(
                row["encoded_bytes"] for row in subset
            ) / len(subset),
            "maximum_error": max(
                row["relative_l2_error"] for row in subset
            ),
        }

    report = {
        "status": "P2_FOUNDATION_ONLY_NOT_LOCKED",
        "development_windows": len(rows),
        "final_test_windows_evaluated": 0,
        "tolerance": tolerance,
        "baselines_completed": list(MODES.values()),
        "baselines_still_required": [
            "sparse_Fourier",
            "DCT",
            "Haar_wavelet",
            "Zstandard"
        ],
        "independent_decoder": True,
        "all_windows_passed": True,
        "source_sha256": {
            "data": sha(DATA),
            "encoder": sha(Path(__file__).with_name(
                "p2_encoder.py"
            )),
            "decoder": sha(Path(__file__).with_name(
                "p2_decoder.py"
            )),
            "runner": sha(Path(__file__)),
        },
        "summary": summary,
    }

    (OUT / "p2_summary.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    print("\nPASS: 96 DEVELOPMENT WINDOWS BENCHMARKED")
    print("P2 status: FOUNDATION ONLY")
    print("Final-test windows evaluated: 0")


if __name__ == "__main__":
    main()
