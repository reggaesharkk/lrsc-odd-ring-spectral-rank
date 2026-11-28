#!/usr/bin/env python3
"""Exact rational interval certificate for the LRSC-S2 joint witness.

Only Python's standard library is used.  The code reconstructs the M=99
benchmark from the definitions, certifies every strict mask decision, and
proves both relative squared-L2 errors are < 10^-6 for the listed subset.
It does not search for a minimum cardinality.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from math import factorial, isqrt
import hashlib
import json
import argparse
from pathlib import Path

M = 99
KIDX = 49
SCALE = 10**35
THETA = F(2, 25)
EPS2 = F(1, 10**6)
KEEP = tuple(list(range(16)) + list(range(36, 50)))
OMIT = tuple(i for i in range(50) if i not in KEEP)


def floor(x: F) -> int:
    return x.numerator // x.denominator


def ceil(x: F) -> int:
    return -floor(-x)


@dataclass(frozen=True)
class I:
    """Rational interval with endpoints rounded outward to the 10^-35 grid."""
    lo: F
    hi: F

    def __post_init__(self):
        if self.lo > self.hi:
            raise ValueError("reversed interval")

    @staticmethod
    def point(x) -> "I":
        return I(F(x), F(x))

    @staticmethod
    def rational(a: int, b: int = 1) -> "I":
        if b <= 0:
            raise ValueError("positive denominator required")
        return I(F(floor(F(a * SCALE, b)), SCALE), F(ceil(F(a * SCALE, b)), SCALE))

    def rounded(self) -> "I":
        return I(F(floor(self.lo * SCALE), SCALE), F(ceil(self.hi * SCALE), SCALE))

    def __add__(self, other: "I") -> "I":
        return I(self.lo + other.lo, self.hi + other.hi).rounded()

    def __neg__(self) -> "I":
        return I(-self.hi, -self.lo)

    def __sub__(self, other: "I") -> "I":
        return self + (-other)

    def __mul__(self, other: "I") -> "I":
        values = [a * b for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return I(min(values), max(values)).rounded()

    def scale(self, q) -> "I":
        return self * I.point(F(q))

    def divint(self, n: int) -> "I":
        if n <= 0:
            raise ValueError("positive divisor required")
        return I(self.lo / n, self.hi / n).rounded()

    def square(self) -> "I":
        if self.lo <= 0 <= self.hi:
            low = F(0)
        else:
            low = min(self.lo * self.lo, self.hi * self.hi)
        high = max(self.lo * self.lo, self.hi * self.hi)
        return I(low, high).rounded()


ZERO = I.point(0)
ONE = I.point(1)
HALF = I.rational(1, 2)


def isum(values) -> I:
    acc = ZERO
    for x in values:
        acc = acc + x
    return acc


def atan_bounds(q: int, count: int) -> I:
    # Alternating arctan series; the next term bounds the one-sided remainder.
    s = sum((F((-1)**n, (2*n+1)*q**(2*n+1)) for n in range(count)), F(0))
    next_term = F((-1)**count, (2*count+1)*q**(2*count+1))
    return I(min(s, s+next_term), max(s, s+next_term))


PI = (atan_bounds(5, 64).scale(16) - atan_bounds(239, 29).scale(4)).rounded()
assert F(3) < PI.lo < PI.hi < F(22, 7)


def cos_residue(n: int) -> I:
    n %= M
    if n > M // 2:
        n -= M
    if n == 0:
        return ONE
    x = PI.scale(F(2*n, M)).rounded()
    assert -4 < x.lo <= x.hi < 4
    mid = (x.lo + x.hi) / 2
    term = F(1)
    value = term
    for k in range(1, 40):
        term *= -mid * mid / ((2*k-1)*(2*k))
        value += term
    # Degree-78 Taylor remainder at mid, plus the cosine 1-Lipschitz bound.
    radius = (x.hi - x.lo) / 2
    err = F(4**80, factorial(80)) + radius
    return I(value-err, value+err).rounded()


def max3_nonnegative(a: I, b: I) -> I:
    # Interval hull of max(0,a,b); monotonicity makes endpoint max exact.
    return I(max(F(0), a.lo, b.lo), max(F(0), a.hi, b.hi)).rounded()


def stencil(v: list[I]) -> list[I]:
    return [((v[(i-1) % M] + v[(i+1) % M]).scale(F(1, 2)) - v[i]) for i in range(M)]


def normsq(v: list[I]) -> I:
    return isum(x.square() for x in v)


def quotient(a: I, b: I) -> I:
    if a.lo < 0 or b.lo <= 0:
        raise ValueError("nonnegative numerator and positive denominator required")
    return I(a.lo / b.hi, a.hi / b.lo).rounded()


def sqrt_decimal_bounds(x: I, digits: int = 15) -> list[str]:
    scale = 10**digits
    lo = isqrt(floor(x.lo * scale * scale))
    hi = isqrt(ceil(x.hi * scale * scale)) + 1
    def fmt(v: int) -> str:
        return f"{v//scale}.{v%scale:0{digits}d}"
    return [fmt(lo), fmt(hi)]


def decimal_floor(x: F, digits: int = 18) -> str:
    s=10**digits
    v=floor(x*s)
    return f"{v//s}.{v%s:0{digits}d}"


def decimal_ceil(x: F, digits: int = 18) -> str:
    s=10**digits
    v=ceil(x*s)
    return f"{v//s}.{v%s:0{digits}d}"


def build(omit=OMIT):
    omit = tuple(omit)
    if any(type(r) is not int or r < 0 or r >= 50 for r in omit):
        raise ValueError("omitted channels must be distinct integers in 0..49")
    if len(omit) != len(set(omit)):
        raise ValueError("omitted channels must be distinct integers in 0..49")
    omit = tuple(sorted(omit))
    keep = tuple(i for i in range(50) if i not in omit)
    cos = [cos_residue(i) for i in range(M)]
    x = [ONE + cos[(KIDX*i) % M].scale(F(1, 2)) for i in range(M)]
    j = []
    stress = []
    for i in range(M):
        dl = x[i] - x[(i-1) % M]
        dr = x[i] - x[(i+1) % M]
        j.append(max3_nonnegative(dl, dr))
        stress.append((dl.square() + dr.square()).scale(F(1, 2)))
    mask = []
    for c in stress:
        if c.lo > THETA:
            mask.append(True)
        elif c.hi < THETA:
            mask.append(False)
        else:
            raise ArithmeticError("stress interval overlaps theta; mask not certified")
    inactive_upper=max(stress[i].hi for i in range(M) if not mask[i])
    active_lower=min(stress[i].lo for i in range(M) if mask[i])
    # Since C(A)=A^2*C(1), the normalized mask parameter is theta/A^2.
    cell_lo=4*inactive_upper
    cell_hi=4*active_lower
    if not cell_lo < F(32,100) < cell_hi:
        raise ArithmeticError("computed certified mask cell does not contain theta/A^2=0.32")
    field = [j[i] if mask[i] else ZERO for i in range(M)]

    # Conjugate-balanced real Fourier channels before the stencil.
    jhat = [isum(j[t] * cos[(r*t) % M] for t in range(M)).divint(M)
            for r in range(50)]
    channels = []
    for r in range(50):
        amp = jhat[r] if r == 0 else jhat[r].scale(2)
        channels.append([amp * cos[(r*t) % M] if mask[t] else ZERO for t in range(M)])

    # Full Fourier reconstruction must enclose the directly masked field.
    full = [isum(channels[r][t] for r in range(50)) for t in range(M)]
    residual_field = [isum(channels[r][t] for r in omit) for t in range(M)]
    output = stencil(field)
    residual_output = stencil(residual_field)
    field_ratio = quotient(normsq(residual_field), normsq(field))
    output_ratio = quotient(normsq(residual_output), normsq(output))
    if any(not (full[t].lo <= field[t].hi and field[t].lo <= full[t].hi) for t in range(M)):
        raise ArithmeticError("full channel sum interval failed to overlap field")
    if field_ratio.hi >= EPS2 or output_ratio.hi >= EPS2:
        raise ArithmeticError("joint witness failed the strict squared-error threshold")
    if len(keep) + len(omit) != 50:
        raise AssertionError("invalid omission set")
    if any(mask[i] != mask[-i % M] for i in range(M)):
        raise ArithmeticError("reflection symmetry check failed")
    return {
        "scope": "fixed M=99, k_idx=49, A=1/2, theta=2/25; witness only; no minimum-cardinality claim",
        "mask_active_nodes": sum(mask),
        "mask_active_reflection_orbits": sum(mask[:50]),
        "mask_sha256_bits_lsb_first": hashlib.sha256(bytes(mask)).hexdigest(),
        "certified_safe_theta_over_A2_cell": [str(cell_lo),str(cell_hi)],
        "certified_safe_theta_over_A2_cell_decimal": [decimal_ceil(cell_lo),decimal_floor(cell_hi)],
        "selected_channels": list(keep),
        "omitted_channels": list(omit),
        "selected_cardinality": len(keep),
        "omitted_cardinality": len(omit),
        "field_relative_l2_interval": sqrt_decimal_bounds(field_ratio),
        "output_relative_l2_interval": sqrt_decimal_bounds(output_ratio),
        "field_relative_squared_exact_interval": [str(field_ratio.lo), str(field_ratio.hi)],
        "output_relative_squared_exact_interval": [str(output_ratio.lo), str(output_ratio.hi)],
        "field_squared_error_below_1e_minus_6_certified": field_ratio.hi < EPS2,
        "output_squared_error_below_1e_minus_6_certified": output_ratio.hi < EPS2,
        "exact_arithmetic": "rational intervals, outward-rounded at 10^-35 grid; no binary floating point used",
        "full_fourier_reconstruction_interval_overlap_check": True,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--omit", help="comma-separated omitted channel indices (default 16..35)")
    ap.add_argument("--output", help="output JSON filename (default is selected from K)")
    args = ap.parse_args()
    omit = OMIT if args.omit is None else tuple(int(x) for x in args.omit.split(",") if x.strip())
    result = build(omit)
    default_name = f"S2_WITNESS_K{result['selected_cardinality']}.json"
    output = Path(__file__).with_name(args.output or default_name)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if "exact" not in k}, indent=2))
    print("WROTE", output.name, "SHA256", hashlib.sha256(output.read_bytes()).hexdigest())
    print("PASS_JOINT_WITNESS_CERTIFICATE")
