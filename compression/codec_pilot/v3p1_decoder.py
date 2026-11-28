"""Standalone decoder for LRO1 version 1. Does not import encoder code."""
import math
import struct
import zlib
import zstandard as zstd

M = 99
HEADER = struct.Struct('<4sBBBH')


def stencil(z):
    return [0.5 * (z[(i-1) % M] + z[(i+1) % M]) - z[i]
            for i in range(M)]


def decode(blob):
    blob = bytes(blob)
    if len(blob) < HEADER.size + 4:
        raise ValueError('Truncated file')
    magic, version, mode, width, count = HEADER.unpack_from(blob)
    if magic != b'LRO1' or version != 1 or mode not in range(6):
        raise ValueError('Unsupported header')
    checksum = struct.unpack_from('<I', blob, len(blob)-4)[0]
    if zlib.crc32(blob[:-4]) & 0xffffffff != checksum:
        raise ValueError('CRC mismatch')
    payload = blob[HEADER.size:-4]
    if mode == 0:
        if width or count or payload:
            raise ValueError('Noncanonical zero encoding')
        return [0.0] * M
    if width not in (2, 4):
        raise ValueError('Unsupported coefficient width')
    number_fmt = '<e' if width == 2 else '<f'
    if mode in (1, 2):
        if count > M or len(payload) != count * (width + 1):
            raise ValueError('Sparse payload size mismatch')
        values = [0.0] * M
        previous = -1
        for j in range(count):
            offset = j * (width + 1)
            index = payload[offset]
            if index <= previous or index >= M:
                raise ValueError('Invalid sparse position')
            values[index] = struct.unpack_from(number_fmt, payload, offset+1)[0]
            previous = index
        result = stencil(values) if mode == 2 else values
    else:
        if count != M:
            raise ValueError('Wrong signal length')
        if mode == 3:
            raw = payload
        elif mode == 4:
            raw = zstd.ZstdDecompressor().decompress(
                payload, max_output_size=M * width)
        else:
            inflater = zlib.decompressobj()
            raw = inflater.decompress(payload, M*width + 1)
            if not inflater.eof or inflater.unused_data or inflater.unconsumed_tail:
                raise ValueError('Invalid compressed stream')
        if len(raw) != M * width:
            raise ValueError('Wrong decompressed size')
        result = list(struct.unpack('<99' + ('e' if width == 2 else 'f'), raw))
    if not all(math.isfinite(v) for v in result):
        raise ValueError('Nonfinite decoded result')
    return result
