#!/usr/bin/env python3
"""Second, fixed-point-integer interval check of the S2 witness.

This verifier deliberately does not import s2_certify.py.  It uses integer
endpoints at scale 10^45, a different interval representation, and checks the
claimed error inequalities directly by cross multiplication.
"""
from __future__ import annotations

from fractions import Fraction as F
from math import factorial
from pathlib import Path
import hashlib
import json
import argparse

M, KIDX, B = 99, 49, 10**45
THETA = F(2, 25)
KEEP = tuple(range(16)) + tuple(range(36, 50))
OMIT = tuple(i for i in range(50) if i not in KEEP)


def fd(a: int, b: int) -> int:
    return a // b


def cd(a: int, b: int) -> int:
    return -((-a) // b)


class I:
    __slots__ = ("lo", "hi")
    def __init__(self, lo: int, hi: int):
        if lo > hi:
            raise ValueError("reversed interval")
        self.lo, self.hi = lo, hi
    @classmethod
    def rat(cls, a: int, b: int = 1):
        if b <= 0:
            raise ValueError("positive denominator required")
        return cls(fd(a*B, b), cd(a*B, b))
    def __add__(x, y): return I(x.lo+y.lo, x.hi+y.hi)
    def __neg__(x): return I(-x.hi, -x.lo)
    def __sub__(x, y): return x + (-y)
    def __mul__(x, y):
        p = [a*b for a in (x.lo, x.hi) for b in (y.lo, y.hi)]
        return I(fd(min(p),B), cd(max(p),B))
    def div(self, n: int):
        if n <= 0: raise ValueError("positive divisor required")
        return I(fd(self.lo,n), cd(self.hi,n))
    def sq(x):
        low = 0 if x.lo <= 0 <= x.hi else min(x.lo*x.lo, x.hi*x.hi)
        high = max(x.lo*x.lo, x.hi*x.hi)
        return I(fd(low,B), cd(high,B))
    def __repr__(self): return f"I({self.lo},{self.hi})"


def qi(a: F) -> I:
    return I(fd(a.numerator*B,a.denominator),cd(a.numerator*B,a.denominator))


def atan_interval(q: int, n: int) -> I:
    total = sum((F((-1)**k, (2*k+1)*q**(2*k+1)) for k in range(n)), F(0))
    tail = F((-1)**n, (2*n+1)*q**(2*n+1))
    lo, hi = qi(min(total,total+tail)), qi(max(total,total+tail))
    return I(lo.lo,hi.hi)


def add(x: I, y: I) -> I: return x+y
def scale(x: I, q: F|int) -> I: return x * qi(F(q))


# Machin's identity with a fresh 72/32-term rational enclosure.
a = atan_interval(5,72)
b = atan_interval(239,32)
PI = I(16*a.lo-4*b.hi,16*a.hi-4*b.lo)
assert 3*B < PI.lo and PI.hi < (22*B)//7


def cosr(n: int) -> I:
    n %= M
    if n > M//2: n -= M
    if n == 0: return I(B,B)
    x = scale(PI,F(2*n,M))
    mid = F(x.lo+x.hi,2*B)
    radius = F(x.hi-x.lo,2*B)
    term = F(1); value = term
    for k in range(1,40):
        term *= -mid*mid/F((2*k-1)*(2*k))
        value += term
    rem = F(4**80,factorial(80)) + radius
    lo, hi = qi(value-rem), qi(value+rem)
    return I(lo.lo,hi.hi)


def nonnegative_max(a: I,b: I) -> I:
    return I(max(0,a.lo,b.lo),max(0,a.hi,b.hi))


def vnorm2(v):
    z=I(0,0)
    for x in v: z=z+x.sq()
    return z


def stencil(v):
    return [(v[(i-1)%M]+v[(i+1)%M]).div(2)-v[i] for i in range(M)]


def main():
    global KEEP, OMIT
    ap=argparse.ArgumentParser()
    ap.add_argument("--certificate",default="S2_WITNESS_K29.json")
    ap.add_argument("--export-bb",help="write outward interval channel coefficients for the C++ branch-bound explorer")
    args=ap.parse_args()
    cert_path=Path(__file__).with_name(args.certificate)
    primary=json.loads(cert_path.read_text())
    KEEP=tuple(primary["selected_channels"])
    OMIT=tuple(primary["omitted_channels"])
    if sorted(KEEP+OMIT)!=list(range(50)) or set(KEEP)&set(OMIT):
        raise AssertionError("certificate does not partition all 50 channels")
    c=[cosr(i) for i in range(M)]
    one=I(B,B)
    half=I(B//2,B//2)
    x=[one+half*c[(KIDX*i)%M] for i in range(M)]
    j=[]; stress=[]
    for i in range(M):
        dl=x[i]-x[(i-1)%M]; dr=x[i]-x[(i+1)%M]
        j.append(nonnegative_max(dl,dr))
        stress.append((dl.sq()+dr.sq()).div(2))
    mask=[]
    for t in stress:
        if t.lo*THETA.denominator > THETA.numerator*B: mask.append(True)
        elif t.hi*THETA.denominator < THETA.numerator*B: mask.append(False)
        else: raise ArithmeticError("uncertified threshold mask decision")
    if sum(mask)!=81 or any(mask[i]!=mask[-i%M] for i in range(M)):
        raise AssertionError("mask count/symmetry mismatch")
    cell_lo=F(4*max(stress[i].hi for i in range(M) if not mask[i]),B)
    cell_hi=F(4*min(stress[i].lo for i in range(M) if mask[i]),B)
    if not cell_lo < F(32,100) < cell_hi:
        raise AssertionError("independent safe mask cell misses theta/A^2=0.32")
    field=[j[i] if mask[i] else I(0,0) for i in range(M)]

    hats=[]
    for r in range(50):
        z=I(0,0)
        for t in range(M): z=z+j[t]*c[(r*t)%M]
        hats.append(z.div(M))
    channels=[]
    for r in range(50):
        amp=hats[r] if r==0 else scale(hats[r],2)
        channels.append([amp*c[(r*t)%M] if mask[t] else I(0,0) for t in range(M)])
    rfield=[]
    for t in range(M):
        z=I(0,0)
        for r in OMIT: z=z+channels[r][t]
        rfield.append(z)
    routput=stencil(rfield)
    target_output=stencil(field)
    nf=vnorm2(rfield); df=vnorm2(field)
    no=vnorm2(routput); do=vnorm2(target_output)
    if min(df.lo,do.lo)<=0: raise ArithmeticError("zero denominator interval")
    # n/d < 10^-6 iff 10^6 * n_upper < d_lower. All quantities share B scale.
    field_pass=10**6*nf.hi < df.lo
    output_pass=10**6*no.hi < do.lo
    if not field_pass or not output_pass:
        raise AssertionError("independent interval check failed joint threshold")

    if args.export_bb:
        # Quantize the independently computed 10^-45-grid intervals outward
        # to 10^-15.  The C++ search uses these integer boxes as rigorous
        # enclosures; threshold integers are upper bounds on eps^2*||target||^2.
        small=10**15; divisor=B//small
        def down(v): return fd(v,divisor)
        def up(v): return cd(v,divisor)
        tf=cd(df.hi*small*small,B*10**6)
        to=cd(do.hi*small*small,B*10**6)
        lines=[f"LRSC_S2_BB_V1 50 99 {small} 26 39 {tf} {to}"]
        for r in range(50):
            for t in range(M):
                fch=channels[r][t]
                och=(channels[r][(t-1)%M]+channels[r][(t+1)%M]).div(2)-channels[r][t]
                lines.append(f"{r} {t} {down(fch.lo)} {up(fch.hi)} {down(och.lo)} {up(och.hi)}")
        path=Path(args.export_bb)
        path.write_text("\n".join(lines)+"\n",encoding="ascii")
        print("WROTE_BB_INTERVALS",path,"SHA256",hashlib.sha256(path.read_bytes()).hexdigest())

    # Convert the independent residual/target enclosures into exact ratio bounds.
    field_ratio_lo=F(nf.lo,df.hi)
    field_ratio_hi=F(nf.hi,df.lo)
    out_ratio_lo=F(no.lo,do.hi)
    out_ratio_hi=F(no.hi,do.lo)
    for key,lo,hi in (
        ("field_relative_squared_exact_interval",field_ratio_lo,field_ratio_hi),
        ("output_relative_squared_exact_interval",out_ratio_lo,out_ratio_hi)):
        p_lo,p_hi=map(F,primary[key])
        if not (p_lo <= lo <= hi <= p_hi):
            raise AssertionError(f"independent interval not enclosed by primary certificate: {key}")
    primary_cell_lo,primary_cell_hi=map(F,primary["certified_safe_theta_over_A2_cell"])
    if not (cell_lo <= primary_cell_lo < F(32,100) < primary_cell_hi <= cell_hi):
        raise AssertionError("independent interval does not enclose primary certified mask cell")
    result={
        "implementation": "independent fixed-point integer interval verifier; no imports from s2_certify.py",
        "scale": B,
        "mask_active_nodes": sum(mask),
        "independent_safe_theta_over_A2_cell": [str(cell_lo),str(cell_hi)],
        "selected_channels": list(KEEP),
        "omitted_channels": list(OMIT),
        "field_residual_squared_interval_scaled": [str(nf.lo),str(nf.hi)],
        "field_target_squared_interval_scaled": [str(df.lo),str(df.hi)],
        "output_residual_squared_interval_scaled": [str(no.lo),str(no.hi)],
        "output_target_squared_interval_scaled": [str(do.lo),str(do.hi)],
        "field_squared_error_lt_1e_minus_6": field_pass,
        "output_squared_error_lt_1e_minus_6": output_pass,
        "both_ratios_enclosed_by_primary_certificate": True,
        "status": "PASS_INDEPENDENT_INTERVAL_RECOMPUTATION",
    }
    p=Path(__file__).with_name(f"S2_INDEPENDENT_CHECK_K{len(KEEP)}.json")
    p.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))
    print("WROTE",p.name,"SHA256",hashlib.sha256(p.read_bytes()).hexdigest())


if __name__=="__main__": main()
