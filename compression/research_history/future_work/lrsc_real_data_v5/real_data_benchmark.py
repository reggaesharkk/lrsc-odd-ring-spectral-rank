"""LRSC v5: pinned observational datasets and fair codec comparison."""
import csv
import hashlib
import importlib.util
import json
import math
import struct
import urllib.request
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
import independent_decoder as independent

ROOT = Path(r"D:\2111")
OUT = ROOT / "results/v5"
DATA = OUT / "datasets"

REVISION = "d20fcb6402ae34e653d4513b00f39257bb37ed7f"
BASE_URL = (
    "https://raw.githubusercontent.com/"
    "jbrownlee/Datasets/" + REVISION + "/"
)

DATASETS = {
    "melbourne_temperature": (
        "daily-min-temperatures.csv", "Temp"
    ),
    "monthly_sunspots": (
        "monthly-sunspots.csv", "Sunspots"
    ),
    "daily_birth_counts": (
        "daily-total-female-births.csv", "Births"
    ),
}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


V3_PATH = (
    ROOT / "future_work/lrsc_fourier_comparison_v3/compare.py"
)
v3 = load_module("lrsc_v3", V3_PATH)
codec = v3.codec
v2 = v3.v2

assert codec.M == 99
assert codec.TOL == 0.001


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_dataset(name, filename, column):
    path = DATA / filename
    url = BASE_URL + filename

    if not path.exists():
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "LRSC-v5-research/1.0"}
        )

        with urllib.request.urlopen(
            request, timeout=40
        ) as response:
            content = response.read(1_000_001)

        if len(content) >= 1_000_001:
            raise RuntimeError("Unexpectedly large dataset")

        path.write_bytes(content)

    data = path.read_bytes()
    values = []
    skipped = 0

    with path.open(
        encoding="utf-8-sig", newline=""
    ) as file:
        for row in csv.DictReader(file):
            try:
                value = float(row[column])
                if not math.isfinite(value):
                    raise ValueError()
                values.append(value)
            except (KeyError, ValueError, TypeError):
                skipped += 1

    # Refuse silently broken measurement sequences.
    if skipped:
        raise RuntimeError(
            f"{name}: {skipped} invalid measurements"
        )

    if len(values) < 99:
        raise RuntimeError("Not enough observations")

    return np.asarray(values, dtype=np.float64), {
        "source_url": url,
        "source_sha256": sha256(data),
        "observations": len(values),
        "skipped": skipped,
        "nonoverlapping_windows": len(values)//99,
    }


def fp16_candidates(signal):
    if np.max(np.abs(signal)) > (
        np.finfo(np.float16).max
    ):
        return []

    raw = signal.astype("<f2").tobytes()
    result = []

    for name, mode, payload in (
        ("raw_FP16", 1, raw),
        ("zlib_FP16", 2, zlib.compress(raw)),
    ):
        body = struct.pack(
            "<4sBBH", b"R16B", 1, mode, 99
        ) + payload

        blob = body + struct.pack(
            "<I", zlib.crc32(body) & 0xffffffff
        )

        result.append(
            (name, blob, independent.decode)
        )

    return result


