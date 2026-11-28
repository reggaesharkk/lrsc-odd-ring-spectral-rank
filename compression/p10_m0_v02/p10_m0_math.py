"""P10-M0: nonperiodic two-anchor curvature reconstruction.

Reference arithmetic is scalar IEEE-754 binary64 Python float, no BLAS, no NumPy.
This is a numerical preflight, NOT an encoder/decoder or a proof of
bit-identical cross-platform operation. Never used on reserved holdouts.
"""
from __future__ import annotations

import math
from typing import Mapping, Sequence


def curvature_from_signal(x: Sequence[float]) -> dict[int, float]:
    """Nonperiodic second difference at 1 <= j <= n-2."""
    if len(x) < 3:
        raise ValueError("length must be at least 3")
    if not all(math.isfinite(float(v)) for v in x):
        raise ValueError("nonfinite input")
    return {
        j: ((float(x[j - 1]) - 2.0 * float(x[j])) + float(x[j + 1]))
        for j in range(1, len(x) - 1)
    }


def _validate(n: int, a: float, b: float, d: Mapping[int, float]) -> None:
    if not (isinstance(n, int) and 3 <= n <= 256):
        raise ValueError("n must be integer in [3,256]")
    if not (math.isfinite(a) and math.isfinite(b)):
        raise ValueError("anchors must be finite")
    for j, v in d.items():
        if not (isinstance(j, int) and 1 <= j <= n - 2):
            raise ValueError("invalid curvature support")
        if not math.isfinite(float(v)):
            raise ValueError("nonfinite curvature")


def reconstruct_prefix(n: int, a: float, b: float, d: Mapping[int, float]) -> tuple[float, ...]:
    """O(n) Dirichlet reconstruction; normative proposed scalar order.

    Let q=sum_{j=1}^{n-2} (n-1-j)*d_j, s_1=-q/(n-1).
    r_0=0, r_i=r_{i-1}+s_i and s_{i+1}=s_i+d_i.
    x_i=a+(b-a)*[i/(n-1)]+r_i, i in [1,n-2]; x_0=a,x_{n-1}=b.

    Preserve these rounded arithmetic stages in the proposed wire decoder.
    No fused multiply-add, SIMD reassociation, fast-math or parallel reduction.
    """
    _validate(n, a, b, d)
    u = [0.0] * n
    for j, v in d.items():
        u[j] = float(v)

    q = 0.0
    for j in range(1, n - 1):
        term = float(n - 1 - j) * u[j]
        q = q + term
    slope = -(q / float(n - 1))
    diff = float(b) - float(a)
    if not math.isfinite(slope) or not math.isfinite(diff):
        raise ArithmeticError("nonfinite intermediate; raw64 fallback required")

    out = [float(a)]
    residual = 0.0
    for i in range(1, n - 1):
        residual = residual + slope
        ratio = float(i) / float(n - 1)
        trend = float(a) + (diff * ratio)
        sample = trend + residual
        if not math.isfinite(sample):
            raise ArithmeticError("nonfinite decoded value; raw64 fallback required")
        out.append(sample)
        slope = slope + u[i]
    out.append(float(b))
    return tuple(out)


def reconstruct_green_oracle(n: int, a: float, b: float, d: Mapping[int, float]) -> tuple[float, ...]:
    """Independent O(n^2) closed-form Green reference using math.fsum.

    A has 2 on diagonal, -1 off diagonal, so G=-A^-1 is NONPOSITIVE.
    G_{i,j}=-min(i,j)*(n-1-max(i,j))/(n-1) (interior indices).
    """
    _validate(n, a, b, d)
    samples = [float(a)]
    for i in range(1, n - 1):
        parts = [
            (-float(min(i, j) * (n - 1 - max(i, j))) / float(n - 1)) * float(v)
            for j, v in d.items()
        ]
        residual = math.fsum(parts)
        trend = float(a) + (float(b) - float(a)) * (float(i) / float(n - 1))
        samples.append(trend + residual)
    samples.append(float(b))
    return tuple(samples)


def scaled_l2(values: Sequence[float]) -> float:
    """Scaled sum-of-squares norm (LAPACK-style), no overflow from squaring."""
    scale, ssq = 0.0, 1.0
    for item in values:
        av = abs(float(item))
        if not math.isfinite(av):
            return math.inf
        if av == 0.0:
            continue
        if scale < av:
            ssq = 1.0 + ssq * (scale / av) ** 2
            scale = av
        else:
            ssq += (av / scale) ** 2
    return scale * math.sqrt(ssq) if scale else 0.0


def budget_for_block(global_norm: float, n: int, M: int, tau: float) -> float:
    """Global-scaled per-block L2 budget. No decoder side-information."""
    if not (math.isfinite(global_norm) and global_norm >= 0 and 1 <= n <= M):
        raise ValueError("invalid norm or series dimensions")
    if not (math.isfinite(tau) and tau >= 0):
        raise ValueError("invalid tolerance")
    return tau * math.sqrt(n / M) * global_norm


def candidate_passes(x: Sequence[float], xhat: Sequence[float], *,
                     global_norm: float, global_size: int, global_range: float,
                     tau: float, joint: bool) -> bool:
    if len(x) != len(xhat) or not x:
        return False
    if not all(math.isfinite(float(z)) for z in xhat):
        return False
    errors = [float(v) - float(w) for v, w in zip(x, xhat)]
    if not all(math.isfinite(e) for e in errors):
        return False
    if scaled_l2(errors) > budget_for_block(global_norm, len(x), global_size, tau):
        return False
    if joint:
        if not (math.isfinite(global_range) and global_range >= 0):
            return False
        if global_range == 0.0:
            return all(e == 0 for e in errors)
        if max(map(abs, errors)) > tau * global_range:
            return False
    return True
