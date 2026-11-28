"""LRSC Codec Lab v0: experimental real-DFT codec for fixed 99-sample signals.

This is conventional transform coding. It is NOT the frozen LRSC 11-channel
certificate, nor a formally certified rate/distortion guarantee.
"""
from __future__ import annotations

import math
import struct
import zlib
from typing import Sequence

M = 99
MAGIC = b"LRCL"
VERSION = 1
MODE_RAW64 = 0
MODE_ZLIB64 = 1
MODE_SPECTRAL32 = 2
MODE_FLOAT32 = 3
MODE_ZLIB32 = 4
HEADER = struct.Struct("<4sBBHd")  # magic, version, mode, n, claimed tolerance
SPECTRAL_PREFIX = struct.Struct("<fB")  # DC float32, pair count
PAIR = struct.Struct("<Bff")           # frequency, real32, imag32
RAW = struct.Struct("<99d")
FLOAT32 = struct.Struct("<99f")


class CodecError(ValueError):
    """Malformed input or unsupported bitstream."""


def _samples(values: Sequence[float]) -> tuple[float, ...]:
    if len(values) != M:
        raise CodecError(f"expected {M} values, got {len(values)}")
    values = tuple(float(v) for v in values)
    if any(not math.isfinite(v) for v in values):
        raise CodecError("all input samples must be finite")
    return values


def _header(mode: int, tolerance: float) -> bytes:
    return HEADER.pack(MAGIC, VERSION, mode, M, tolerance)


def _decode_spectral(body: bytes) -> tuple[float, ...]:
    if len(body) < SPECTRAL_PREFIX.size:
        raise CodecError("truncated spectral header")
    dc, count = SPECTRAL_PREFIX.unpack_from(body)
    if count > (M - 1) // 2:
        raise CodecError("invalid spectral pair count")
    if len(body) != SPECTRAL_PREFIX.size + count * PAIR.size:
        raise CodecError("spectral payload length mismatch")
    if not math.isfinite(dc):
        raise CodecError("nonfinite DC coefficient")
    pairs: list[tuple[int, float, float]] = []
    last = 0
    for i in range(count):
        k, re, im = PAIR.unpack_from(body, SPECTRAL_PREFIX.size + i * PAIR.size)
        if k <= last or k > (M - 1) // 2:
            raise CodecError("frequency indices must be unique and ascending")
        if not (math.isfinite(re) and math.isfinite(im)):
            raise CodecError("nonfinite Fourier coefficient")
        pairs.append((k, re, im))
        last = k
    out = []
    for t in range(M):
        val = float(dc)
        for k, re, im in pairs:
            angle = (2.0 * math.pi * k * t) / M
            val += 2.0 * (re * math.cos(angle) - im * math.sin(angle))
        if not math.isfinite(val):
            raise CodecError("nonfinite reconstructed sample")
        out.append(val)
    return tuple(out)


def _inflated(payload: bytes, expected: int) -> bytes:
    try:
        inflater = zlib.decompressobj()
        out = inflater.decompress(payload, expected + 1)
        if (len(out) != expected or not inflater.eof or
                inflater.unused_data or inflater.unconsumed_tail):
            raise CodecError("invalid compressed payload")
        out += inflater.flush()
    except zlib.error as e:
        raise CodecError("corrupted compressed payload") from e
    if len(out) != expected:
        raise CodecError("inflated payload length mismatch")
    return out


def decode(blob: bytes) -> tuple[float, ...]:
    """Decode a complete LRCL v1 bitstream; reject malformed or trailing bytes."""
    if not isinstance(blob, bytes):
        raise CodecError("expected bytes")
    if len(blob) < HEADER.size:
        raise CodecError("truncated header")
    magic, version, mode, length, tolerance = HEADER.unpack_from(blob)
    if magic != MAGIC or version != VERSION or length != M:
        raise CodecError("unsupported LRCL header")
    if not math.isfinite(tolerance) or tolerance < 0:
        raise CodecError("invalid recorded tolerance")
    body = blob[HEADER.size:]
    if mode == MODE_RAW64:
        if len(body) != RAW.size:
            raise CodecError("raw payload length mismatch")
        return _samples(RAW.unpack(body))
    if mode == MODE_ZLIB64:
        return _samples(RAW.unpack(_inflated(body, RAW.size)))
    if mode == MODE_FLOAT32:
        if len(body) != FLOAT32.size:
            raise CodecError("float32 payload length mismatch")
        return _samples(FLOAT32.unpack(body))
    if mode == MODE_ZLIB32:
        return _samples(FLOAT32.unpack(_inflated(body, FLOAT32.size)))
    if mode == MODE_SPECTRAL32:
        return _decode_spectral(body)
    raise CodecError("unknown codec mode")


