"""Independent M3b scalar, piecewise-linear, and selector-envelope decoders."""
from __future__ import annotations

import math
import struct
import zlib

import numpy as np

SCALAR_MAGIC = b"P10M3BC\0"
PIECEWISE_MAGIC = b"P10M3BL\0"
SELECTOR_MAGIC = b"P10M3B\0\x01"
SERIES_HEADER = struct.Struct("<8sBHQ")
BLOCK_HEADER = struct.Struct("<BHBH")
SERIES_HEADER_BYTES = SERIES_HEADER.size + 4


def _check_crc(data: bytes, offset: int, end: int) -> int:
    if end - offset < 4:
        raise ValueError("truncated block CRC")
    expected = struct.unpack_from("<I", data, end - 4)[0]
    actual = zlib.crc32(data[offset : end - 4]) & 0xFFFFFFFF
    if actual != expected:
        raise ValueError("block CRC mismatch")
    return end


def _read_header(data: bytes, expected_magic: bytes) -> tuple[int, int]:
    if len(data) < SERIES_HEADER_BYTES:
        raise ValueError("truncated series header")
    magic, version, block_size, samples = SERIES_HEADER.unpack_from(data)
    expected = struct.unpack_from("<I", data, SERIES_HEADER.size)[0]
    actual = zlib.crc32(data[: SERIES_HEADER.size]) & 0xFFFFFFFF
    if magic != expected_magic or version != 1 or block_size != 256 or samples <= 0:
        raise ValueError("invalid series header")
    if expected != actual:
        raise ValueError("series header CRC mismatch")
    return samples, block_size


def _decode_scalar(data: bytes, dtype: str) -> list[float]:
    if dtype not in ("<e", "<f", "<d"):
        raise ValueError("invalid scalar width")
    total, _ = _read_header(data, SCALAR_MAGIC)
    p = SERIES_HEADER_BYTES
    result: list[float] = []
    while len(result) < total:
        start = p
        if len(data) - p < BLOCK_HEADER.size + 4:
            raise ValueError("truncated scalar block")
        mode, count, width, extra = BLOCK_HEADER.unpack_from(data, p)
        p += BLOCK_HEADER.size
        if count <= 0 or count > 256 or extra != 0:
            raise ValueError("invalid scalar block metadata")
        if mode == 0:
            if width not in (2, 4, 8) or len(data) - p < width + 4:
                raise ValueError("invalid scalar payload length")
            fmt = {2: "<e", 4: "<f", 8: "<d"}[width]
            value = struct.unpack_from(fmt, data, p)[0]
            p += width
            values = [float(value)] * count
        elif mode == 1:
            if width != 8 or len(data) - p < count * 8 + 4:
                raise ValueError("invalid raw fallback payload")
            values = list(struct.unpack_from("<" + "d" * count, data, p))
            p += count * 8
        else:
            raise ValueError("unknown scalar block mode")
        _check_crc(data, start, p + 4)
        p += 4
        if not all(math.isfinite(v) for v in values):
            raise ValueError("nonfinite scalar reconstruction")
        result.extend(values)
    if len(result) != total or p != len(data):
        raise ValueError("trailing scalar stream bytes")
    return result


def decode_constant(data: bytes) -> list[float]:
    return _decode_scalar(data, "<d")


def _decode_piecewise(data: bytes) -> list[float]:
    total, _ = _read_header(data, PIECEWISE_MAGIC)
    p = SERIES_HEADER_BYTES
    result: list[float] = []
    while len(result) < total:
        start = p
        if len(data) - p < BLOCK_HEADER.size + 4:
            raise ValueError("truncated piecewise block")
        mode, count, width, knots = BLOCK_HEADER.unpack_from(data, p)
        p += BLOCK_HEADER.size
        if count <= 0 or count > 256:
            raise ValueError("invalid piecewise block length")
        if mode == 1:
            if width != 8 or knots != 0 or len(data) - p < count * 8 + 4:
                raise ValueError("invalid piecewise raw fallback")
            values = list(struct.unpack_from("<" + "d" * count, data, p))
            p += count * 8
        elif mode == 0:
            if width not in (2, 4, 8) or knots <= 0 or knots > count:
                raise ValueError("invalid piecewise knot metadata")
            need = knots + knots * width + 4
            if len(data) - p < need:
                raise ValueError("truncated piecewise knots")
            indices = list(data[p : p + knots])
            p += knots
            if indices[0] != 0 or indices[-1] != count - 1:
                if count != 1 or indices != [0]:
                    raise ValueError("piecewise endpoints are missing")
            if any(a >= b for a, b in zip(indices, indices[1:])):
                raise ValueError("piecewise indices are not increasing")
            fmt = {2: "<e", 4: "<f", 8: "<d"}[width]
            anchors = [float(v[0]) for v in struct.iter_unpack(fmt, data[p : p + knots * width])]
            p += knots * width
            if not all(math.isfinite(v) for v in anchors):
                raise ValueError("nonfinite piecewise anchor")
            if count == 1:
                values = anchors
            else:
                values = np.interp(np.arange(count, dtype=np.float64), np.asarray(indices), np.asarray(anchors)).tolist()
        else:
            raise ValueError("unknown piecewise block mode")
        _check_crc(data, start, p + 4)
        p += 4
        if len(values) != count or not all(math.isfinite(v) for v in values):
            raise ValueError("invalid piecewise reconstruction")
        result.extend(float(v) for v in values)
    if len(result) != total or p != len(data):
        raise ValueError("piecewise stream dimensions or trailing bytes")
    return result


def decode_piecewise(data: bytes) -> list[float]:
    return _decode_piecewise(data)


def decode_selector(data: bytes) -> tuple[int, bytes]:
    if len(data) < 13 or data[:8] != SELECTOR_MAGIC:
        raise ValueError("invalid selector envelope")
    mode_id = data[8]
    expected = struct.unpack_from("<I", data, len(data) - 4)[0]
    actual = zlib.crc32(data[:-4]) & 0xFFFFFFFF
    if expected != actual:
        raise ValueError("selector envelope CRC mismatch")
    return mode_id, data[9:-4]
