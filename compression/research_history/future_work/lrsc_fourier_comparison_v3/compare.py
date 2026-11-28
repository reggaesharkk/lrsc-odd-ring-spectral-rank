"""LRSC v3: fixed codec vs adaptive LRSC vs sparse Fourier.

Each candidate is serialized and decoded, including headers,
channel metadata and CRC32. Same relative L2 tolerance.
"""
import csv
import hashlib
import importlib.util
import json
import struct
import zlib
from collections import Counter
from pathlib import Path

import numpy as np

V2_PATH = Path(
    r"D:\2111\future_work\lrsc_adaptive_v2"
    r"\adaptive_probe.py"
)
OUT = Path(r"D:\2111\results\v3")

if "matrix = D[:, sorted(selected)]" not in (
    V2_PATH.read_text(encoding="utf-8-sig")
):
    raise RuntimeError("Corrected v2 source required")

spec = importlib.util.spec_from_file_location(
    "adaptive_v2", V2_PATH
)
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)

codec = v2.codec
M = codec.M
HDR = struct.Struct("<4sH")
CRC = struct.Struct("<I")


def fft_decode(blob):
    if len(blob) < HDR.size + 7 + CRC.size:
        raise ValueError("Truncated FFT file")

    magic, count = HDR.unpack_from(blob)

    if magic != b"FFT2" or count != M:
        raise ValueError("Invalid FFT format")

    expected = CRC.unpack(blob[-4:])[0]

    if zlib.crc32(blob[:-4]) & 0xffffffff != expected:
        raise ValueError("FFT checksum mismatch")

    bitmap = int.from_bytes(
        blob[HDR.size:HDR.size + 7], "little"
    )

    if bitmap >> 50:
        raise ValueError("Invalid FFT bitmap")

    indices = [
        i for i in range(50)
        if bitmap & (1 << i)
    ]

    payload = blob[HDR.size + 7:-4]

    if len(payload) != 4 * len(indices):
        raise ValueError("Invalid FFT coefficient count")

    pairs = np.frombuffer(
        payload, dtype="<f2"
    ).astype(np.float64).reshape(-1, 2)

    if not np.isfinite(pairs).all():
        raise ValueError("Invalid FFT coefficients")

    coefficients = np.zeros(50, dtype=np.complex128)

    for index, (real, imag) in zip(indices, pairs):
        coefficients[index] = real + 1j * imag

    return np.fft.irfft(coefficients * M, n=M)


def fft_encode(signal):
    coefficients = np.fft.rfft(signal) / M

    energy = np.abs(coefficients) ** 2
    energy[1:] *= 2

    order = np.argsort(-energy, kind="stable")
    selected = []

    for index in order:
        selected.append(int(index))
        indices = sorted(selected)

        values = coefficients[indices]

        if not np.isfinite(values).all():
            continue

        limit = np.finfo(np.float16).max

        if np.max(np.abs(values)) > limit:
            continue

        pairs = np.empty(
            (len(indices), 2), dtype="<f2"
        )
        pairs[:, 0] = values.real
        pairs[:, 1] = values.imag

        bitmap = sum(1 << i for i in indices)

        body = (
            HDR.pack(b"FFT2", M)
            + bitmap.to_bytes(7, "little")
            + pairs.tobytes()
        )

        blob = body + CRC.pack(
            zlib.crc32(body) & 0xffffffff
        )

        reconstructed = fft_decode(blob)
        error = codec.relative_error(
            signal, reconstructed
        )

        if np.isfinite(error) and error <= codec.TOL:
            return blob

    return None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []

    # Same seed and same signal generators as corrected v2.
    for trial in range(16):
        signals = v2.signal_families(trial)

        for family, signal in signals.items():
            base, _, _, _ = codec.encode(signal)
            adaptive = v2.adaptive_encode(signal)
            fourier = fft_encode(signal)

            candidates = {
                "v1_fixed": (
                    base, codec.decode
                )
            }

            if adaptive is not None:
                candidates["adaptive_LRSC"] = (
                    adaptive[0], codec.decode
                )

            if fourier is not None:
                candidates["sparse_Fourier"] = (
                    fourier, fft_decode
                )

            winner = min(
                candidates,
                key=lambda name: len(candidates[name][0])
            )

            encoded, decoder = candidates[winner]
            decoded = decoder(encoded)

            error = codec.relative_error(
                signal, decoded
            )

            assert np.isfinite(error)
            assert error <= codec.TOL

            rows.append({
                "family": family,
                "trial": trial,
                "winner": winner,
                "v1_bytes": len(base),
                "adaptive_lrsc_bytes": (
                    len(adaptive[0])
                    if adaptive else None
                ),
                "sparse_fourier_bytes": (
                    len(fourier)
                    if fourier else None
                ),
                "winning_bytes": len(encoded),
                "relative_l2_error": error,
                "sha256": hashlib.sha256(
                    encoded
                ).hexdigest(),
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
        subset = [
            r for r in rows if r["family"] == family
        ]

        summary[family] = {
            "cases": len(subset),
            "winner_counts": dict(Counter(
                r["winner"] for r in subset
            )),
            "mean_v1_bytes": sum(
                r["v1_bytes"] for r in subset
            ) / len(subset),
            "mean_best_bytes": sum(
                r["winning_bytes"] for r in subset
            ) / len(subset),
            "maximum_error": max(
                r["relative_l2_error"] for r in subset
            ),
        }

    report = {
        "experiment": "LRSC_v3_sparse_Fourier_comparison",
        "status": "experimental_not_certified",
        "cases": len(rows),
        "tolerance": codec.TOL,
        "numpy": np.__version__,
        "v2_source_sha256": hashlib.sha256(
            V2_PATH.read_bytes()
        ).hexdigest(),
        "important_limits": [
            "Signals use the same seeded generators as v2.",
            "This FFT2 comparator is new, not the original v0 codec.",
            "FFT2 uses FP16 complex coefficients.",
            "All sizes include serialized metadata and CRC32.",
            "Comparison is not yet against external datasets.",
            "Decoders have not been independently implemented."
        ],
        "summary": summary,
    }

    (OUT / "comparison_summary.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    print("\nPASS: 112 THREE-WAY CODEC COMPARISONS")
    print("Saved:", OUT)


if __name__ == "__main__":
    main()
