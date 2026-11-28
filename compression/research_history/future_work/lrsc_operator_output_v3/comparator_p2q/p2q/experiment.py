"""Comparator policies, explicit baseline fallbacks, independent decoding.

A method is only eligible at tolerance if its on-disk decoded output passes
relative L2. Raw FP64 is the guaranteed no-exclusion fallback. Selection byte
count includes the complete self-identifying stream. No hidden codebook/state.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from .encoder import dense, sparse_index
from .decoder import decode

TOL=0.001


def stable_error(ref,rec):
    a=tuple(map(float,ref)); b=tuple(map(float,rec))
    if len(a)!=99 or len(b)!=99 or not all(math.isfinite(v) for v in a+b):
        return math.inf
    scale=max(abs(v) for v in a)
    if scale==0:
        return 0.0 if all(v==0 for v in b) else math.inf
    diff=tuple(x-y for x,y in zip(a,b))
    if not all(math.isfinite(v) for v in diff):
        return math.inf
    e_scale=max(abs(v) for v in diff)
    if e_scale==0:
        return 0.0
    return (e_scale/scale)*(math.hypot(*(v/e_scale for v in diff))/math.hypot(*(v/scale for v in a)))


@dataclass(frozen=True)
class Tested:
    label:str
    blob: bytes
    error:float
    direct_pass:bool
    fallback:bool


def trial(values, label, blob):
    if blob is None:
        return None
    try:
        decoded=decode(blob)
        e=stable_error(values,decoded)
        if not math.isfinite(e):
            return None
        return Tested(label,blob,e,e<=TOL,False)
    except (ValueError,TypeError,OverflowError,RuntimeError):
        return None


def baseline(values, name, candidate, fallback32, fallback64):
    if name=='raw_fp64':
        result=fallback64
    else:
        result=candidate
        if result is None or not result.direct_pass:
            result=fallback32 if fallback32 is not None and fallback32.direct_pass else fallback64
    if result is None or not result.direct_pass:
        raise RuntimeError('No valid comparator fallback')
    return Tested(result.label,result.blob,result.error, bool(candidate and candidate.direct_pass), result is not candidate)


def generic_search(values):
    # Objective: shortest valid all-inclusive generic-index bitstream, tie small K.
    # K=0..99 is fixed BEFORE data; no learned codebooks, metadata, or tuned limit.
    for k in range(100):
        try:
            blob=sparse_index(values,k)
        except (ValueError,OverflowError):
            continue
        c=trial(values,f'generic_identity_sparse_K{k}',blob)
        if c is not None and c.direct_pass:
            return c
    return None
