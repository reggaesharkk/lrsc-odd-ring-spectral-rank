"""Development-only LRSC masked channel dictionaries. New code; frozen sources untouched.

Based on user's publicly frozen LRSC odd-ring theorem v1.2, M=99 A=.5 theta=.08.
NOT a new theorem or certified minimal K-channel codec.
"""
import math
import numpy as np

N=99
K=(N-1)//2
A=0.5
THETA=0.08
MAX_CHANNELS=41
MODEL_NAMES={1:'lrsc_original_mask', 2:'orbit_shifted_mask_control',3:'unmasked_fourier_control'}


def stencil(x):
    return 0.5*(np.roll(x, 1)+np.roll(x,-1))-x


def setup():
    i=np.arange(N, dtype=np.float64)
    X=1.0+A*np.cos(2*np.pi*K*i/N)
    left=np.roll(X,1); right=np.roll(X,-1)
    C=0.5*((X-left)**2+(X-right)**2)
    mask=C>THETA
    shedding=X-np.minimum(np.minimum(left,X),right)
    h=np.fft.fft(shedding).real/N
    reps=np.arange(K+1)
    orbit_active=mask[reps]
    assert int(orbit_active.sum())==41 and np.all(mask==mask[(-np.arange(N))%N])
    shift=7
    shifted_active=np.roll(orbit_active, shift)
    t=np.arange(N)
    shift_mask=shifted_active[np.minimum(t, N-t)]
    return mask,shift_mask,h


def dictionary(model_id):
    if model_id not in MODEL_NAMES:
        raise ValueError('unknown dictionary')
    mask,shift_mask,h=setup()
    t=np.arange(N, dtype=np.float64)
    columns=[]
    for r in (range(1,42) if model_id==3 else range(41)):
        if model_id==3:
            w=np.cos(2*math.pi*r*t/N)
        else:
            m=mask if model_id==1 else shift_mask
            scale=h[0] if r==0 else 2.0*h[r]
            w=scale*m*np.cos(2*math.pi*r*t/N)
        v=stencil(w)
        norm=float(np.linalg.norm(v))
        if not np.isfinite(norm) or norm < 1e-13:
            raise ValueError('degenerate dictionary column')
        columns.append(v/norm)
    D=np.stack(columns,axis=1)
    assert D.shape==(99,41) and np.isfinite(D).all()
    return D


def robust_relative_l2(x,y):
    x=np.asarray(x,dtype=np.float64);y=np.asarray(y,dtype=np.float64)
    if x.shape!=(N,) or y.shape!=(N,) or not np.isfinite(x).all() or not np.isfinite(y).all():
        return math.inf
    scale=max(float(np.max(np.abs(x))),float(np.max(np.abs(y))))
    if scale==0: return 0.0
    xx=x/scale; yy=y/scale
    denom=float(np.linalg.norm(xx))
    if denom==0:return math.inf
    return float(np.linalg.norm(xx-yy)/denom)
