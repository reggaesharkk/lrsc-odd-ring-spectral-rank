"""LRSC experimental binary codec v1.
Self-contained files for fixed M=99, k=49, A=.5, theta=.08.
Not a certified or general-purpose compression algorithm.
"""
import hashlib
import json
import struct
import zlib
from pathlib import Path

import numpy as np

M, K, A, THETA = 99, 49, 0.5, 0.08
TOL = 0.001
WITNESS = (0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49)

HEADER = struct.Struct("<4sBBHHdd")
MODES = {
    1: "parameter_model",
    2: "lrsc_channels_fp16",
    3: "raw_fp32",
    4: "zlib_fp32",
    5: "raw_fp64",
}

OUT = Path(r"D:\2111\results\v1\bitstream")


def reference():
    n = np.arange(M)
    x = 1 + A * np.cos(2 * np.pi * K * n / M)
    left = np.roll(x, 1)
    right = np.roll(x, -1)

    j = x - np.minimum(np.minimum(left, x), right)
    stress = 0.5 * ((x-left)**2 + (x-right)**2)
    mask = (stress > THETA).astype(float)

    hj = np.fft.fft(j) / M
    hm = np.fft.fft(mask) / M
    hy = np.fft.fft(mask * j) / M

    stencil = np.cos(2*np.pi*n/M) - 1
    target = np.fft.ifft(stencil * hy).real

    V = np.zeros((50, M), dtype=np.complex128)
    V[0] = stencil * hj[0] * hm

    for r in range(1, 50):
        V[r] = stencil * (
            hj[r] * np.roll(hm, r)
            + hj[M-r] * np.roll(hm, M-r)
        )

    dictionary = np.fft.ifft(V, axis=1).real.T
    return target, dictionary


def pack(mode, payload):
    header = HEADER.pack(b"LRC1", 1, mode, M, K, A, THETA)
    body = header + payload
    checksum = zlib.crc32(body) & 0xffffffff
    return body + struct.pack("<I", checksum)


def decode(blob):
    blob = bytes(blob)

    if len(blob) < HEADER.size + 4:
        raise ValueError("Truncated file")

    magic, version, mode, m, k, a, theta = (
        HEADER.unpack_from(blob)
    )

    if magic != b"LRC1" or version != 1:
        raise ValueError("Invalid format")

    if (m, k, a, theta) != (M, K, A, THETA):
        raise ValueError("Unsupported model parameters")

    expected = struct.unpack("<I", blob[-4:])[0]
    actual = zlib.crc32(blob[:-4]) & 0xffffffff

    if actual != expected:
        raise ValueError("Checksum mismatch")

    payload = blob[HEADER.size:-4]

    if mode == 1:
        if payload:
            raise ValueError("Unexpected model payload")
        return reference()[0]

    if mode == 2:
        if len(payload) < 7:
            raise ValueError("Missing channel bitmap")

        bitmap = int.from_bytes(payload[:7], "little")
        if bitmap >> 50:
            raise ValueError("Invalid channel bitmap")

        indices = [
            i for i in range(50)
            if bitmap & (1 << i)
        ]

        if not indices or len(payload) != 7 + 2*len(indices):
            raise ValueError("Invalid coefficient payload")

        coeffs = np.frombuffer(
            payload[7:], dtype="<f2"
        ).astype(np.float64)

        if not np.isfinite(coeffs).all():
            raise ValueError("Invalid coefficient")

        dictionary = reference()[1]
        return dictionary[:, indices] @ coeffs

    if mode == 3:
        if len(payload) != M*4:
            raise ValueError("Invalid FP32 size")
        return np.frombuffer(
            payload, dtype="<f4"
        ).astype(np.float64)

    if mode == 4:
        inflated = zlib.decompress(payload)
        if len(inflated) != M*4:
            raise ValueError("Invalid decompressed size")
        return np.frombuffer(
            inflated, dtype="<f4"
        ).astype(np.float64)

    if mode == 5:
        if len(payload) != M*8:
            raise ValueError("Invalid FP64 size")
        return np.frombuffer(
            payload, dtype="<f8"
        ).copy()

    raise ValueError("Unknown encoding mode")


