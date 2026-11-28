"""Phase II v2: nine frozen conventional modes on development data.

Does not import or generate final-test data.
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
V1 = ROOT / "future_work/lrsc_phase2"
V2 = ROOT / "future_work/lrsc_phase2_v2"
P1 = ROOT / "results/phase2_v2/p1"
OUT = ROOT / "results/phase2_v2/p2"

# Reuse frozen Phase II v1 encoder/decoder modules.
sys.path.insert(0, str(V1 / "baselines"))
sys.path.insert(0, str(V1 / "baseline_extensions"))

from p2_encoder import MODES as OLD, encode as encode_old
from p2_decoder import decode as decode_old
from extra_encoder import MODES as EXTRA, encode as encode_extra
from extra_decoder import decode as decode_extra


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def relative_error(x, y):
    denominator = float(np.linalg.norm(x))
    numerator = float(np.linalg.norm(x - y))
    if denominator == 0:
        return 0.0 if numerator == 0 else float("inf")
    return numerator / denominator


def main():
    data_path = P1 / "development_windows_v2.npy"
    index_path = P1 / "development_index_v2.json"
    contract_path = V2 / "EXPERIMENT_CONTRACT_v2.json"

    summary_path = OUT / "p2_v2_summary.json"
    cases_path = OUT / "p2_v2_cases.csv"

    if summary_path.exists() or cases_path.exists():
        raise RuntimeError("Evidence exists; refusing overwrite")

    index = json.loads(index_path.read_text(encoding="utf-8-sig"))
    contract = json.loads(
        contract_path.read_text(encoding="utf-8-sig")
    )

    if sha(data_path).lower() != index["data_sha256"].lower():
        raise RuntimeError("Development-data hash mismatch")

    if sha(V2 / "development/generator_v2.py").lower() != (
        index["generator_sha256"].lower()
    ):
        raise RuntimeError("Generator source hash mismatch")

    if contract["protocol"] != "LRSC_PHASE2_v2":
        raise RuntimeError("Protocol mismatch")

    if contract["generate_final_test_now"] is not False:
        raise RuntimeError("Holdout isolation mismatch")

    data = np.load(data_path, allow_pickle=False)

    if data.shape != (96, 99) or data.dtype != np.float64:
        raise RuntimeError("Unexpected data shape or precision")

    if len(index["rows"]) != 96:
        raise RuntimeError("Unexpected index length")

    tolerance = float(contract["relative_l2_tolerance"])
    expected_modes = list(OLD.values()) + list(EXTRA.values())

    if len(expected_modes) != 9:
        raise RuntimeError("Expected nine baseline modes")

    if set(expected_modes) != set(contract["baseline_modes"]):
        raise RuntimeError("Baseline coverage mismatch")

    rows = []
    passing_counts = Counter()

    for i, signal in enumerate(data):
        info = index["rows"][i]

        if info["index"] != i:
            raise AssertionError("Incorrect index order")

        if info["seed"] not in range(220000, 220008):
            raise AssertionError("Unexpected seed")

        if info["step"] not in (2, 4, 8, 16):
            raise AssertionError("Unexpected snapshot")

        if info["family"] not in contract["families"]:
            raise AssertionError("Unexpected family")

        candidates = []

        for modes, encoder, decoder in (
            (OLD, encode_old, decode_old),
            (EXTRA, encode_extra, decode_extra),
        ):
            for mode, name in modes.items():
                blob = encoder(signal, mode)

                if blob is None:
                    continue

                decoded = np.asarray(
                    decoder(bytes(blob)),
                    dtype=np.float64
                )

                if decoded.shape != (99,):
                    raise AssertionError("Decoder shape mismatch")

                if not np.isfinite(decoded).all():
                    raise AssertionError("Nonfinite decoded values")

                error = relative_error(signal, decoded)

                if not np.isfinite(error) or error > tolerance:
                    continue

                # Validate the actual serialized file's checksum.
                damaged = bytearray(blob)
                damaged[-1] ^= 1

                try:
                    decoder(bytes(damaged))
                except ValueError:
                    pass
                else:
                    raise AssertionError(
                        f"Corruption accepted by {name}"
                    )

                passing_counts[name] += 1
                candidates.append((name, len(blob), error))

        if not candidates:
            raise AssertionError(f"No passing method at case {i}")

        winner = min(candidates, key=lambda r: r[1])

        rows.append({
            "index": i,
            "seed": info["seed"],
            "step": info["step"],
            "family": info["family"],
            "winner": winner[0],
            "encoded_bytes": winner[1],
            "relative_l2_error": winner[2],
            "passing_sizes": json.dumps({
                name: size for name, size, _ in candidates
            }, sort_keys=True),
        })

    summary = {}

    for family in contract["families"]:
        subset = [r for r in rows if r["family"] == family]

        if len(subset) != 32:
            raise AssertionError("Incorrect family case count")

        summary[family] = {
            "windows": len(subset),
            "winner_counts": dict(Counter(
                r["winner"] for r in subset
            )),
            "mean_encoded_bytes": sum(
                r["encoded_bytes"] for r in subset
            ) / len(subset),
            "total_encoded_bytes": sum(
                r["encoded_bytes"] for r in subset
            ),
            "maximum_error": max(
                r["relative_l2_error"] for r in subset
            ),
        }

    report = {
        "status": "V2_P2_DEVELOPMENT_BASELINES",
        "windows": len(rows),
        "final_test_windows_evaluated": 0,
        "tolerance": tolerance,
        "modes": expected_modes,
        "mode_pass_counts": dict(passing_counts),
        "total_baseline_bytes": sum(
            r["encoded_bytes"] for r in rows
        ),
        "source_hashes": {
            "development_data": sha(data_path),
            "development_index": sha(index_path),
            "v2_contract": sha(contract_path),
            "old_encoder": sha(V1/"baselines/p2_encoder.py"),
            "old_decoder": sha(V1/"baselines/p2_decoder.py"),
            "extra_encoder": sha(
                V1/"baseline_extensions/extra_encoder.py"
            ),
            "extra_decoder": sha(
                V1/"baseline_extensions/extra_decoder.py"
            ),
            "v2_runner": sha(Path(__file__)),
        },
        "summary": summary,
        "limitations": [
            "Simulation development data only",
            "No LRSC candidate tested",
            "No ZFP or SZ3 comparison",
            "No reserved final-test samples generated"
        ]
    }

    with cases_path.open(
        "x", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    summary_path.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    print("\nPASS: 96 V2 DEVELOPMENT WINDOWS")
    print("Nine encoding modes evaluated")
    print("Total baseline bytes:", report["total_baseline_bytes"])
    print("Final-test windows evaluated: 0")
    print("Saved:", summary_path)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
