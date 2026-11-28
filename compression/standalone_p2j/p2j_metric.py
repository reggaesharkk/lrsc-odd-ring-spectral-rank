"""Numerically stable, fail-closed relative L2 distortion (encoder-side only)."""
from __future__ import annotations
import math

N = 99
TOL = 0.001


def relative_l2(reference, decoded) -> float:
    """Scaled Euclidean norms avoid overflow/underflow in norm squaring.

    Finite source vectors only. Non-finite decoded values are rejected.
    An actual infinite difference between two finite binary64 values is
    conservatively rejected, not admitted through NaN comparisons.
    """
    try:
        a = tuple(float(x) for x in reference)
        b = tuple(float(x) for x in decoded)
        if len(a) != N or len(b) != N:
            return math.inf
        if not all(math.isfinite(v) for v in a + b):
            return math.inf
        scale = max(abs(v) for v in a)
        if scale == 0.0:
            return 0.0 if all(v == 0.0 for v in b) else math.inf
        differences = tuple(x-y for x,y in zip(a,b))
        if not all(math.isfinite(v) for v in differences):
            return math.inf
        error_scale = max(abs(v) for v in differences)
        if error_scale == 0.0:
            return 0.0
        den = math.hypot(*(v/scale for v in a))
        num = math.hypot(*(v/error_scale for v in differences))
        result = (error_scale / scale) * (num / den)
        return result if math.isfinite(result) else math.inf
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        return math.inf


def passes(reference, decoded) -> bool:
    result = relative_l2(reference, decoded)
    return math.isfinite(result) and result <= TOL