def check_candidate(signal, name, blob, decoder):
    # First decode using the existing codec or baseline.
    native = np.asarray(
        decoder(blob), dtype=np.float64
    )

    # Separately decode using direct formulas and stdlib.
    replay = np.asarray(
        independent.decode(blob),
        dtype=np.float64
    )

    assert native.shape == (99,)
    assert replay.shape == (99,)
    assert np.isfinite(replay).all()

    cross_error = np.linalg.norm(
        native - replay
    ) / max(np.linalg.norm(native), 1.0)

    if cross_error > 1e-9:
        raise AssertionError(
            f"{name}: independent decoder disagreement"
        )

    relative_error = codec.relative_error(signal, replay)

    # All candidates compete under the same error cap.
    if relative_error > codec.TOL:
        return None

    return {
        "name": name,
        "bytes": len(blob),
        "error": relative_error,
        "cross_decoder_error": float(cross_error),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)

    # Check the independent LRSC dictionary on a known case.
    expected_target, D = codec.reference()

    model_target = np.asarray(
        independent.model()[0]
    )

    model_drift = codec.relative_error(
        expected_target, model_target
    )

    assert model_drift < 1e-10

    # Exercise the LRSC channel decoder even if real data
    # ultimately selects another format.
    witness = codec.WITNESS
    bitmap = sum(1 << i for i in witness)
    weights = np.ones(len(witness), dtype="<f2")

    channel_blob = codec.pack(
        2,
        bitmap.to_bytes(7, "little")
        + weights.tobytes()
    )

    native = codec.decode(channel_blob)
    replay = np.asarray(
        independent.decode(channel_blob)
    )

    assert np.linalg.norm(native-replay) < 1e-10

    rows = []
    sources = {}

    for dataset, (filename, column) in DATASETS.items():
        measurements, provenance = read_dataset(
            dataset, filename, column
        )
        sources[dataset] = provenance

        # Each observation belongs to only one window.
        for offset in range(
            0, len(measurements)-98, 99
        ):
            signal = measurements[offset:offset+99]

            base, base_mode, _, _ = codec.encode(signal)

            candidates = [
                ("v1_" + codec.MODES[base_mode],
                 base, codec.decode)
            ]

            adaptive = v2.adaptive_encode(signal)

            if adaptive is not None:
                candidates.append(
                    ("adaptive_LRSC",
                     adaptive[0], codec.decode)
                )

            fourier = v3.fft_encode(signal)

            if fourier is not None:
                candidates.append(
                    ("sparse_Fourier",
                     fourier, v3.fft_decode)
                )

            candidates.extend(fp16_candidates(signal))

            passing = []

            for name, blob, decoder in candidates:
                item = check_candidate(
                    signal, name, blob, decoder
                )
                if item is not None:
                    passing.append(item)

            if not passing:
                raise AssertionError("No valid encoding")

            winner = min(
                passing,
                key=lambda item: item["bytes"]
            )

            rows.append({
                "dataset": dataset,
                "start_index": offset,
                "winner": winner["name"],
                "winning_bytes": winner["bytes"],
                "relative_l2_error": winner["error"],
                "max_cross_decoder_error": max(
                    item["cross_decoder_error"]
                    for item in passing
                ),
                "baseline_v1_bytes": len(base),
                "adaptive_lrsc_passed": any(
                    item["name"] == "adaptive_LRSC"
                    for item in passing
                ),
                "all_passing_sizes": json.dumps({
                    item["name"]: item["bytes"]
                    for item in passing
                }, sort_keys=True),
            })

        print(
            dataset, ":",
            provenance["nonoverlapping_windows"],
            "windows"
        )

    with (OUT / "real_data_cases.csv").open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    summary = {}

    for dataset in DATASETS:
        subset = [
            row for row in rows
            if row["dataset"] == dataset
        ]

        summary[dataset] = {
            "windows": len(subset),
            "winner_counts": dict(Counter(
                row["winner"] for row in subset
            )),
            "adaptive_lrsc_passing": sum(
                row["adaptive_lrsc_passed"]
                for row in subset
            ),
            "mean_winning_bytes": sum(
                row["winning_bytes"] for row in subset
            ) / len(subset),
            "mean_v1_bytes": sum(
                row["baseline_v1_bytes"] for row in subset
            ) / len(subset),
            "maximum_reconstruction_error": max(
                row["relative_l2_error"] for row in subset
            ),
            "maximum_decoder_disagreement": max(
                row["max_cross_decoder_error"]
                for row in subset
            ),
        }

    def source_hash(path):
        return sha256(path.read_bytes())

    report = {
        "status": "experimental_not_certified",
        "experiment": "LRSC_v5_external_observations",
        "cases": len(rows),
        "window_samples": 99,
        "nonoverlapping": True,
        "relative_l2_tolerance": codec.TOL,
        "dataset_git_revision": REVISION,
        "datasets": sources,
        "source_hashes": {
            "v1": source_hash(
                ROOT / "future_work/lrsc_channel_codec_v1"
                / "codec_bitstream_v1.py"
            ),
            "v2": source_hash(v3.V2_PATH),
            "v3": source_hash(V3_PATH),
            "independent_decoder": source_hash(
                Path(__file__).with_name(
                    "independent_decoder.py"
                )
            ),
            "v5_runner": source_hash(Path(__file__)),
        },
        "limits": [
            "Public historical time series, not an independently audited raw measurement collection",
            "The encoder model is fixed at M=99, k=49, A=.5, theta=.08",
            "Compression concerns sample arrays only, not timestamps or dataset metadata",
            "No external zfp, SZ3, or Zstandard comparison",
            "CRC32 detects accidental corruption but does not authenticate files",
            "No claim of universal LRSC compression superiority"
        ],
        "summary": summary,
    }

    destination = OUT / "real_data_summary.json"
    destination.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    print()
    print("PASS: EXTERNAL DATA CODEC COMPARISON")
    print("Total windows:", len(rows))
    print("Report:", destination)


if __name__ == "__main__":
    main()
