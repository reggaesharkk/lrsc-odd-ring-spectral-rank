"""Independent scalar and piecewise-linear development encoders for M3b."""
from __future__ import annotations

import hashlib
import math
import struct
import time
import zlib

import numpy as np

from m3b_wire import (
    BLOCK_HEADER,
    PIECEWISE_MAGIC,
    SCALAR_MAGIC,
    SELECTOR_MAGIC,
    SERIES_HEADER,
    SERIES_HEADER_BYTES,
    decode_constant,
    decode_piecewise,
    decode_selector,
)

PRECISIONS = ((2, "<e"), (4, "<f"), (8, "<d"))


def _series_header(magic: bytes, samples: int) -> bytes:
    prefix = SERIES_HEADER.pack(magic, 1, 256, samples)
    return prefix + struct.pack("<I", zlib.crc32(prefix) & 0xFFFFFFFF)


def _block_crc(body: bytes) -> bytes:
    return body + struct.pack("<I", zlib.crc32(body) & 0xFFFFFFFF)


def _error(reference: np.ndarray, reconstruction: np.ndarray) -> tuple[float, float]:
    delta = [float(a) - float(b) for a, b in zip(reference, reconstruction)]
    return math.hypot(*delta), max((abs(v) for v in delta), default=0.0)


def _limits(x: np.ndarray, start: int, end: int, tau: float) -> tuple[float, float]:
    block_n = end - start
    norm = math.hypot(*(float(v) for v in x))
    value_range = float(np.max(x)) - float(np.min(x))
    return tau * math.sqrt(block_n / len(x)) * norm, tau * value_range


def _passes(reference: np.ndarray, reconstruction: np.ndarray, l2_budget: float, max_budget: float, joint: bool) -> bool:
    l2, maximum = _error(reference, reconstruction)
    return l2 <= l2_budget and (not joint or maximum <= max_budget)


def encode_constant(x, tau: float, joint: bool, block_size: int = 256) -> tuple[bytes, dict]:
    started = time.perf_counter()
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 1 or len(x) == 0 or not np.isfinite(x).all():
        raise ValueError("constant encoder requires a finite nonempty vector")
    frames = []
    widths = []
    scalar_blocks = 0
    raw_blocks = 0
    search_seconds = 0.0
    for start in range(0, len(x), block_size):
        block = x[start : start + block_size]
        budget, max_budget = _limits(x, start, start + len(block), tau)
        mean = math.fsum(float(v) for v in block) / len(block)
        passing = []
        search_started = time.perf_counter()
        for width, fmt in PRECISIONS:
            try:
                scalar = struct.pack(fmt, mean)
                value = float(struct.unpack(fmt, scalar)[0])
            except (OverflowError, struct.error):
                continue
            body = BLOCK_HEADER.pack(0, len(block), width, 0) + scalar
            frame = _block_crc(body)
            candidate_stream = _series_header(SCALAR_MAGIC, len(block)) + frame
            recon = np.asarray(decode_constant(candidate_stream), dtype=np.float64)
            if recon.shape != block.shape or not _passes(block, recon, budget, max_budget, joint):
                continue
            passing.append((len(frame), width, frame))
        search_seconds += time.perf_counter() - search_started
        if passing:
            _, width, frame = min(passing, key=lambda item: (item[0], item[1], item[2]))
            scalar_blocks += 1
            widths.append(width * 8)
            frames.append(frame)
        else:
            body = BLOCK_HEADER.pack(1, len(block), 8, 0) + block.astype("<f8", copy=False).tobytes()
            frames.append(_block_crc(body))
            raw_blocks += 1
            widths.append(64)
    stream = _series_header(SCALAR_MAGIC, len(x)) + b"".join(frames)
    decoded = np.asarray(decode_constant(stream), dtype=np.float64)
    if decoded.shape != x.shape:
        raise AssertionError("constant decoder length mismatch")
    l2, maximum = _error(x, decoded)
    norm = math.hypot(*(float(v) for v in x))
    value_range = float(np.max(x)) - float(np.min(x))
    rel = l2 / norm if norm else (0.0 if l2 == 0 else math.inf)
    nmax = maximum / value_range if value_range else (0.0 if maximum == 0 else math.inf)
    if rel > tau or (joint and nmax > tau):
        # Whole-series raw fallback is deterministic and preserves every bit.
        stream = _series_header(SCALAR_MAGIC, len(x)) + b"".join(
            _block_crc(BLOCK_HEADER.pack(1, len(x[start : start + block_size]), 8, 0) +
                       x[start : start + block_size].astype("<f8", copy=False).tobytes())
            for start in range(0, len(x), block_size)
        )
        decoded = np.asarray(decode_constant(stream), dtype=np.float64)
        scalar_blocks = 0
        raw_blocks = math.ceil(len(x) / block_size)
        widths = [64] * raw_blocks
    return stream, {
        "encoding_seconds": time.perf_counter() - started,
        "search_seconds": search_seconds,
        "search_candidates": 3 * math.ceil(len(x) / block_size),
        "scalar_blocks": scalar_blocks,
        "raw_blocks": raw_blocks,
        "anchor_widths_bits": widths,
        "decoded": decoded,
    }


def _quantize_anchors(values: np.ndarray, indices: list[int], fmt: str) -> tuple[bytes, list[float]]:
    packed = struct.pack("<" + fmt[-1] * len(indices), *(float(values[i]) for i in indices))
    unpacked = [float(v) for v in struct.unpack("<" + fmt[-1] * len(indices), packed)]
    return packed, unpacked


