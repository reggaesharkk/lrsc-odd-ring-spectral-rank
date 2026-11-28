"""V3-P2B prospective synthetic *development-only* baseline comparison.

All encoding candidates receive ONLY one 99-sample output signal, never
source x, source preimage z, seed, family, or known support. All measured
files are complete P2B1 containers with CRC32 and a visible mode field.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import zlib
from collections import Counter

import numpy as np
import zstandard as zstd
from v3p2b_decoder import decode, HEADER, MAGIC, N

TOL = 0.001
COMPRESSIONS = (0, 1, 2)
PRECISIONS = (2, 4, 8)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pack_float(values, precision):
    if precision not in PRECISIONS:
        raise ValueError("Invalid precision")
    fmt = {2: "e", 4: "f", 8: "d"}[precision]
    return struct.pack("<" + fmt * len(values), *[float(x) for x in values])


def make_blob(mode, precision, compression, payload):
    if compression == 0:
        encoded = payload
    elif compression == 1:
        encoded = zlib.compress(payload, level=9)
    elif compression == 2:
        encoded = zstd.ZstdCompressor(level=9).compress(payload)
    else:
        raise ValueError("Invalid compressor")
    body = HEADER.pack(MAGIC, 1, mode, precision, compression, N) + encoded
    return body + struct.pack("<I", zlib.crc32(body) & 0xffffffff)


def inverse_laplacian_from_output_only(y):
    """Fix the constant gauge using the median; strictly source blind."""
    eigen = np.cos(2 * np.pi * np.arange(N) / N) - 1.0
    spectrum = np.fft.fft(y)
    coeffs = np.zeros(N, dtype=np.complex128)
    coeffs[1:] = spectrum[1:] / eigen[1:]
    z = np.fft.ifft(coeffs).real
    return z - np.median(z)


def sparsify(values):
    """Discard only numerical zeros; same rule for both sparse modes."""
    values = np.asarray(values, dtype=np.float64)
    threshold = max(1e-10, 1e-8 * float(np.max(np.abs(values))))
    indices = np.flatnonzero(np.abs(values) > threshold)
    return indices, values[indices]


def encode_candidates(y):
    """Generate 21 baseline candidates from y alone; no metadata access."""
    if np.shape(y) != (N,) or not np.isfinite(y).all():
        raise ValueError("Expected finite 99-sample output")
    z = inverse_laplacian_from_output_only(y)
    for mode in (0, 1, 2):
        if mode == 0:
            values = y
            support = None
            precision_list = PRECISIONS
        else:
            values = y if mode == 1 else z
            support, values = sparsify(values)
            precision_list = (2, 4)
        for precision in precision_list:
            try:
                if mode == 0:
                    payload = pack_float(values, precision)
                else:
                    if len(support) > 99:
                        raise AssertionError("Bad support")
                    payload = (bytes([len(support)])
                               + bytes(int(v) for v in support)
                               + pack_float(values, precision))
            except (OverflowError, struct.error):
                continue
            for compression in COMPRESSIONS:
                label = (f"{('dense','sparse_output','sparse_preimage')[mode]}"
                         f"_fp{precision*8}_"
                         f"{('raw','zlib','zstd')[compression]}")
                yield label, mode, make_blob(mode, precision, compression, payload)


def rel_error(y, decoded):
    denom = float(np.linalg.norm(y))
    diff = float(np.linalg.norm(y - decoded))
    return diff / denom if denom else (0.0 if diff == 0.0 else math.inf)


def check_manifest(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 7:
        raise RuntimeError("Expected seven development lock entries")
    for row in rows:
        src = Path(row["Path"])
        if not src.is_file() or sha(src).lower() != row["SHA256"].lower():
            raise RuntimeError(f"Development evidence mismatch: {src}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    root, out = args.root, args.out
    p2 = root / "results/lrsc_operator_output_v3/p2_development"
    work = root / "future_work/lrsc_operator_output_v3/prospective_p2"
    check_manifest(work / "V3_P2_DEVELOPMENT_SHA256.csv")

    if out.exists():
        raise RuntimeError("Output path already exists; refusing overwrite")
    raw_path = p2 / "development_outputs.npy"
    index_path = p2 / "development_index.json"
    meta = json.loads(index_path.read_text(encoding="utf-8-sig"))
    dataset = np.load(raw_path, allow_pickle=False)
    if sha(raw_path).lower() != meta["dataset_sha256"].lower():
        raise RuntimeError("Dataset SHA mismatch")
    if dataset.shape != (96, N) or dataset.dtype != np.dtype("<f8"):
        raise RuntimeError("Unexpected development array shape/dtype")
    if len(meta["rows"]) != 96:
        raise RuntimeError("Expected 96 index records")

    # Create output only after all preliminary evidence checks succeed.
    streams = out / "winner_streams"
    streams.mkdir(parents=True)
    records = []
    mode_counts = Counter()
    family_cases = {x: [] for x in
                    ("lrsc_sparse", "generic_sparse", "lrsc_rough")}
    for i, y in enumerate(dataset):
        idx = meta["rows"][i]
        if idx["index"] != i:
            raise RuntimeError("Index mismatch")
        if hashlib.sha256(y.tobytes()).hexdigest() != idx["output_sha256"]:
            raise RuntimeError(f"Row {i} SHA mismatch")

        # Crucial boundary: candidates receive only the y array.
        candidates = {}
        for label, mode, blob in encode_candidates(y):
            reconstructed = np.asarray(decode(blob), dtype=np.float64)
            error = rel_error(y, reconstructed)
            if error <= TOL:
                candidates[label] = (len(blob), error, blob, mode)
                damaged = bytearray(blob)
                damaged[-1] ^= 0x01
                try:
                    decode(damaged)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Corrupt stream accepted")
        if not candidates:
            raise RuntimeError(f"No passing codec for index {i}")

        ordered = sorted(candidates, key=lambda label: (candidates[label][0], label))
        baseline_labels = [k for k in ordered if not k.startswith("sparse_preimage_")]
        if not baseline_labels:
            raise RuntimeError("Missing nonpreimage baseline")
        winner = ordered[0]
        baseline = baseline_labels[0]
        size, error, blob, mode = candidates[winner]
        base_size = candidates[baseline][0]
        path = streams / f"{i:03d}.p2b"
        with path.open("xb") as f:
            f.write(blob)
        if sha(path) != hashlib.sha256(blob).hexdigest():
            raise RuntimeError("Stream SHA mismatch")
        if rel_error(y, np.array(decode(path.read_bytes()))) > TOL:
            raise RuntimeError("Saved stream did not decode")
        mode_counts[winner] += 1
        record = {
            "index": i, "seed": idx["seed"], "replicate": idx["replicate"],
            "family": idx["family"],
            "best_nonpreimage_mode": baseline,
            "best_nonpreimage_bytes": base_size,
            "best_overall_mode": winner,
            "best_overall_bytes": size,
            "additional_preimage_bytes_saved": base_size - size,
            "preimage_strict_win": size < base_size,
            "relative_l2_error": error,
            "winner_sha256": hashlib.sha256(blob).hexdigest(),
        }
        family_cases[idx["family"]].append(record)
        records.append(record)
        if (i + 1) % 16 == 0:
            print(f"Decoded and verified {i+1}/96 bitstreams", flush=True)

    if len(records) != 96 or any(len(rows) != 32 for rows in family_cases.values()):
        raise RuntimeError("Case scope mismatch")
    with (out / "p2b_cases.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    summary = {}
    for family, rows in family_cases.items():
        summary[family] = {
            "cases": len(rows),
            "best_nonpreimage_total_bytes": sum(r["best_nonpreimage_bytes"] for r in rows),
            "best_overall_total_bytes": sum(r["best_overall_bytes"] for r in rows),
            "preimage_strict_wins": sum(r["preimage_strict_win"] for r in rows),
            "additional_preimage_bytes_saved": sum(r["additional_preimage_bytes_saved"] for r in rows),
            "max_relative_l2_error": max(r["relative_l2_error"] for r in rows),
            "winner_modes": dict(Counter(r["best_overall_mode"] for r in rows)),
        }
    report = {
        "status": "V3_P2B_BASELINE_DEVELOPMENT_ONLY",
        "development_cases": 96,
        "new_final_cases_evaluated": 0,
        "historical_final_cases_evaluated": 0,
        "tolerance": TOL,
        "file_format": "P2B1 self-contained v1; 10-byte header, 4-byte CRC32",
        "baseline_modes_tested": 21,
        "selector_overhead": "Mode, precision and compressor IDs stored in each file header",
        "encoder_privileged_input": "No; encoded samples only, audit metadata not passed",
        "representation": "Generic sparse periodic Laplacian inverse, not LRSC-specific",
        "zstandard_version": zstd.__version__,
        "numpy_version": np.__version__,
        "source_sha256": sha(Path(__file__)),
        "decoder_sha256": sha(Path(__file__).with_name("v3p2b_decoder.py")),
        "data_sha256": sha(raw_path),
        "index_sha256": sha(index_path),
        "overall_nonpreimage_bytes": sum(r["best_nonpreimage_bytes"] for r in records),
        "overall_best_bytes": sum(r["best_overall_bytes"] for r in records),
        "overall_additional_preimage_bytes_saved": sum(r["additional_preimage_bytes_saved"] for r in records),
        "families": summary,
        "limitations": [
            "Development-only; no reserved final data generated or accessed",
            "All inputs are synthetic periodic 99-sample operator outputs",
            "Per-window minimum across 21 modes is an adaptive dispatcher baseline",
            "No standalone LRSC-specific candidate has been frozen",
            "Seed-level uncertainty and broader natural data remain to be evaluated",
        ],
    }
    (out / "p2b_summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    print("\nPASS: V3-P2B 96 DEVELOPMENT OUTPUTS INDEPENDENTLY DECODED")
    print("Final holdout: NOT GENERATED OR EVALUATED")
    print("LRSC-specific candidate: NOT FROZEN")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
