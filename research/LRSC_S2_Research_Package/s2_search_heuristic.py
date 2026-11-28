#!/usr/bin/env python3
"""Floating-point heuristic for candidate discovery only (not a proof).

Requires NumPy.  It searches omission sets of a requested size by greedy
single-swap descent from the certified 20-channel omission set plus seeded
random starts.  Results must be passed to s2_certify.py after editing KEEP;
this program never certifies a threshold or a lower bound.
"""
from __future__ import annotations
import argparse, json, math, time
import numpy as np

M=99; KIDX=49; A=0.5; THETA=0.08
BASE_OMIT=tuple(range(16,36))

def build():
    t=np.arange(M)
    x=1+A*np.cos(2*np.pi*KIDX*t/M)
    left=np.roll(x,1); right=np.roll(x,-1)
    j=x-np.minimum(np.minimum(left,x),right)
    stress=((x-left)**2+(x-right)**2)/2
    mask=stress>THETA
    hats=np.array([np.dot(j,np.cos(2*np.pi*r*t/M))/M for r in range(50)])
    w=[]
    for r in range(50):
        amp=hats[r]*(1 if r==0 else 2)
        w.append(mask*amp*np.cos(2*np.pi*r*t/M))
    F=np.asarray(w).T
    target=mask*j
    stencil=lambda z:(np.roll(z,1,axis=0)+np.roll(z,-1,axis=0))/2-z
    Gf=F.T@F
    Go=stencil(F).T@stencil(F)
    df=float(target@target)
    do=float(stencil(target)@stencil(target))
    return F,Gf,Go,df,do,int(mask.sum())

def score(T, Gf, Go, df, do):
    x=np.zeros(50); x[list(T)]=1
    ef=float(x@Gf@x/df)
    eo=float(x@Go@x/do)
    return max(ef/1e-6,eo/1e-6),ef,eo

def descend(start, q, Gf, Go, df, do, max_steps):
    T=set(start); x=np.zeros(50); x[list(T)]=1
    bf=Gf@x; bo=Go@x
    ef=float(x@bf/df); eo=float(x@bo/do)
    sf=max(ef/1e-6,eo/1e-6)
    for _ in range(max_steps):
        inside=np.array(sorted(T),dtype=int)
        outside=np.array([j for j in range(50) if j not in T],dtype=int)
        best_sf=sf; best_move=None
        for i in inside:
            df_delta=2*(bf[outside]-bf[i])+np.diag(Gf)[outside]+Gf[i,i]-2*Gf[outside,i]
            do_delta=2*(bo[outside]-bo[i])+np.diag(Go)[outside]+Go[i,i]-2*Go[outside,i]
            efs=(ef+df_delta/df)/1e-6
            eos=(eo+do_delta/do)/1e-6
            vals=np.maximum(efs,eos)
            jx=int(np.argmin(vals))
            if vals[jx]<best_sf:
                best_sf=float(vals[jx]); best_move=(i,int(outside[jx]),float(efs[jx]*1e-6),float(eos[jx]*1e-6))
        if best_move is None: break
        i,j,ef,eo=best_move
        x[j]=1; x[i]=0; T.remove(i); T.add(j)
        bf += Gf[:,j]-Gf[:,i]; bo += Go[:,j]-Go[:,i]
        sf=best_sf
    return tuple(sorted(T)),sf,ef,eo

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--omit-count",type=int,default=21)
    ap.add_argument("--starts",type=int,default=200)
    ap.add_argument("--steps",type=int,default=100)
    ap.add_argument("--seed",type=int,default=20261125)
    args=ap.parse_args()
    if not 1<=args.omit_count<50: ap.error("omit-count must be 1..49")
    F,Gf,Go,df,do,nmask=build()
    if nmask!=81: raise SystemExit(f"unexpected mask active count {nmask}")
    q=args.omit_count
    rng=np.random.default_rng(args.seed)
    starts=[]
    if q==20: starts.append(BASE_OMIT)
    if q==21:
        starts += [tuple(sorted(set(BASE_OMIT)|{i})) for i in range(50) if i not in BASE_OMIT]
    while len(starts)<args.starts:
        starts.append(tuple(sorted(rng.choice(50,size=q,replace=False).tolist())))
    best=None; best_pass=0; started=time.time()
    for idx,st in enumerate(starts[:args.starts]):
        cand=descend(st,q,Gf,Go,df,do,args.steps)
        if best is None or cand[1]<best[1]: best=cand
        if cand[2]<1e-6 and cand[3]<1e-6:
            best_pass+=1
        if (idx+1)%50==0:
            print(f"starts={idx+1} best_scaled_max={best[1]:.12g} field_rel={math.sqrt(best[2]):.12g} output_rel={math.sqrt(best[3]):.12g} joint_passes={best_pass}")
    result={
      "status":"HEURISTIC_ONLY_NO_EXCLUSION_PROOF",
      "omit_count":q,"starts_run":min(len(starts),args.starts),"swap_descent_steps_per_start":args.steps,
      "seed":args.seed,"active_nodes":nmask,
      "best_omitted_channels":list(best[0]),
      "best_scaled_max_of_squared_relative_errors":best[1],
      "best_field_relative_l2_float":math.sqrt(best[2]),
      "best_output_relative_l2_float":math.sqrt(best[3]),
      "heuristic_joint_feasible_candidates":best_pass,
      "elapsed_seconds":time.time()-started,
      "warning":"Failure to find a feasible subset is not a lower bound; certify any proposed witness with the interval programs."
    }
    print(json.dumps(result,indent=2))

if __name__=="__main__": main()
