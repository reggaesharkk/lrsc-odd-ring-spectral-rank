"""Independent standard-library parser, written separately from frame writer.
Sequential finite binary64 numeric arrays only. CRC32 detects accidental corruption,
not malicious authentication. Resource limits are implementation safeguards.
"""
import math, struct, zlib
COUNTS=(0,1,2,4,8,16,32)
class WireError(ValueError): pass

def _unrank(m,k,r):
    if not 0<=k<=m or not 0<=r<math.comb(m,k): raise WireError('support rank')
    result=[]; limit=m-1
    for i in range(k,0,-1):
        lo,hi=i-1,limit
        while lo<hi:
            mid=(lo+hi+1)//2
            if math.comb(mid,i)<=r: lo=mid
            else: hi=mid-1
        result.append(lo); r-=math.comb(lo,i); limit=lo-1
    if r: raise WireError('rank remainder')
    return result[::-1]

def _inverse(n,a,b,positions,coeff):
    d=[0.0]*n
    for j,c in zip(positions,coeff): d[j+1]=c
    q=0.0
    for j in range(1,n-1):
        term=float(n-1-j)*d[j]; q=q+term
        if not math.isfinite(q): raise WireError('nonfinite weighted sum')
    s=-(q/float(n-1)); delta=b-a; r=0.0; out=[a]
    if not math.isfinite(delta) or not math.isfinite(s):raise WireError('nonfinite anchor arithmetic')
    for i in range(1,n-1):
        r=r+s; ratio=float(i)/float(n-1); trend=a+delta*ratio; v=trend+r
        s=s+d[i]
        if not all(map(math.isfinite,(r,trend,v,s))):raise WireError('nonfinite reconstruction')
        out.append(v)
    return out+[b]

def decode(data, *, max_samples=10_000_000):
    data=memoryview(data); p=0
    def take(n):
        nonlocal p
        if n<0 or n>len(data)-p:raise WireError('truncated')
        b=data[p:p+n];p+=n;return b
    def unpack(fmt):return struct.unpack(fmt,take(struct.calcsize(fmt)))
    def check(start):
        end=p; expected,=unpack('<I')
        if zlib.crc32(data[start:end])!=expected:raise WireError('CRC')
    magic,version,kind,exp,flags,M=unpack('<8sBBBBQ');check(0)
    if (magic,version,kind,flags)!=(b'P10SCURV',2,1,0) or exp not in (7,8) or not 0<M<=max_samples:raise WireError('header or resource limit')
    N=1<<exp; out=[]
    for offset in range(0,M,N):
        n=min(N,M-offset); start=p; flag,=unpack('<B'); mode=flag&7; q=(flag>>3)&3; a32=bool(flag&32)
        if flag&192:raise WireError('reserved descriptor')
        if mode==7:
            if q!=3 or a32:raise WireError('raw descriptor')
            x=unpack('<'+'d'*n);check(start)
            if not all(map(math.isfinite,x)):raise WireError('nonfinite raw')
        else:
            k=COUNTS[mode]
            if n<3 or k>n-2 or (k==0)!=(q==3):raise WireError('sparse descriptor')
            a,b=unpack('<ff' if a32 else '<dd')
            w=((math.comb(n-2,k)-1).bit_length()+7)//8
            positions=_unrank(n-2,k,int.from_bytes(take(w),'little'))
            e=0
            if q==1:
                e,=unpack('<b')
                if not -96<=e<=96:raise WireError('scale')
            coeff=unpack('<'+('f' if q==2 else 'e')*k) if k else ()
            check(start)
            if not all(map(math.isfinite,(a,b,*coeff))):raise WireError('nonfinite payload')
            x=_inverse(n,a,b,positions,[math.ldexp(c,e) for c in coeff])
        out.extend(x)
    if p!=len(data):raise WireError('trailing bytes')
    return out
