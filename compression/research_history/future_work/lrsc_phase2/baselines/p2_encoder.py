"""Phase II development baseline encoder."""
import struct
import zlib

import numpy as np

HEADER = struct.Struct("<4sBBH")
MODES = {
    1: "raw_FP16",
    2: "raw_FP32",
    3: "zlib_FP16",
    4: "zlib_FP32",
}


def encode(signal, mode):
    x = np.asarray(signal, dtype=np.float64)

    if x.shape != (99,) or not np.isfinite(x).all():
        raise ValueError("Expected 99 finite samples")

    if mode not in MODES:
        raise ValueError("Unknown mode")

    if mode in (1, 3):
        if np.max(np.abs(x)) > np.finfo(np.float16).max:
            return None
        raw = x.astype("<f2").tobytes()
    else:
        raw = x.astype("<f4").tobytes()

    payload = (
        zlib.compress(raw, level=9)
        if mode in (3, 4)
        else raw
    )

    body = HEADER.pack(b"P2B0", 1, mode, 99) + payload
    return body + struct.pack(
        "<I", zlib.crc32(body) & 0xffffffff
    )
