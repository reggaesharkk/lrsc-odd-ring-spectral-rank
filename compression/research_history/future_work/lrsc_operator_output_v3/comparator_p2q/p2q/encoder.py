"""P2Q comparator encoders. No data/source-specific knobs or historical paths.

Generic sparse control encodes the TARGET y in an identity dictionary rather
than inverse-Laplacian preimage z, using the same K indices and FP16 precision
when the support-matched experiment requests K. This is not an LRSC-specific
ablation; it is one generic structural control among several.
"""
from __future__ import annotations
import math
import struct
import zlib
from dataclasses import dataclass
import numpy as np
from .decoder import decode, N, DENSE, SPARSE, MODE_SPEC
from .zstd_backend import compress as zstd_compress


def checked(values) -> np.ndarray:
    y=np.asarray(values,dtype=np.float64)
    if y.shape!=(N,) or not np.isfinite(y).all():
        raise ValueError('Requires 99 finite float64 samples')
    return y


def raw_pack(y: np.ndarray, precision: int) -> bytes:
    try:
        return struct.pack('<'+{2:'e',4:'f',8:'d'}[precision]*N,*(float(v) for v in y))
    except (OverflowError,ValueError,struct.error) as exc:
        raise ValueError('FP packing failed') from exc


def dense(values, mode: int) -> bytes:
    y=checked(values)
    if mode not in MODE_SPEC:
        raise ValueError('Unsupported mode')
    precision,cmode=MODE_SPEC[mode]
    raw=raw_pack(y,precision)
    if cmode==1:
        payload=zlib.compress(raw,level=9)
    elif cmode==2:
        payload=zstd_compress(raw,level=9)
    else:
        payload=raw
    body=DENSE.pack(b'C2Q1',1,mode,precision,cmode,N)+payload
    return body+struct.pack('<I',zlib.crc32(body)&0xffffffff)


def sparse_index(values,k:int) -> bytes:
    y=checked(values)
    if not isinstance(k,int) or isinstance(k,bool) or k<0 or k>N:
        raise ValueError('K out of bounds')
    # Stable top-K: negative magnitude, then original index; serialize sorted indices.
    order=sorted(range(N),key=lambda i:(-abs(float(y[i])),i))
    indices=sorted(order[:k])
    positions=bytes(indices)
    try:
        coefficients=struct.pack('<'+'e'*k,*(float(y[i]) for i in indices))
    except (OverflowError,ValueError,struct.error) as exc:
        raise ValueError('FP16 sparse coefficient packing failed') from exc
    body=SPARSE.pack(b'G2S1',1,0,N)+bytes([k])+positions+coefficients
    return body+struct.pack('<I',zlib.crc32(body)&0xffffffff)


def mode_name(mode):
    return {0:'raw_fp64',1:'raw_fp32',2:'dense_fp16_zlib',3:'dense_fp16_zstd'}[mode]
