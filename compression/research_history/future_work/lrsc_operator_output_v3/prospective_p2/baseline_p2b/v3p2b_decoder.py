"""Independent LRSC operator-output V3-P2B reference decoder.

Format P2B1 version 1. No generator, original signal, or preimage access.
The transform used by mode 2 is a conventional periodic 1-D Laplacian.
"""
from __future__ import annotations
import math
import struct
import zlib

MAGIC = b"P2B1"
N = 99
HEADER = struct.Struct("<4sBBBBH")
# Header: magic, version, representation, bytes/float, entropy ID, samples
# Modes: 0=dense output, 1=sparse output, 2=sparse Laplacian preimage
# Entropy: 0=raw, 1=zlib, 2=Zstandard


def _unpack_coefficients(raw: bytes, precision: int) -> tuple[float, ...]:
    if precision not in (2, 4, 8):
        raise ValueError("Unknown precision")
    kind = {2: "e", 4: "f", 8: "d"}[precision]
    if len(raw) % precision:
        raise ValueError("Incomplete coefficient")
    return struct.unpack("<" + kind * (len(raw) // precision), raw)


def _decompress(packed: bytes, compression: int, limit: int) -> bytes:
    if compression == 0:
        raw = packed
    elif compression == 1:
        obj = zlib.decompressobj()
        raw = obj.decompress(packed, limit + 1)
        if not obj.eof or obj.unused_data or obj.unconsumed_tail:
            raise ValueError("Invalid compressed payload")
        raw += obj.flush()
    elif compression == 2:
        import zstandard as zstd
        raw = zstd.ZstdDecompressor().decompress(packed, max_output_size=limit)
    else:
        raise ValueError("Unknown entropy mode")
    if len(raw) > limit:
        raise ValueError("Payload too large")
    return raw


def decode(blob: bytes) -> tuple[float, ...]:
    """Decode self-contained stream to 99 float64-compatible values."""
    blob = bytes(blob)
    if len(blob) < HEADER.size + 4:
        raise ValueError("Truncated stream")

    magic, version, mode, precision, compression, n = HEADER.unpack_from(blob)
    if (magic, version, n) != (MAGIC, 1, N):
        raise ValueError("Unrecognized format")
    if mode not in (0, 1, 2):
        raise ValueError("Invalid representation mode")
    if precision not in (2, 4, 8) or (mode != 0 and precision == 8):
        raise ValueError("Invalid coefficient precision")

    expected_crc = struct.unpack("<I", blob[-4:])[0]
    actual_crc = zlib.crc32(blob[:-4]) & 0xffffffff
    if expected_crc != actual_crc:
        raise ValueError("CRC mismatch")

    maximum = N * precision if mode == 0 else 1 + N * (precision + 1)
    payload = _decompress(blob[HEADER.size:-4], compression, maximum)

    if mode == 0:
        if len(payload) != N * precision:
            raise ValueError("Invalid dense payload size")
        output = _unpack_coefficients(payload, precision)
    else:
        if not payload:
            raise ValueError("Missing sparse count")
        count = payload[0]
        if count > N or len(payload) != 1 + count * (1 + precision):
            raise ValueError("Invalid sparse payload size")
        indices = payload[1:1+count]
        if any(index >= N for index in indices):
            raise ValueError("Sparse index out of bounds")
        if any(a >= b for a, b in zip(indices, indices[1:])):
            raise ValueError("Sparse indices not strictly increasing")
        coeffs = _unpack_coefficients(payload[1+count:], precision)
        values = [0.0] * N
        for index, value in zip(indices, coeffs):
            values[index] = value
        if mode == 1:
            output = tuple(values)
        else:
            output = tuple(
                (values[(i-1) % N] + values[(i+1) % N]) / 2.0 - values[i]
                for i in range(N)
            )

    if len(output) != N or not all(math.isfinite(v) for v in output):
        raise ValueError("Nonfinite or incomplete output")
    return tuple(output)
