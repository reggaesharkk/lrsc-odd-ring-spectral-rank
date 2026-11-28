"""Zstd adapter: python-zstandard on Windows; libzstd ctypes fallback on Linux.

This module does not implement format authentication. The comparator decoder
checks CRC/headers and enforces the expected uncompressed payload size.
"""
from __future__ import annotations
import ctypes
import ctypes.util
import os

try:
    import zstandard as zstd
except ImportError:
    zstd = None

_LIB = None


def _lib():
    global _LIB
    if _LIB is not None:
        return _LIB
    filename = ctypes.util.find_library('zstd')
    if not filename:
        raise RuntimeError('Zstandard unavailable: install zstandard into the Python environment')
    x = ctypes.CDLL(filename)
    pvoid = ctypes.c_void_p
    size = ctypes.c_size_t
    x.ZSTD_compressBound.argtypes = [size]
    x.ZSTD_compressBound.restype = size
    x.ZSTD_compress.argtypes = [pvoid, size, pvoid, size, ctypes.c_int]
    x.ZSTD_compress.restype = size
    x.ZSTD_decompress.argtypes = [pvoid, size, pvoid, size]
    x.ZSTD_decompress.restype = size
    x.ZSTD_isError.argtypes = [size]
    x.ZSTD_isError.restype = ctypes.c_uint
    x.ZSTD_findFrameCompressedSize.argtypes = [pvoid, size]
    x.ZSTD_findFrameCompressedSize.restype = size
    x.ZSTD_versionNumber.argtypes = []
    x.ZSTD_versionNumber.restype = ctypes.c_uint
    _LIB = x
    return x


def implementation():
    if zstd is not None:
        return {'backend': 'python-zstandard', 'version': zstd.__version__}
    return {'backend': 'libzstd-ctypes', 'version_number': int(_lib().ZSTD_versionNumber())}


def _buffer(data: bytes):
    # create_string_buffer appends a NUL, but we explicitly supply the length.
    return ctypes.create_string_buffer(data)


def compress(data: bytes, level: int = 9) -> bytes:
    if zstd is not None:
        return zstd.ZstdCompressor(level=level, write_content_size=True).compress(data)
    lib = _lib()
    src = _buffer(data)
    bound = int(lib.ZSTD_compressBound(len(data)))
    dst = ctypes.create_string_buffer(bound)
    n = int(lib.ZSTD_compress(dst, bound, src, len(data), level))
    if lib.ZSTD_isError(n):
        raise ValueError('libzstd compression error')
    return dst.raw[:n]


def decompress_exact(data: bytes, expected: int) -> bytes:
    if expected <= 0 or expected > 792:
        raise ValueError('Zstd uncompressed target exceeds fixed limit')
    if zstd is not None:
        try:
            out = zstd.ZstdDecompressor().decompress(
                data, max_output_size=expected, allow_extra_data=False)
        except zstd.ZstdError as exc:
            raise ValueError('Invalid Zstd payload') from exc
        if len(out) != expected:
            raise ValueError('Incorrect Zstd decoded length')
        return out
    lib = _lib()
    src = _buffer(data)
    frame_size = int(lib.ZSTD_findFrameCompressedSize(src, len(data)))
    if lib.ZSTD_isError(frame_size) or frame_size != len(data):
        raise ValueError('Trailing or invalid Zstd frame')
    dst = ctypes.create_string_buffer(expected)
    n = int(lib.ZSTD_decompress(dst, expected, src, len(data)))
    if lib.ZSTD_isError(n) or n != expected:
        raise ValueError('Invalid Zstd content length')
    return dst.raw[:expected]
