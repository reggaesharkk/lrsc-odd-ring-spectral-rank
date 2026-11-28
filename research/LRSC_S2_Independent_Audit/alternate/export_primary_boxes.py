"""Generate rigorous boxes from primary rational interval primitives, independently of fixed-point export."""
import sys
from pathlib import Path
from fractions import Fraction as F
import hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'LRSC_S2_Research_Package'))
import s2_certify as p
B=10**15; M=99
cos=[p.cos_residue(i) for i in range(M)]
x=[p.ONE+cos[(49*i)%M].scale(F(1,2)) for i in range(M)]
j=[];mask=[]
for i in range(M):
    dl=x[i]-x[(i-1)%M]; dr=x[i]-x[(i+1)%M]
    j.append(p.max3_nonnegative(dl,dr)); c=(dl.square()+dr.square()).scale(F(1,2))
    if c.lo>F(2,25): mask.append(True)
    elif c.hi<F(2,25): mask.append(False)
    else: raise ValueError('ambiguous mask')
assert sum(mask)==81 and all(mask[i]==mask[-i%M] for i in range(M))
w=[j[i] if mask[i] else p.ZERO for i in range(M)]
e=p.stencil(w)
tf=p.ceil(p.normsq(w).hi*B*B/10**6); to=p.ceil(p.normsq(e).hi*B*B/10**6)
lines=[f'LRSC_S2_BB_V1 50 99 {B} 26 39 {tf} {to}']
for r in range(50):
    amp=p.isum(j[t]*cos[(r*t)%M] for t in range(M)).scale(F(1 if r==0 else 2,M))
    field=[amp*cos[(r*t)%M] if mask[t] else p.ZERO for t in range(M)]
    output=p.stencil(field)
    for t in range(M):
        fl,fh=p.floor(field[t].lo*B),p.ceil(field[t].hi*B)
        ol,oh=p.floor(output[t].lo*B),p.ceil(output[t].hi*B)
        lines.append(f'{r} {t} {fl} {fh} {ol} {oh}')
path=Path(sys.argv[1]);path.write_text('\n'.join(lines)+'\n',encoding='ascii')
print(hashlib.sha256(path.read_bytes()).hexdigest(),path)
