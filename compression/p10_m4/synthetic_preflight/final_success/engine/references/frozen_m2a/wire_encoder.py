"""Development frame writer; no OMP or rate-distortion optimization."""
import math, struct, zlib
LADDER=(0,1,2,4,8,16,32)
def crc(data): return data+struct.pack('<I',zlib.crc32(data))
def header(M,N):
    if N not in (128,256) or not 0<M<2**64: raise ValueError('dimensions')
    return crc(struct.pack('<8sBBBBQ',b'P10SCURV',2,1,N.bit_length()-1,0,M))
def raw(x):
    if not 1<=len(x)<=256 or not all(map(math.isfinite,x)): raise ValueError('raw input')
    return crc(bytes([31])+struct.pack('<'+'d'*len(x),*x))
def sparse(n,a,b,support,coeff,q=0,anchor32=False,exponent=0):
    k=len(support)
    if not 3<=n<=256 or k not in LADDER or len(coeff)!=k or k>n-2: raise ValueError('dimensions')
    if list(support)!=sorted(set(support)) or any(not 0<=j<n-2 for j in support): raise ValueError('support')
    if (k==0 and q!=3) or (k and q not in (0,1,2)): raise ValueError('quantizer')
    if not all(map(math.isfinite,(a,b,*coeff))): raise ValueError('nonfinite')
    if q==1 and not -96<=exponent<=96: raise ValueError('exponent')
    rank=sum(math.comb(j,i) for i,j in enumerate(support,1))
    w=((math.comb(n-2,k)-1).bit_length()+7)//8
    desc=LADDER.index(k)|(q<<3)|(int(anchor32)<<5)
    p=bytes([desc])+struct.pack('<ff' if anchor32 else '<dd',a,b)+rank.to_bytes(w,'little')
    if q==1:p+=struct.pack('<b',exponent)
    if k:p+=struct.pack('<'+('f' if q==2 else 'e')*k,*[math.ldexp(c,-exponent) if q==1 else c for c in coeff])
    return crc(p)
