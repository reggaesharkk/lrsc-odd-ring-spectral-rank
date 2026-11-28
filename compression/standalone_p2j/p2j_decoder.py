"""P2J read-only, independent decoder. No encoder or historical code imports.

Accepted complete containers (no P2J outer wrapper):
 - L3C1/v1/index/99: P2C sparse FP16 index codec
 - P2B1/v1/dense/99: FP16+zlib; raw FP32; raw FP64
Header and CRC included in every stored blob. Strict maximum input size.
"""
from __future__ import annotations
import math
import struct
import zlib

N = 99
MAX_BLOB = 4096
P2B_HEADER = struct.Struct('<4sBBBBH')
P2C_HEADER = struct.Struct('<4sBBH')
_ALLOWED_P2B = {(2, 1), (4, 0), (8, 0)}


def _crc_ok(blob: bytes) -> None:
    if len(blob) < 4 or (zlib.crc32(blob[:-4]) & 0xffffffff) != struct.unpack_from('<I', blob, len(blob)-4)[0]:
        raise ValueError('CRC mismatch')


def _decode_p2b(blob: bytes) -> tuple[float, ...]:
    if len(blob) < P2B_HEADER.size+4:
        raise ValueError('Truncated P2B')
    magic, version, mode, precision, compression, n = P2B_HEADER.unpack_from(blob)
    if (magic, version, mode, n) != (b'P2B1', 1, 0, N):
        raise ValueError('Unsupported P2B version/mode/length')
    if (precision, compression) not in _ALLOWED_P2B:
        raise ValueError('P2B mode outside locked P2J policy')
    _crc_ok(blob)
    encoded = blob[P2B_HEADER.size:-4]
    expected = N * precision
    if compression == 1:
        dec = zlib.decompressobj()
        raw = dec.decompress(encoded, expected+1)
        if len(raw) != expected or not dec.eof or dec.unused_data or dec.unconsumed_tail:
            raise ValueError('Truncated, trailing, or oversized DEFLATE payload')
        if dec.flush():
            raise ValueError('Unexpected deferred output')
    else:
        raw = encoded
        if len(raw) != expected:
            raise ValueError('Wrong dense payload length')
    value_fmt = {2:'e', 4:'f', 8:'d'}[precision]
    decoded = struct.unpack('<' + N * value_fmt, raw)
    if not all(math.isfinite(v) for v in decoded):
        raise ValueError('Non-finite output')
    return decoded


def _decode_p2c(blob: bytes) -> tuple[float, ...]:
    if len(blob) < P2C_HEADER.size + 1 + 4:
        raise ValueError('Truncated P2C')
    magic, version, mode, n = P2C_HEADER.unpack_from(blob)
    if (magic, version, mode, n) != (b'L3C1', 1, 0, N):
        raise ValueError('Unsupported P2C version/mode/length')
    _crc_ok(blob)
    payload = blob[P2C_HEADER.size:-4]
    count = payload[0]
    if count > N or len(payload) != 1+3*count:
        raise ValueError('Invalid index payload size')
    indices = list(payload[1:1+count])
    if any(i >= N for i in indices) or any(x >= y for x,y in zip(indices,indices[1:])):
        raise ValueError('Index out of bounds, repeated, or unsorted')
    values = struct.unpack('<' + count * 'e', payload[1+count:])
    if not all(math.isfinite(v) for v in values):
        raise ValueError('Non-finite FP16 coefficient')
    z = [0.0] * N
    for i, v in zip(indices, values):
        z[i] = v
    # Matches original P2C index decoder's operator arithmetic.
    output = tuple(0.5*(z[(i-1)%N]+z[(i+1)%N])-z[i] for i in range(N))
    if not all(math.isfinite(v) for v in output):
        raise ValueError('Non-finite reconstructed output')
    return output


def decode(blob: bytes) -> tuple[float,...]:
    if not isinstance(blob, (bytes, bytearray, memoryview)):
        raise ValueError('Expected bytes-like stream')
    if len(blob) > MAX_BLOB or len(blob) < 13:
        raise ValueError('Unsupported stream length')
    blob = bytes(blob)
    magic = blob[:4]
    if magic == b'P2B1':
        return _decode_p2b(blob)
    if magic == b'L3C1':
        return _decode_p2c(blob)
    raise ValueError('Unknown codec magic')
