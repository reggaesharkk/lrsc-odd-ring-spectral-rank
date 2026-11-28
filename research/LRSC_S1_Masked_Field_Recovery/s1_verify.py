#!/usr/bin/env python3
"""Exact rational enclosure of published LRSC witnesses; masked stencil inverse.
No external dependencies, datasets or floating point in certified comparisons.
"""
from fractions import Fraction as F
from dataclasses import dataclass
from math import factorial, isqrt
import json, itertools, hashlib
from pathlib import Path

@dataclass(frozen=True)
class R:
    lo:F
    hi:F
    def __add__(a,b): return R(a.lo+b.lo,a.hi+b.hi)
    def __neg__(a): return R(-a.hi,-a.lo)
    def __sub__(a,b): return a+-b
    def __mul__(a,b):
        v=[x*y for x in (a.lo,a.hi) for y in (b.lo,b.hi)]
        return R(min(v),max(v))
    def scale(a,s): return a*point(s)
    def sq(a):
        v=[a.lo*a.lo,a.hi*a.hi]
        return R(F(0) if a.lo<=0<=a.hi else min(v),max(v))

def point(x): return R(F(x),F(x))
Z=point(0)
def isum(xs): return sum(xs,Z)
def atan_bounds(q,n):
    s=sum((F((-1)**k,(2*k+1)*q**(2*k+1)) for k in range(n)),F(0))
    t=F((-1)**n,(2*n+1)*q**(2*n+1))
    return R(min(s,s+t),max(s,s+t))

def floor(x): return x.numerator//x.denominator

def grid(a,scale=10**35):
    return R(F(floor(a.lo*scale),scale),F(-floor(-a.hi*scale),scale))

PI=grid(atan_bounds(5,60).scale(16)-atan_bounds(239,28).scale(4),10**40)
assert F(3)<PI.lo<PI.hi<F(22,7)

def cos_residue(r,M):
    r=min(r%M,(-r)%M)
    if r==0: return point(1)
    x=PI.scale(F(2*r,M)); mid=(x.lo+x.hi)/2
    assert 0<=x.lo<=x.hi<4
    # Taylor through degree 78, also degree 79 because odd terms vanish.
    term=F(1); val=term
    for k in range(1,40):
        term *= -mid*mid/F((2*k-1)*(2*k)); val+=term
    err=F(4**80,factorial(80))+(x.hi-x.lo)/2
    # Taylor remainder <= |mid|^80/80!, cos is 1-Lipschitz.
    return grid(R(val-err,val+err))

def stencil(x):
    return [(x[(i+1)%len(x)]+x[i-1]).scale(F(1,2))-x[i] for i in range(len(x))]

def normsq(x): return isum(v.sq() for v in x)
def ratio(a,b):
    assert b.lo>0 and a.lo>=0
    return R(a.lo/b.hi,a.hi/b.lo)

def sqrt_bracket(a,digits=12):
    s=10**digits
    lo=isqrt(floor(a.lo*s*s)); hi=isqrt(floor(a.hi*s*s))+1
    def fmt(x): return f'{x//s}.{x%s:0{digits}d}'
    return [fmt(lo),fmt(hi)]

def runs(mask):
    if all(mask): raise ValueError('all-active mask has a constant nullspace')
    out=[]; run=[]; start=mask.index(False)
    for k in range(1,len(mask)+1):
        i=(start+k)%len(mask)
        if mask[i]: run.append(i)
        elif run: out.append(run); run=[]
    assert not run
    return out

def recover(mask,e):
    """Exact rational solve using active output only; input e=S w."""
    if len(mask)!=len(e): raise ValueError('length mismatch')
    w=[F(0)]*len(mask)
    for run in runs(mask):
        n=len(run); q=[-F(e[i]) for i in run]
        prev=F(0); cur=2*sum(((n+1-k)*v for k,v in enumerate(q,1)),F(0))/(n+1)
        for i,v in zip(run,q):
            w[i]=cur; prev,cur=cur,2*cur-prev-2*v
        assert cur==0
    return w

def exact_stencil(w): return [(w[i-1]+w[(i+1)%len(w)])/2-w[i] for i in range(len(w))]

