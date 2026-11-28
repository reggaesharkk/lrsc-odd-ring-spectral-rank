"""Prospective Phase II complete conventional-baseline comparison."""
import csv
import hashlib
import json
import platform
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import zstandard

from p2_encoder import MODES as OLD_MODES, encode as old_encode
from p2_decoder import decode as old_decode
from extra_encoder import MODES, encode, error
from extra_decoder import decode

ROOT = Path(r"D:\2111")
PHASE = ROOT / "future_work/lrsc_phase2"
FOUNDATION = ROOT / "results/phase2/p2_foundation"
OUT = ROOT / "results/phase2/p2_extended"
DATA = ROOT / "results/phase2/development_windows.npy"
INDEX = ROOT / "results/phase2/development_index.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if (OUT / "p2_extended_summary.json").exists():
        raise RuntimeError("Results exist; refusing overwrite")

    old_report = json.loads(
        (FOUNDATION/"p2_summary.json").read_text(encoding="utf-8-sig")
    )
    index = json.loads(INDEX.read_text(encoding="utf-8-sig"))
    contract = json.loads(
        (PHASE/"EXPERIMENT_CONTRACT_v1.json")
        .read_text(encoding="utf-8-sig")
    )

    old_source = PHASE/"baselines"
    required_hashes = {
        "data": DATA,
        "encoder": old_source/"p2_encoder.py",
        "decoder": old_source/"p2_decoder.py",
        "runner": old_source/"p2_probe.py",
    }

    for name, path in required_hashes.items():
        if sha(path) != old_report["source_sha256"][name]:
            raise AssertionError(f"P2 foundation changed: {name}")

    if sha(DATA) != index["data_sha256"]:
        raise AssertionError("Development data changed")

    if contract["generate_final_test_now"] is not False:
        raise AssertionError("Final test gate is not closed")

    data = np.load(DATA, allow_pickle=False)
    assert data.shape == (96, 99)
    assert data.dtype == np.float64
    assert len(index["rows"]) == len(data)

    with (FOUNDATION/"p2_cases.csv").open(
        newline="", encoding="utf-8-sig"
    ) as f:
        old_rows = list(csv.DictReader(f))

    assert len(old_rows) == 96
    rows = []

    for i, x in enumerate(data):
        candidates = []

        for mode, name in OLD_MODES.items():
            blob = old_encode(x, mode)
            if blob is None:
                continue
            restored = np.asarray(
                old_decode(blob), dtype=np.float64
            )
            e = error(x, restored)
            if np.isfinite(e) and e <= 0.001:
                candidates.append((name, blob, e, old_decode))

        baseline = min(candidates, key=lambda a: len(a[1]))

        if (
            old_rows[i]["winning_mode"] != baseline[0]
            or int(old_rows[i]["encoded_bytes"]) != len(baseline[1])
        ):
            raise AssertionError(f"Foundation replay mismatch: {i}")

        for mode, name in MODES.items():
            blob = encode(x, mode)
            if blob is None:
                continue
            restored = np.asarray(
                decode(blob), dtype=np.float64
            )
            e = error(x, restored)
            if np.isfinite(e) and e <= 0.001:
                candidates.append((name, blob, e, decode))

        winner = min(candidates, key=lambda a: len(a[1]))
        name, blob, observed_error, decoder = winner

        # Independent read from exact binary bytes.
        restored = np.asarray(decoder(bytes(blob)), dtype=np.float64)
        assert error(x, restored) <= 0.001
        assert np.isfinite(restored).all()

        corrupted = bytearray(blob)
        corrupted[-1] ^= 1
        try:
            decoder(corrupted)
        except ValueError:
            pass
        else:
            raise AssertionError("Corrupted file accepted")

        rows.append({
            "index": i,
            "family": index["rows"][i]["family"],
            "seed": index["rows"][i]["seed"],
            "step": index["rows"][i]["step"],
            "foundation_bytes": len(baseline[1]),
            "winner": name,
            "encoded_bytes": len(blob),
            "relative_l2_error": observed_error,
            "passing_modes": json.dumps({
                item[0]: len(item[1])
                for item in candidates
            }, sort_keys=True),
        })

    with (OUT/"p2_extended_cases.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary = {}
    for family in contract["families"]:
        subset = [r for r in rows if r["family"] == family]
        summary[family] = {
            "cases": len(subset),
            "winner_counts": dict(Counter(
                r["winner"] for r in subset
            )),
            "mean_foundation_bytes": sum(
                r["foundation_bytes"] for r in subset
            )/len(subset),
            "mean_extended_bytes": sum(
                r["encoded_bytes"] for r in subset
            )/len(subset),
            "maximum_error": max(
                r["relative_l2_error"] for r in subset
            ),
        }

    report = {
        "status": "P2_BASELINES_READY_FOR_LOCK",
        "development_windows": len(rows),
        "final_test_windows_evaluated": 0,
        "tolerance": 0.001,
        "zstandard_version": zstandard.__version__,
        "numpy": np.__version__,
        "python": sys.version,
        "platform": platform.platform(),
        "transform_details": (
            "Energy-ordered sparse Fourier; orthonormal DCT-II; "
            "Haar on 128-point reflected extension; FP16 "
            "coefficients and full binary headers with CRC32"
        ),
        "methods": list(OLD_MODES.values())+list(MODES.values()),
        "source_sha256": {
            "encoder": sha(Path(__file__).with_name(
                "extra_encoder.py"
            )),
            "decoder": sha(Path(__file__).with_name(
                "extra_decoder.py"
            )),
            "runner": sha(Path(__file__)),
            "development_data": sha(DATA),
            "foundation_report": sha(FOUNDATION/"p2_summary.json"),
        },
        "summary": summary,
    }

    (OUT/"p2_extended_summary.json").write_text(
        json.dumps(report, indent=2)+"\n",
        encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    print("\nPASS: 96 DEVELOPMENT WINDOWS, EIGHT BASELINES")
    print("Final-test windows evaluated: 0")
    print("P2 extension report:", OUT/"p2_extended_summary.json")


if __name__ == "__main__":
    main()