def relative_l2(reference: Sequence[float], reconstructed: Sequence[float]) -> float:
    if len(reference) != len(reconstructed):
        raise CodecError("mismatched vector lengths")
    residual = math.hypot(*(float(a) - float(b) for a, b in zip(reference, reconstructed)))
    denominator = math.hypot(*(float(a) for a in reference))
    return residual / denominator if denominator else (0.0 if residual == 0.0 else math.inf)


def _dft(values: tuple[float, ...]) -> tuple[complex, ...]:
    """Normalized real-input DFT (one DC plus 49 conjugate-pair frequencies)."""
    coeffs: list[complex] = []
    for k in range((M - 1) // 2 + 1):
        re = math.fsum(v * math.cos(2 * math.pi * k * t / M) for t, v in enumerate(values)) / M
        im = -math.fsum(v * math.sin(2 * math.pi * k * t / M) for t, v in enumerate(values)) / M
        coeffs.append(complex(re, im))
    return tuple(coeffs)


def encode(values: Sequence[float], tolerance: float = 1e-3) -> bytes:
    """Return smallest passing lossless, float32, or Fourier bitstream.

    For lossy coding, the encoder decodes its own complete bitstream and
    measures the achieved *numerical* relative L2 error. If that exceeds the
    tolerance, it falls back to lossless. No formal or cross-platform error
    certificate is claimed, and this is not an LRSC channel-subset encoding.
    """
    x = _samples(values)
    tol = float(tolerance)
    if not math.isfinite(tol) or tol < 0:
        raise CodecError("tolerance must be finite and nonnegative")
    source = RAW.pack(*x)
    zipped = zlib.compress(source, level=9)
    best = (_header(MODE_ZLIB64, tol) + zipped if len(zipped) < len(source)
            else _header(MODE_RAW64, tol) + source)
    if tol == 0:
        return best

    # Fair, real bitstream baseline: a quantized float32 array, optionally
    # entropy coded. Accept it only after a full decoder round trip.
    try:
        f32 = FLOAT32.pack(*x)
        for mode, payload in ((MODE_FLOAT32, f32),
                              (MODE_ZLIB32, zlib.compress(f32, level=9))):
            candidate = _header(mode, tol) + payload
            if len(candidate) < len(best) and relative_l2(x, decode(candidate)) <= tol:
                best = candidate
    except (OverflowError, struct.error):
        pass

    try:
        coeffs = _dft(x)
        dc = struct.unpack("<f", struct.pack("<f", coeffs[0].real))[0]
        pair_order = sorted(range(1, (M - 1) // 2 + 1),
                            key=lambda k: (-abs(coeffs[k]) ** 2, k))
        quantized = {}
        for k in pair_order:
            re = struct.unpack("<f", struct.pack("<f", coeffs[k].real))[0]
            im = struct.unpack("<f", struct.pack("<f", coeffs[k].imag))[0]
            quantized[k] = (re, im)
        for count in range(0, len(pair_order) + 1):
            chosen = sorted(pair_order[:count])
            body = SPECTRAL_PREFIX.pack(dc, count)
            body += b"".join(PAIR.pack(k, *quantized[k]) for k in chosen)
            candidate = _header(MODE_SPECTRAL32, tol) + body
            if len(candidate) >= len(best):
                break
            observed = relative_l2(x, decode(candidate))
            if observed <= tol:
                return candidate
    except (OverflowError, ValueError):
        # Finite float64 values can still be outside float32's range.
        pass
    return best


def bitstream_info(blob: bytes) -> dict[str, float | int | str]:
    """Inspect a validated bitstream without inventing a compression claim."""
    decode(blob)  # strict validity check
    _, _, mode, n, tol = HEADER.unpack_from(blob)
    return {
        "mode": {MODE_RAW64: "raw64", MODE_ZLIB64: "zlib64",
                 MODE_SPECTRAL32: "spectral32", MODE_FLOAT32: "float32",
                 MODE_ZLIB32: "zlib32"}[mode],
        "n": n,
        "encoded_bytes": len(blob),
        "raw_float64_bytes": RAW.size,
        "ratio_raw64_to_encoded": RAW.size / len(blob),
        "requested_relative_l2_tolerance": tol,
    }