def _interpolate(n: int, indices: list[int], anchors: list[float]) -> np.ndarray:
    if n == 1:
        return np.asarray(anchors, dtype=np.float64)
    return np.interp(np.arange(n, dtype=np.float64), np.asarray(indices), np.asarray(anchors)).astype(np.float64)


def _piecewise_frame(block: np.ndarray, width: int, indices: list[int]) -> tuple[bytes, np.ndarray]:
    fmt = {2: "<e", 4: "<f", 8: "<d"}[width]
    anchors_blob, anchors = _quantize_anchors(block, indices, fmt)
    body = BLOCK_HEADER.pack(0, len(block), width, len(indices)) + bytes(indices) + anchors_blob
    return _block_crc(body), _interpolate(len(block), indices, anchors)


def _piecewise_for_width(block: np.ndarray, width: int, l2_budget: float, max_budget: float, joint: bool) -> bytes | None:
    n = len(block)
    if n == 1:
        indices = [0]
    else:
        indices = [0, n - 1]
    try:
        for _ in range(max(1, n - 1)):
            frame, reconstruction = _piecewise_frame(block, width, indices)
            if _passes(block, reconstruction, l2_budget, max_budget, joint):
                return frame
            residual = [abs(float(a) - float(b)) for a, b in zip(block, reconstruction)]
            candidates = [i for i in range(n) if i not in set(indices)]
            if not candidates:
                return None
            chosen = max(candidates, key=lambda i: (residual[i], -i))
            indices.append(chosen)
            indices.sort()
    except (OverflowError, struct.error):
        return None
    return None


def encode_piecewise(x, tau: float, joint: bool, block_size: int = 256) -> tuple[bytes, dict]:
    started = time.perf_counter()
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 1 or len(x) == 0 or not np.isfinite(x).all():
        raise ValueError("piecewise encoder requires a finite nonempty vector")
    frames = []
    widths = []
    knots = []
    raw_blocks = 0
    search_seconds = 0.0
    search_candidates = 0
    for start in range(0, len(x), block_size):
        block = x[start : start + block_size]
        budget, max_budget = _limits(x, start, start + len(block), tau)
        raw_body = BLOCK_HEADER.pack(1, len(block), 8, 0) + block.astype("<f8", copy=False).tobytes()
        raw_frame = _block_crc(raw_body)
        passing = [(len(raw_frame), 64, 0, raw_frame)]
        search_started = time.perf_counter()
        for width, fmt in PRECISIONS:
            search_candidates += 1
            frame = _piecewise_for_width(block, width, budget, max_budget, joint)
            if frame is None:
                continue
            decoded_block = np.asarray(decode_piecewise(_series_header(PIECEWISE_MAGIC, len(block)) + frame), dtype=np.float64)
            if not _passes(block, decoded_block, budget, max_budget, joint):
                continue
            knot_count = BLOCK_HEADER.unpack_from(frame)[3]
            passing.append((len(frame), width, knot_count, frame))
        search_seconds += time.perf_counter() - search_started
        _, width, knot_count, frame = min(passing, key=lambda item: (item[0], item[1], item[2], item[3]))
        widths.append(width * 8)
        knots.append(knot_count)
        frames.append(frame)
        if BLOCK_HEADER.unpack_from(frame)[0] == 1:
            raw_blocks += 1
            # The chosen raw fallback carries no knot indices.
            knots[-1] = 0
    stream = _series_header(PIECEWISE_MAGIC, len(x)) + b"".join(frames)
    decoded = np.asarray(decode_piecewise(stream), dtype=np.float64)
    l2, maximum = _error(x, decoded)
    norm = math.hypot(*(float(v) for v in x))
    value_range = float(np.max(x)) - float(np.min(x))
    rel = l2 / norm if norm else (0.0 if l2 == 0 else math.inf)
    nmax = maximum / value_range if value_range else (0.0 if maximum == 0 else math.inf)
    if rel > tau or (joint and nmax > tau):
        stream = _series_header(PIECEWISE_MAGIC, len(x)) + b"".join(
            _block_crc(BLOCK_HEADER.pack(1, len(x[start : start + block_size]), 8, 0) +
                       x[start : start + block_size].astype("<f8", copy=False).tobytes())
            for start in range(0, len(x), block_size)
        )
        decoded = np.asarray(decode_piecewise(stream), dtype=np.float64)
        raw_blocks = math.ceil(len(x) / block_size)
        widths = [64] * raw_blocks
        knots = [0] * raw_blocks
    return stream, {
        "encoding_seconds": time.perf_counter() - started,
        "search_seconds": search_seconds,
        "search_candidates": search_candidates,
        "raw_blocks": raw_blocks,
        "anchor_widths_bits": widths,
        "knot_counts": knots,
        "split_budget_per_block": "block_length - 2",
        "decoded": decoded,
    }


def wrap_selector(payload: bytes, mode_id: int) -> bytes:
    if not 1 <= mode_id <= 255:
        raise ValueError("selector mode ID out of byte range")
    prefix = SELECTOR_MAGIC + bytes([mode_id]) + payload
    return prefix + struct.pack("<I", zlib.crc32(prefix) & 0xFFFFFFFF)


def decode_selector(data: bytes) -> tuple[int, bytes]:
    from m3b_wire import decode_selector as decode
    return decode(data)


def crc_corruption_test(stream: bytes, decoder) -> bool:
    if not stream:
        raise ValueError("empty test stream")
    corrupt = bytearray(stream)
    corrupt[-1] ^= 1
    try:
        decoder(bytes(corrupt))
    except ValueError:
        return True
    return False
