"""M2a development encoder. Decoder and wire writer are unchanged M1 sources.
OMP is heuristic, not an exact sparse solver. No external data access.
"""
import math,struct,os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
import numpy as np
from wire_encoder import header,raw,sparse,LADDER
from wire_decoder import decode,WireError
from functools import lru_cache

def norm(x): return math.hypot(*x)
def packed(x): return struct.pack('<'+'d'*len(x),*x)

def original_stats(x):
    if not 0<len(x)<=10_000_000 or not all(map(math.isfinite,x)): raise ValueError('finite nonempty series required')
    S=norm(x); R=max(x)-min(x)
    if not math.isfinite(S) or not math.isfinite(R): raise ValueError('norm/range outside finite metric domain')
    return S,R

def error(x,y):
    d=[a-b for a,b in zip(x,y)]
    return norm(d),max(map(abs,d)),math.fsum(abs(a)/len(d) for a in d)

@lru_cache(maxsize=256)
def dictionary(n):
    i=np.arange(1,n-1,dtype=np.float64)
    G=-np.minimum(i[:,None],i[None,:])*((n-1)-np.maximum(i[:,None],i[None,:]))/(n-1)
    scale=np.linalg.norm(G,axis=0)
    return G,G/scale

def omp(n,x,a,b):
    G,D=dictionary(n)
    # Normalize response before fitting to avoid large-magnitude correlations.
    t=np.array([a+(b-a)*(i/(n-1)) for i in range(1,n-1)],dtype=np.float64)
    r=np.asarray(x[1:-1],dtype=np.float64)-t
    scale=float(np.max(np.abs(r)))
    if not math.isfinite(scale) or scale==0:return
    r=r/scale; residual=r.copy(); support=[]
    for k in range(1,min(32,n-2)+1):
        score=np.abs(D.T@residual); score[support]=-1
        j=int(np.argmax(score)) # first index on exact tie
        if not np.isfinite(score[j]) or score[j]<=0:break
        support.append(j); cols=sorted(support)
        try: c=np.linalg.lstsq(G[:,cols],r,rcond=1e-12)[0]
        except np.linalg.LinAlgError:break
        residual=r-G[:,cols]@c
        if k in LADDER:
            with np.errstate(over='ignore',invalid='ignore'): scaled=c*scale
            if np.all(np.isfinite(scaled)):yield cols,scaled.tolist()

def candidates(x,N):
    n=len(x); frames=[raw(x)]; seen=set(frames)
    if n<3:return [(frames[0],0.,0.)]
    for a32 in (True,False):
        a,b=x[0],x[-1]
        if a32:
            try:a,b=struct.unpack('<ff',struct.pack('<ff',a,b))
            except (OverflowError,struct.error):continue
        if not all(map(math.isfinite,(a,b))) or not math.isfinite(b-a):continue
        def add(s,c,q,e=0):
            try:
                f=sparse(n,a,b,s,c,q,a32,e)
                if f not in seen:seen.add(f);frames.append(f)
            except (OverflowError,ValueError,struct.error):pass
        add([],[],3)
        for support,coeff in omp(n,x,a,b):
            add(support,coeff,0);add(support,coeff,2)
            peak=max(map(abs,coeff)); exponent=max(-96,min(96,math.frexp(peak)[1]-11)) if peak else 0
            add(support,coeff,1,exponent)
    out=[]
    for f in frames:
        try:y=decode(header(n,N)+f)
        except (WireError,OverflowError):continue
        E,H,_=error(x,y)
        if math.isfinite(E) and math.isfinite(H):out.append((f,E,H))
    # All candidate frames (including raw) were independently parsed before admission.
    return sorted(out,key=lambda t:(len(t[0]),t[0][0],t[0]))

def prepare(x,N):
    if N not in (128,256):raise ValueError('N')
    S,R=original_stats(x)
    return (S,R,[(len(x[i:i+N]),candidates(x[i:i+N],N)) for i in range(0,len(x),N)])

def select(x,N,prepared,tau,joint=False,affine_only=False):
    S,R,blocks=prepared
    if not math.isfinite(tau) or not 0<=tau<=1:raise ValueError('tolerance')
    frames=[]
    for n,cs in blocks:
        budget=tau*math.sqrt(n/len(x))*S; H=tau*R
        # tau==0 means original binary64 bits, not merely numerical equality.
        f=next(f for f,e,h in cs if (tau!=0 or (f[0]&7)==7) and (not affine_only or (f[0]&7) in (0,7)) and e<=budget and (not joint or h<=H))
        frames.append(f)
    data=header(len(x),N)+b''.join(frames); y=decode(data); E,H,mae=error(x,y)
    rel=E/S if S else (0. if E==0 else math.inf)
    nl=H/R if R else None
    # Strict whole-series check; no tolerance inflation. Fall back to all raw if needed.
    fail=rel>tau or (joint and (H!=0 if R==0 else nl>tau)) or (tau==0 and packed(x)!=packed(y))
    if fail:
        frames=[raw(x[i:i+N]) for i in range(0,len(x),N)]
        data=header(len(x),N)+b''.join(frames); y=decode(data)
        if packed(x)!=packed(y):raise RuntimeError('raw fallback failed')
        rel=0.;nl=0. if R else None;H=mae=0.
    modes=[f[0]&7 for f in frames]; raw_count=modes.count(7)
    # Exact byte-accounting from actual frame lengths and descriptors.
    sizes=dict(file_header=24,descriptor=len(frames),crc=4*len(frames),anchors=0,support=0,scale=0,coefficients=0,raw_values=0)
    for (n,_),f in zip(blocks,frames):
        mode=f[0]&7;q=(f[0]>>3)&3
        if mode==7:sizes['raw_values']+=8*n
        else:
            k=LADDER[mode];sizes['anchors']+=8 if f[0]&32 else 16
            sizes['support']+=((math.comb(n-2,k)-1).bit_length()+7)//8
            sizes['scale']+=int(q==1);sizes['coefficients']+=k*(4 if q==2 else 2)
    if sum(sizes.values())!=len(data):raise RuntimeError('wire accounting')
    return data,dict(relL2=rel,normalizedLinf=nl,max_abs=H,MAE=mae,blocks=len(frames),raw_blocks=raw_count,affine_blocks=modes.count(0),curvature_blocks=len(frames)-raw_count-modes.count(0),global_fallback=fail,**sizes)
