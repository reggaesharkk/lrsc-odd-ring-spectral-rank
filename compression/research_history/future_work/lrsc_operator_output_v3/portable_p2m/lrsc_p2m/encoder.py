"""Portable P2M encoder, matching P2J's fixed two-mode selection policy.

No paths, prior code imports, historical summaries, family labels, metadata,
seeds, original measurements, or source/preimage x are needed at encode time.

This intentionally ports the exact *P2C index mode zero* arithmetic, not P2B's
separate sparse-preimage format. Both existing on-disk magic bytes are retained.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import struct
import zlib

import numpy as np

from .decoder import decode
from .metric import N, TOL, relative_l2

P2B_HEADER = struct.Struct('<4sBBBBH')
P2C_HEADER = struct.Struct('<4sBBH')
CRC = struct.Struct('<I')


@dataclass(frozen=True)
class Selection:
    blob: bytes
    mode: str
    error: float
    priority: int


def _pack_float(values: np.ndarray, precision: int) -> bytes:
    kind = {2: 'e', 4: 'f', 8: 'd'}[precision]
    return struct.pack('<' + kind * len(values), *(float(x) for x in values))


def _dense(y: np.ndarray, precision: int, compression: int) -> bytes:
    """Byte-for-byte P2B make_blob(0, precision, compression, pack_float(...))."""
    raw = _pack_float(y, precision)
    payload = zlib.compress(raw, level=9) if compression == 1 else raw
    body = P2B_HEADER.pack(b'P2B1', 1, 0, precision, compression, N) + payload
    return body + CRC.pack(zlib.crc32(body) & 0xffffffff)


def _p2c_index(y: np.ndarray) -> bytes | None:
    """P2C encode(y, 0), unchanged numerical order and support rules.

    The original P2C algorithm uses a median gauge for an inverse periodic
    Laplacian, a max(1e-10, 1e-8*max(abs(z))) cutoff, and an FP16 sparse index
    payload. The output is meaningful ONLY if a fresh decode passes the L2 gate.
    """
    with np.errstate(over='ignore', invalid='ignore', under='ignore', divide='ignore'):
        eigen = np.cos(2 * np.pi * np.arange(N) / N) - 1.0
        coefficients = np.zeros(N, dtype=complex)
        spectrum = np.fft.fft(y)
        coefficients[1:] = spectrum[1:] / eigen[1:]
        z = np.fft.ifft(coefficients).real
        z -= np.median(z)
        cutoff = max(1e-10, 1e-8 * float(np.max(np.abs(z))))
        z[np.abs(z) < cutoff] = 0.0

    # Fail closed on extreme/nonfinite intermediate states; no distortion claim.
    if not np.isfinite(z).all():
        return None
    mask = z != 0
    if int(mask.sum()) >= N / 2:
        return None
    positions = np.flatnonzero(mask).tolist()
    metadata = bytes([len(positions)]) + bytes(positions)
    try:
        raw_values = struct.pack('<' + str(len(positions)) + 'e',
                                 *(float(z[p]) for p in positions))
    except (OverflowError, ValueError, struct.error):
        return None
    body = P2C_HEADER.pack(b'L3C1', 1, 0, N) + metadata + raw_values
    return body + CRC.pack(zlib.crc32(body) & 0xffffffff)


class Encoder:
    """Small immutable policy, independent of filesystem configuration.

    1. Compare valid dense FP16+zlib and P2C index outputs by COMPLETE bytes.
    2. Tie: P2B dense (priority 0) before P2C index (priority 1).
    3. Only if neither passes, try FP32 raw, then FP64 raw with exact payload.

    Both source and decoder perform rejection checks, with relative L2 against
    the supplied original y. Decoding alone cannot prove source fidelity.
    """

    MODES = {'P2B:dense_fp16_zlib': 0, 'P2C:index': 1,
             'P2B:dense_fp32_raw': 2, 'P2B:dense_fp64_raw': 3}

    def __init__(self) -> None:
        # No filesystem references, source imports, or optional dependencies.
        pass

    @classmethod
    def _validate(cls, y: np.ndarray, blob: bytes | None,
                  name: str) -> Selection | None:
        if blob is None:
            return None
        try:
            # Decoder checks accepted format, version, CRC, sizes and finiteness.
            reconstructed = decode(blob)
            error = relative_l2(y, reconstructed)
        except (ValueError, TypeError, OverflowError, struct.error):
            return None
        if not math.isfinite(error) or error > TOL:
            return None
        return Selection(bytes(blob), name, error, cls.MODES[name])

    def encode(self, values) -> Selection:
        try:
            y = np.asarray(values, dtype=np.float64)
        except (ValueError, TypeError, OverflowError) as exc:
            raise ValueError('P2M requires 99 finite FP64 samples') from exc
        if y.shape != (N,) or not bool(np.isfinite(y).all()):
            raise ValueError('P2M requires 99 finite FP64 samples')

        try:
            sparse_blob = _p2c_index(y)
        except (ValueError, OverflowError, FloatingPointError, struct.error):
            sparse_blob = None
        sparse = self._validate(y, sparse_blob, 'P2C:index')

        try:
            dense_blob = _dense(y, 2, 1)
        except (ValueError, OverflowError, FloatingPointError, struct.error):
            dense_blob = None
        dense = self._validate(y, dense_blob, 'P2B:dense_fp16_zlib')

        passing = [candidate for candidate in (dense, sparse) if candidate is not None]
        if passing:
            return min(passing, key=lambda c: (len(c.blob), c.priority))

        try:
            fp32_blob = _dense(y, 4, 0)
        except (ValueError, OverflowError, FloatingPointError, struct.error):
            fp32_blob = None
        fp32 = self._validate(y, fp32_blob, 'P2B:dense_fp32_raw')
        if fp32 is not None:
            return fp32

        fp64_blob = _dense(y, 8, 0)
        fp64 = self._validate(y, fp64_blob, 'P2B:dense_fp64_raw')
        if fp64 is None:
            raise RuntimeError('Exact FP64 fallback did not decode; refusing output')
        if fp64.blob[P2B_HEADER.size:-CRC.size] != _pack_float(y, 8):
            raise RuntimeError('FP64 payload changed input sample bits')
        return fp64