def inverse_tests():
    cases=0; reflection_cases=0
    for M in (9,11,13):
        for bits in itertools.product((False,True),repeat=(M+1)//2):
            if all(bits): continue
            mask=[bits[min(i,M-i)] for i in range(M)]
            w=[F((min(i,M-i)*7+2)%11-5,7) if mask[i] else F(0) for i in range(M)]
            assert recover(mask,exact_stencil(w))==w
            reflection_cases+=1
    for M in (5,7,9):
        for bits in itertools.product((False,True),repeat=M):
            if all(bits): continue
            mask=list(bits)
            w=[F((i*7+2)%11-5,7) if mask[i] else F(0) for i in range(M)]
            assert recover(mask,exact_stencil(w))==w
            # Unit forcing on active sites attains the infinity norm of the inverse.
            v=recover(mask,[F(-int(b)) for b in mask]); L=max(map(len,runs(mask)),default=0)
            assert max(v)==(L+1)**2//4
            cases+=1
    try: recover([True]*5,[F(0)]*5)
    except ValueError: pass
    else: raise AssertionError('all-active mask accepted')
    return {'arbitrary_mask_exact_recovery_and_sharp_infinity_bound':cases,'reflection_mask_exact_recovery':reflection_cases,'all_active_rejected':True}

def witness_tests():
    M=99; t=range(M); cos=[cos_residue(i,M) for i in t]
    x=[point(1)+cos[(49*i)%M].scale(F(1,2)) for i in t]
    dl=[x[i]-x[i-1] for i in t]; dr=[x[i]-x[(i+1)%M] for i in t]
    j=[R(max(0,a.lo,b.lo),max(0,a.hi,b.hi)) for a,b in zip(dl,dr)]
    c=[(a.sq()+b.sq()).scale(F(1,2)) for a,b in zip(dl,dr)]
    jh=[isum(j[i]*cos[(r*i)%M] for i in t).scale(F(1,M)) for r in range(50)]
    witnesses={'0.07':[0,1,2,4,5,6,42,43,44,45,46,47,48,49], '0.08':[0,1,3,42,43,44,45,46,47,48,49], '0.09':[0,1,3,41,42,43,44,45,46,47,48,49]}
    results={}
    for th,ids in witnesses.items():
        theta=F(th); assert all(v.lo>theta or v.hi<theta for v in c)
        mask=[v.lo>theta for v in c]; w=[j[i] if mask[i] else Z for i in t]
        approx=[isum((jh[r]*cos[(r*i)%M]).scale(1 if r==0 else 2) for r in ids) if mask[i] else Z for i in t]
        residual=[a-b for a,b in zip(w,approx)]
        post=ratio(normsq(stencil(residual)),normsq(stencil(w)))
        pre=ratio(normsq(residual),normsq(w))
        assert post.hi<F(1,10**6)
        assert pre.lo>F(1,10**6)
        if th=='0.08': assert pre.lo>F(5,100)**2
        L=max(map(len,runs(mask)))
        results[th]={'active_nodes':sum(mask),'active_orbits':sum(mask[:50]),'longest_run':L,'witness':ids,'post_stencil_relative_L2_interval':sqrt_bracket(post),'masked_field_relative_L2_interval':sqrt_bracket(pre),'active_only_inverse_exact_Linf_norm':(L+1)**2//4,'post_le_0.001_certified':True,'masked_field_gt_0.001_certified':True,'post_squared_exact_rational_interval':[str(post.lo),str(post.hi)],'masked_squared_exact_rational_interval':[str(pre.lo),str(pre.hi)]}
    return results

if __name__=='__main__':
    result={'scope':'published selected witnesses only; no cardinality minimization or novelty claim','inverse_tests':inverse_tests(),'witnesses':witness_tests()}
    target=Path(__file__).with_name('S1_RESULTS.json'); target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    for th,r in result['witnesses'].items(): print(th,r['post_stencil_relative_L2_interval'],r['masked_field_relative_L2_interval'],r['longest_run'],r['active_only_inverse_exact_Linf_norm'])
    print(result['inverse_tests']); print('PASS',hashlib.sha256(target.read_bytes()).hexdigest())
