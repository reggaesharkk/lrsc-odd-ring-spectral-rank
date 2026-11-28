"""Fourier, orthonormal DCT-II, Haar and Zstandard baselines."""
import math
import struct
import zlib
from functools import lru_cache

import numpy as np
import zstandard as zstd

from extra_decoder import decode

N = 99
LIMIT = np.finfo(np.float16).max
HDR = struct.Struct("<4sBBHH")
ZHD = struct.Struct("<4sBBH")

MODES = {
    1: "sparse_Fourier",
    2: "DCT",
    3: "Haar_wavelet",
    4: "zstd_FP16",
    5: "zstd_FP32",
}


def error(x, y):
    norm = float(np.linalg.norm(x))
    difference = float(np.linalg.norm(x - y))
    return difference / norm if norm else (
        0.0 if difference == 0.0 else float("inf")
    )


@lru_cache(maxsize=1)
def dct_basis():
    k = np.arange(N)[:, None]
    n = np.arange(N)[None, :]
    basis = np.cos(math.pi * k * (n + 0.5) / N)
    basis[0] *= math.sqrt(1/N)
    basis[1:] *= math.sqrt(2/N)
    return basis


def haar_forward(x):
    values = np.pad(
        np.asarray(x, dtype=np.float64),
        (0, 128-N), mode="reflect"
    )

    for length in (128, 64, 32, 16, 8, 4, 2):
        a = (
            values[:length:2] + values[1:length:2]
        ) / math.sqrt(2)
        d = (
            values[:length:2] - values[1:length:2]
        ) / math.sqrt(2)
        values[:length] = np.concatenate([a, d])

    return values


@lru_cache(maxsize=1)
def haar_basis():
    basis = np.zeros((128, 99), dtype=np.float64)

    for index in range(128):
        values = np.zeros(128)
        values[index] = 1.0

        length = 1
        while length < 128:
            reconstructed = np.empty(2*length)
            reconstructed[::2] = (
                values[:length] + values[length:2*length]
            ) / math.sqrt(2)
            reconstructed[1::2] = (
                values[:length] - values[length:2*length]
            ) / math.sqrt(2)
            values[:2*length] = reconstructed
            length *= 2

        basis[index] = values[:99]

    return basis


def pack_transform(mode, entries):
    entries = sorted(entries)
    payload = bytearray()

    for index, value in entries:
        if mode == 1:
            payload.extend(struct.pack(
                "<Bee", index, value.real, value.imag
            ))
        else:
            payload.extend(struct.pack(
                "<Be", index, float(value)
            ))

    body = (
        HDR.pack(b"P2T1", 1, mode, N, len(entries))
        + bytes(payload)
    )
    return body + struct.pack(
        "<I", zlib.crc32(body) & 0xffffffff
    )


def encode_transform(x, mode, tolerance=0.001):
    if mode == 1:
        coefficients = np.fft.rfft(x) / N
        energy = np.abs(coefficients)**2
        energy[1:] *= 2
        order = np.argsort(-energy, kind="stable")
        n = np.arange(N)
        cosine = np.cos(
            2*math.pi*np.outer(np.arange(50), n)/N
        )
        sine = np.sin(
            2*math.pi*np.outer(np.arange(50), n)/N
        )
    elif mode == 2:
        basis = dct_basis()
        coefficients = basis @ x
        order = np.argsort(
            -np.abs(coefficients), kind="stable"
        )
    elif mode == 3:
        coefficients = haar_forward(x)
        basis = haar_basis()
        order = np.argsort(
            -np.abs(coefficients), kind="stable"
        )
    else:
        raise ValueError("Unknown transform mode")

    reconstructed = np.zeros(N, dtype=np.float64)
    entries = []

    for idx in order:
        idx = int(idx)
        value = coefficients[idx]

        if mode == 1:
            if max(abs(value.real), abs(value.imag)) > LIMIT:
                return None
            q = complex(
                float(np.float16(value.real)),
                float(np.float16(value.imag))
            )
            if idx == 0:
                reconstructed += q.real
            else:
                reconstructed += 2 * (
                    q.real*cosine[idx] - q.imag*sine[idx]
                )
        else:
            if abs(float(value)) > LIMIT:
                return None
            q = float(np.float16(value))
            reconstructed += q * basis[idx]

        entries.append((idx, q))

        if error(x, reconstructed) <= tolerance:
            blob = pack_transform(mode, entries)
            independently_decoded = np.asarray(
                decode(blob), dtype=np.float64
            )
            if error(x, independently_decoded) <= tolerance:
                return blob

    return None


def encode_zstd(x, mode):
    if mode == 4:
        if float(np.max(np.abs(x))) > LIMIT:
            return None
        raw = x.astype("<f2").tobytes()
    elif mode == 5:
        raw = x.astype("<f4").tobytes()
    else:
        raise ValueError("Unknown Zstandard mode")

    compressed = zstd.ZstdCompressor(level=9).compress(raw)
    body = ZHD.pack(b"P2Z1", 1, mode, N) + compressed
    return body + struct.pack(
        "<I", zlib.crc32(body) & 0xffffffff
    )


def encode(x, mode):
    x = np.asarray(x, dtype=np.float64)

    if x.shape != (N,) or not np.isfinite(x).all():
        raise ValueError("Expected 99 finite float64 samples")

    if mode <= 3:
        return encode_transform(x, mode)
    return encode_zstd(x, mode)
