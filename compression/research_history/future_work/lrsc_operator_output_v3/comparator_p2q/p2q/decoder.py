"""Independent, bounded decoder for P2Q-only baseline formats.

C2Q1/v1 N=99: modes 0 raw FP64, 1 raw FP32, 2 dense FP16+zlib,
3 dense FP16+zstd. G2S1/v1 N=99: generic direct-y sparse FP16 indices.
Payloads have complete headers and CRC32. CRC32 is not authentication.
"""
from __future__ import annotations
import math
import struct
import zlib
from .zstd_backend import decompress_exact

N = 99
MAX_BYTES = 4096
DENSE = struct.Struct('<4sBBBBH')
SPARSE = struct.Struct('<4sBBH')
MODE_SPEC = {0:(8,0), 1:(4,0), 2:(2,1), 3:(2,2)}


def _crc(data):
    if len(data) < 4 or (zlib.crc32(data[:-4]) & 0xffffffff) != struct.unpack_from('<I',data,len(data)-4)[0]:
        raise ValueError('CRC mismatch')


def decode(blob: bytes) -> tuple[float,...]:
    if not isinstance(blob,(bytes,bytearray,memoryview)) or not 13 <= len(blob) <= MAX_BYTES:
        raise ValueError('Malformed blob or excessive length')
    blob = bytes(blob)
    _crc(blob)
    if blob[:4] == b'C2Q1':
        if len(blob) < DENSE.size+4:
            raise ValueError('Short dense header')
        magic,ver,mode,precision,compression,n = DENSE.unpack_from(blob)
        if ver != 1 or mode not in MODE_SPEC or n != N or (precision,compression) != MODE_SPEC[mode]:
            raise ValueError('Unsupported dense format')
        payload = blob[DENSE.size:-4]
        expected = N*precision
        if compression == 0:
            raw = payload
        elif compression == 1:
            d = zlib.decompressobj()
            raw = d.decompress(payload,expected+1)
            if len(raw)!=expected or not d.eof or d.unconsumed_tail or d.unused_data or d.flush():
                raise ValueError('Invalid zlib payload')
        else:
            raw = decompress_exact(payload, expected)
        if len(raw)!=expected:
            raise ValueError('Dense payload length mismatch')
        out=struct.unpack('<'+{2:'e',4:'f',8:'d'}[precision]*N,raw)
    elif blob[:4] == b'G2S1':
        if len(blob) < SPARSE.size+1+4:
            raise ValueError('Short sparse header')
        _,ver,mode,n=SPARSE.unpack_from(blob)
        if (ver,mode,n)!=(1,0,N):
            raise ValueError('Unsupported generic sparse format')
        payload=blob[SPARSE.size:-4]
        k=payload[0]
        if k>N or len(payload)!=1+3*k:
            raise ValueError('Incorrect sparse length')
        indices=list(payload[1:1+k])
        if any(i>=N for i in indices) or any(a>=b for a,b in zip(indices,indices[1:])):
            raise ValueError('Invalid sparse support')
        values=struct.unpack('<'+'e'*k,payload[1+k:])
        y=[0.0]*N
        for i,val in zip(indices,values):
            y[i]=val
        out=tuple(y)
    else:
        raise ValueError('Unknown comparator format')
    if len(out)!=N or not all(math.isfinite(float(v)) for v in out):
        raise ValueError('Nonfinite comparator output')
    return tuple(float(v) for v in out)
