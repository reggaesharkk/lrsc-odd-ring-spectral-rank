"""Fair FP16 baselines for the existing LRSC v3 benchmark."""
import csv
import hashlib
import importlib.util
import json
import struct
import zlib
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\2111")
V3 = ROOT / "future_work/lrsc_fourier_comparison_v3/compare.py"
V3OUT = ROOT / "results/v3"
OUT = ROOT / "results/v4"

spec = importlib.util.spec_from_file_location("lrsc_v3", V3)
v3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v3)

codec = v3.codec

old_report = json.loads(
    (V3OUT / "comparison_summary.json").read_text()
)

# Refuse comparison if the seeded generator has changed.
actual_hash = hashlib.sha256(
    v3.V2_PATH.read_bytes()
).hexdigest()

if actual_hash != old_report["v2_source_sha256"]:
    raise RuntimeError("V2 generator changed since v3")

old_rows = list(csv.DictReader(
    (V3OUT / "comparison.csv").open(newline="")
))
assert len(old_rows) == 112

HEADER = struct.Struct("<4sBBH")
CRC = struct.Struct("<I")


def pack(mode, payload):
    body = HEADER.pack(b"R16B", 1, mode, codec.M) + payload
    return body + CRC.pack(zlib.crc32(body) & 0xffffffff)


def decode(blob):
    if len(blob) < HEADER.size + CRC.size:
        raise ValueError("Truncated file")

    magic, version, mode, count = HEADER.unpack_from(blob)

    if (magic, version, count) != (b"R16B", 1, codec.M):
        raise ValueError("Invalid header")

    if CRC.unpack(blob[-4:])[0] != (
        zlib.crc32(blob[:-4]) & 0xffffffff
    ):
        raise ValueError("Invalid checksum")

    payload = blob[HEADER.size:-4]

    if mode == 1:
        raw = payload
    elif mode == 2:
        raw = zlib.decompress(payload)
    else:
        raise ValueError("Invalid mode")

    if len(raw) != codec.M * 2:
        raise ValueError("Invalid data size")

    return np.frombuffer(
        raw, dtype="<f2"
    ).astype(np.float64)


def fp16_candidates(signal):
    if not np.isfinite(signal).all():
        return []

    if np.max(np.abs(signal)) > np.finfo(np.float16).max:
        return []

    raw = signal.astype("<f2").tobytes()

    candidates = []

    for name, mode, payload in (
        ("raw_FP16", 1, raw),
        ("zlib_FP16", 2, zlib.compress(raw)),
    ):
        blob = pack(mode, payload)
        restored = decode(blob)
        error = codec.relative_error(signal, restored)

        if error <= codec.TOL:
            candidates.append((name, blob, error))

    return candidates


rows = []
position = 0

# Recreate the exact same seeded signal families used in v3.
for trial in range(16):
    signals = v3.v2.signal_families(trial)

    for family, signal in signals.items():
        old = old_rows[position]
        position += 1

        assert old["family"] == family
        assert int(old["trial"]) == trial

        candidates = fp16_candidates(signal)
        old_bytes = int(old["winning_bytes"])

        new_name = old["winner"]
        new_bytes = old_bytes

        for name, blob, error in candidates:
            if len(blob) < new_bytes:
                new_name = name
                new_bytes = len(blob)

                # Verify corruption detection.
                damaged = bytearray(blob)
                damaged[-1] ^= 1

                try:
                    decode(damaged)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Bad CRC accepted")

        if family == "random_control" and trial == 0:
            for name, blob, _ in candidates:
                (OUT / f"random_trial0_{name}.r16b").write_bytes(
                    blob
                )

        rows.append({
            "trial": trial,
            "family": family,
            "v3_winner": old["winner"],
            "v3_bytes": old_bytes,
            "raw_FP16_bytes": next(
                (len(b) for n, b, _ in candidates
                 if n == "raw_FP16"), None
            ),
            "zlib_FP16_bytes": next(
                (len(b) for n, b, _ in candidates
                 if n == "zlib_FP16"), None
            ),
            "v4_winner": new_name,
            "v4_bytes": new_bytes,
            "bytes_saved_vs_v3": old_bytes - new_bytes,
        })

assert len(rows) == 112

with (OUT / "comparison.csv").open(
    "w", newline="", encoding="utf-8"
) as file:
    writer = csv.DictWriter(
        file, fieldnames=list(rows[0])
    )
    writer.writeheader()
    writer.writerows(rows)

summary = {}

for family in sorted({r["family"] for r in rows}):
    subset = [r for r in rows if r["family"] == family]

    summary[family] = {
        "cases": len(subset),
        "winner_counts": dict(Counter(
            r["v4_winner"] for r in subset
        )),
        "mean_v3_bytes": sum(
            r["v3_bytes"] for r in subset
        ) / len(subset),
        "mean_v4_bytes": sum(
            r["v4_bytes"] for r in subset
        ) / len(subset),
        "additional_bytes_saved": sum(
            r["bytes_saved_vs_v3"] for r in subset
        ),
    }

report = {
    "status": "experimental_not_certified",
    "cases": len(rows),
    "relative_l2_tolerance": codec.TOL,
    "v3_source_sha256": hashlib.sha256(
        V3.read_bytes()
    ).hexdigest(),
    "v2_source_sha256": actual_hash,
    "scope": (
        "Adds directly encoded FP16 controls to the "
        "existing seeded v3 benchmark. These are "
        "not external validation datasets."
    ),
    "summary": summary,
}

(OUT / "comparison_summary.json").write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8"
)

print(json.dumps(summary, indent=2))
print("\nPASS: 112 FAIR-PRECISION COMPARISONS")
print("Evidence:", OUT)
