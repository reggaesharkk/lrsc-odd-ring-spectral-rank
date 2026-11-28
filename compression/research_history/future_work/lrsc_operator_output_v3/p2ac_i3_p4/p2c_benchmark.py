"""V3-P2C: source-blind support-clustering pilot.

Uses only development operator outputs as encoder inputs.
No source signal, true preimage, seed, or family metadata
enters the encoder.
"""
import csv
import hashlib
import json
import math
import struct
import sys
import traceback
import zlib
from pathlib import Path

import numpy as np

from p2c_decoder import decode

ROOT = Path(r"D:\2111")
DEV = ROOT/"results/lrsc_operator_output_v3/p2_development"
BASE = ROOT/"results/lrsc_operator_output_v3/p2_baselines"
OUT = ROOT/"results/lrsc_operator_output_v3/p2_candidate"

N = 99
TOL = 0.001
HEADER = struct.Struct("<4sBBH")


def sha(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def recover(y):
    eigen = np.cos(
        2*np.pi*np.arange(N)/N
    )-1.0

    coefficients = np.zeros(N, dtype=complex)
    spectrum = np.fft.fft(y)

    coefficients[1:] = spectrum[1:]/eigen[1:]

    z = np.fft.ifft(coefficients).real
    z -= np.median(z)

    # Remove inversion round-off, not signal-scale values.
    cutoff = max(
        1e-10,
        1e-8*float(np.max(np.abs(z)))
    )

    z[np.abs(z) < cutoff] = 0.0
    return z


def encode(y, mode):
    if mode not in (0, 1):
        raise ValueError("Invalid mode")

    y = np.asarray(y, dtype=np.float64)

    if y.shape != (N,) or not np.isfinite(y).all():
        raise ValueError("Invalid signal")

    z = recover(y)
    mask = z != 0

    if int(mask.sum()) >= N/2:
        return None

    if mode == 0:
        positions = np.flatnonzero(mask).tolist()

        metadata = (
            bytes([len(positions)])
            + bytes(positions)
        )

    else:
        starts = np.flatnonzero(
            mask & ~np.roll(mask, 1)
        )

        positions = []
        run_data = bytearray()

        for start in starts:
            start = int(start)
            members = []
            p = start

            while mask[p]:
                members.append(p)
                p = (p+1) % N

                if len(members) > N:
                    raise AssertionError("Invalid cycle")

            run_data.extend(
                (start, len(members))
            )
            positions.extend(members)

        metadata = (
            bytes([len(starts)])
            + bytes(run_data)
        )

    if len(set(positions)) != int(mask.sum()):
        raise AssertionError("Support accounting failed")

    try:
        coefficients = struct.pack(
            "<" + str(len(positions)) + "e",
            *[float(z[p]) for p in positions]
        )
    except (OverflowError, struct.error):
        return None

    body = (
        HEADER.pack(b"L3C1", 1, mode, N)
        + metadata
        + coefficients
    )

    return body + struct.pack(
        "<I", zlib.crc32(body) & 0xffffffff
    )


def relative_error(x, y):
    denom = float(np.linalg.norm(x))
    numerator = float(np.linalg.norm(x-y))

    if denom == 0:
        return 0.0 if numerator == 0 else math.inf

    return numerator/denom


def smoke_test():
    z = np.zeros(N, dtype=np.float64)
    z[10:13] = [0.5, 0.75, 0.5]
    z[40:42] = [0.25, 0.125]

    y = 0.5*(
        np.roll(z, 1)+np.roll(z, -1)
    )-z

    for mode in (0, 1):
        blob = encode(y, mode)
        assert blob is not None

        reconstructed = np.asarray(decode(blob))
        assert relative_error(y, reconstructed) < 1e-10

        corrupted = bytearray(blob)
        corrupted[-1] ^= 1

        try:
            decode(corrupted)
        except ValueError:
            pass
        else:
            raise AssertionError("CRC failure not detected")


def main():
    smoke_test()

    data_path = DEV/"development_outputs.npy"
    index_path = DEV/"development_index.json"
    baseline_path = BASE/"p2b_cases.csv"

    index = json.loads(
        index_path.read_text(encoding="utf-8-sig")
    )

    with baseline_path.open(
        encoding="utf-8-sig", newline=""
    ) as file:
        baseline = list(csv.DictReader(file))

    if sha(data_path) != index["dataset_sha256"]:
        raise AssertionError("Development hash mismatch")

    data = np.load(data_path, allow_pickle=False)

    assert data.shape == (96, 99)
    assert len(baseline) == len(index["rows"]) == 96

    stream_dir = OUT/"candidate_streams"
    stream_dir.mkdir(parents=True, exist_ok=False)

    rows = []

    for i, y in enumerate(data):
        metadata = index["rows"][i]
        old = baseline[i]

        assert metadata["index"] == i
        assert int(old["index"]) == i
        assert metadata["family"] == old["family"]

        baseline_bytes = int(old["best_overall_bytes"])

        measurements = {}

        # Both formats are tested on both sparse families.
        # The rough family retains the frozen baseline.
        if metadata["family"] != "lrsc_rough":
            for mode, name in (
                (0, "index"),
                (1, "runs")
            ):
                blob = encode(y, mode)

                if blob is None:
                    measurements[name] = None
                    continue

                decoded = np.asarray(
                    decode(blob), dtype=np.float64
                )

                err = relative_error(y, decoded)

                if err > TOL:
                    measurements[name] = None
                    continue

                path = stream_dir/f"{i:03d}_{name}.l3c"
                path.write_bytes(blob)

                measurements[name] = {
                    "bytes": len(blob),
                    "error": err,
                    "sha256": sha(path),
                }

        def size(name):
            item = measurements.get(name)
            return item["bytes"] if item else None

        index_bytes = size("index")
        run_bytes = size("runs")

        without_runs = min(
            [baseline_bytes] +
            ([index_bytes] if index_bytes is not None else [])
        )

        with_runs = min(
            [without_runs] +
            ([run_bytes] if run_bytes is not None else [])
        )

        row = {
            "index": i,
            "family": metadata["family"],
            "seed": metadata["seed"],
            "replicate": metadata["replicate"],
            "baseline_bytes": baseline_bytes,
            "index_bytes": index_bytes,
            "run_bytes": run_bytes,
            "index_error": (
                measurements["index"]["error"]
                if measurements.get("index") else None
            ),
            "run_error": (
                measurements["runs"]["error"]
                if measurements.get("runs") else None
            ),
            "best_without_runs": without_runs,
            "best_with_runs": with_runs,
            "additional_run_saving": without_runs-with_runs,
            "run_sha256": (
                measurements["runs"]["sha256"]
                if measurements.get("runs") else None
            ),
        }

        rows.append(row)

    with (OUT/"p2c_cases.csv").open(
        "x", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    families = {}

    for family in (
        "lrsc_sparse",
        "generic_sparse",
        "lrsc_rough"
    ):
        group = [
            row for row in rows
            if row["family"] == family
        ]

        families[family] = {
            "cases": len(group),
            "passing_index": sum(
                r["index_bytes"] is not None
                for r in group
            ),
            "passing_runs": sum(
                r["run_bytes"] is not None
                for r in group
            ),
            "run_wins_beyond_baseline_and_index": sum(
                r["additional_run_saving"] > 0
                for r in group
            ),
            "baseline_total_bytes": sum(
                r["baseline_bytes"] for r in group
            ),
            "additional_run_savings_bytes": sum(
                r["additional_run_saving"]
                for r in group
            ),
        }

    baseline_total = sum(
        r["baseline_bytes"] for r in rows
    )

    without_total = sum(
        r["best_without_runs"] for r in rows
    )

    with_total = sum(
        r["best_with_runs"] for r in rows
    )

    report = {
        "status": "V3_P2C_DEVELOPMENT_PILOT",
        "development_cases": 96,
        "final_cases_evaluated": 0,
        "relative_l2_tolerance": TOL,
        "baseline_total_bytes": baseline_total,
        "best_without_run_mode_bytes": without_total,
        "best_with_run_mode_bytes": with_total,
        "additional_run_savings_bytes": (
            without_total-with_total
        ),
        "cross_codec_dispatch_overhead_included": False,
        "source_sha256": sha(Path(__file__)),
        "decoder_sha256": sha(
            Path(__file__).with_name("p2c_decoder.py")
        ),
        "development_data_sha256": sha(data_path),
        "baseline_cases_sha256": sha(baseline_path),
        "families": families,
        "limitations": (
            "Run-length support coding is a generic sparse "
            "representation. Any result is development-only. "
            "A benefit on the synthetic LRSC family does not "
            "establish uniqueness to the LRSC theorem."
        )
    }

    (OUT/"p2c_summary.json").write_text(
        json.dumps(report, indent=2)+"\n",
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nPASS: V3-P2C DEVELOPMENT PILOT")
    print("Final holdout evaluated: 0")
    print("Candidate: NOT FROZEN")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