def relative_error(original, reconstructed):
    norm = np.linalg.norm(original)
    diff = np.linalg.norm(original - reconstructed)
    return float(diff / norm) if norm else float(diff)


def encode(signal):
    signal = np.asarray(signal, dtype=np.float64)

    if signal.shape != (M,) or not np.isfinite(signal).all():
        raise ValueError("Expected 99 finite float64 samples")

    target, dictionary = reference()

    selected = dictionary[:, WITNESS]
    coefficients64 = np.linalg.lstsq(
        selected, signal, rcond=1e-12
    )[0]

    # Reject FP16 before casting if the fit is out of range.
    limit = np.finfo(np.float16).max
    safe_fp16 = (
        np.isfinite(coefficients64).all()
        and np.all(np.abs(coefficients64) <= limit)
    )

    coefficients = (
        coefficients64.astype("<f2")
        if safe_fp16 else None
    )

    bitmap = sum(1 << i for i in WITNESS)

    fp32 = signal.astype("<f4").tobytes()
    fp64 = signal.astype("<f8").tobytes()

    candidates = [
        (1, b""),
        (3, fp32),
        (4, zlib.compress(fp32)),
        (5, fp64),
    ]

    if coefficients is not None:
        candidates.append((
            2,
            bitmap.to_bytes(7, "little")
            + coefficients.tobytes()
        ))

    measurements = []
    passing = []

    for mode, payload in candidates:
        blob = pack(mode, payload)
        reconstructed = decode(blob)
        err = relative_error(signal, reconstructed)

        passed = bool(np.isfinite(err) and err <= TOL)

        measurements.append({
            "mode": MODES[mode],
            "actual_file_bytes": len(blob),
            "relative_l2_error": err,
            "passes": passed,
        })

        if passed:
            passing.append((len(blob), mode, blob, err))

    if not passing:
        raise AssertionError("No encoding passed")

    _, mode, encoded, error = min(passing)

    return encoded, mode, error, measurements


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    target, dictionary = reference()

    # Deliberately constructed positive control:
    # a signal belonging to the 11-channel span.
    weights = np.array([
        1.0, -0.5, 1.25, 0.75, -1.0, 0.25,
        1.0, -0.5, 0.75, 1.0, 1.25
    ])

    signals = {
        "LRSC_fixed_target": target,
        "synthetic_channel_mixture": (
            dictionary[:, WITNESS] @ weights
        ),
        "random_control": (
            np.random.default_rng(2026).standard_normal(M)
        ),
    }

    rows = []

    for name, signal in signals.items():
        blob, mode, err, measurements = encode(signal)

        path = OUT / (name + ".lrc1")
        path.write_bytes(blob)

        # Decoder must work from stored bytes only.
        restored = decode(path.read_bytes())
        assert relative_error(signal, restored) <= TOL

        # Corruption detection.
        damaged = bytearray(blob)
        damaged[-1] ^= 1

        try:
            decode(damaged)
        except ValueError:
            pass
        else:
            raise AssertionError("Corruption was accepted")

        row = {
            "signal": name,
            "chosen_mode": MODES[mode],
            "raw_float64_bytes": int(signal.nbytes),
            "encoded_file_bytes": len(blob),
            "observed_relative_l2": err,
            "sha256": hashlib.sha256(blob).hexdigest(),
            "candidate_measurements": measurements,
        }

        rows.append(row)

        print(
            f"{name}: {MODES[mode]}, "
            f"{len(blob)} bytes, error={err:.9g}"
        )

    report = {
        "status": "experimental_not_certified",
        "format": "LRC1",
        "tolerance": TOL,
        "model_parameters_included": True,
        "checksum": "CRC32, corruption detection only",
        "scientific_limit": (
            "The fixed target is generatable from its parameters. "
            "The 11-channel mixture is a constructed positive control. "
            "No general compression superiority is established."
        ),
        "results": rows,
    }

    (OUT / "bitstream_results.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print("\nPASS: encoded files decoded and CRC checked")
    print("Results:", OUT)


if __name__ == "__main__":
    main()
