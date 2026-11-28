"""Stand-alone P7 research decoder: no P2C or P7 encoder imports. NOT a production codec."""
from __future__ import annotations
import math
import struct
import zlib
import numpy as np

N=99
HEADER=struct.Struct('<4sBBH')
CRC=struct.Struct('<I')


def mask(mode:int)->np.ndarray:
    if mode not in (1,2):
        raise ValueError('not a conditional mode')
    i=np.arange(N,dtype=np.float64)
    x=1.0+0.5*np.cos(2*np.pi*49*i/N)
    c=0.5*((x-np.roll(x,1))**2+(x-np.roll(x,-1))**2)
    m=c>0.08
    if m.sum()!=81:
        raise ValueError('mask count differs from fixed published source')
    return np.roll(m,7) if mode==2 else m


def width(n,k):
    return ((math.comb(n,k)-1).bit_length()+7)//8


def unrank(value,n,k):
    if value<0 or value>=math.comb(n,k):raise ValueError('noncanonical combinadic rank')
    out=[]
    maximum=n-1
    for j in range(k,0,-1):
        while maximum>=j and math.comb(maximum,j)>value:
            maximum-=1
        if maximum<j-1:raise ValueError('invalid combinadic digits')
        out.append(maximum)
        value-=math.comb(maximum,j)
        maximum-=1
    if value!=0:raise ValueError('unrank remainder')
    return out[::-1]


def decode(blob:bytes)->np.ndarray:
    if not isinstance(blob,(bytes,bytearray,memoryview)):
        raise ValueError('frame must be bytes')
    blob=bytes(blob)
    if len(blob)<HEADER.size+CRC.size+1:
        raise ValueError('short frame')
    body=blob[:-4]
    if zlib.crc32(body)&0xffffffff !=CRC.unpack(blob[-4:])[0]:
        raise ValueError('CRC mismatch')
    magic,version,mode,n=HEADER.unpack(body[:HEADER.size])
    if (magic,version,n)!=(b'L7S1',1,N) or mode not in (0,1,2):
        raise ValueError('unknown model')
    payload=memoryview(body)[HEADER.size:]
    k=int(payload[0])
    if k>=N//2 or k<0:
        raise ValueError('invalid sparse cardinality')
    offset=1
    if mode==0:
        size=width(N,k)
        if len(payload)<offset+size:raise ValueError('short rank')
        rank=int.from_bytes(payload[offset:offset+size],'little');offset+=size
        positions=unrank(rank,N,k)
    else:
        if len(payload)<2:raise ValueError('missing in-mask count')
        ki=int(payload[1]);offset=2
        m=mask(mode)
        ni=int(m.sum());no=N-ni
        if ki>k or ki>ni or k-ki>no:
            raise ValueError('invalid subgroup counts')
        wi=width(ni,ki);wo=width(no,k-ki)
        if len(payload)<offset+wi+wo:raise ValueError('short subgroup ranks')
        ri=int.from_bytes(payload[offset:offset+wi],'little');offset+=wi
        ro=int.from_bytes(payload[offset:offset+wo],'little');offset+=wo
        inside=np.flatnonzero(m)
        outside=np.flatnonzero(~m)
        positions=sorted([int(inside[j]) for j in unrank(ri,ni,ki)]+
                         [int(outside[j]) for j in unrank(ro,no,k-ki)])
    if len(payload)!=offset+2*k:raise ValueError('invalid value count or trailing bytes')
    z=np.zeros(N,dtype=np.float64)
    vals=np.frombuffer(payload[offset:],dtype='<f2').astype(np.float64)
    if not np.isfinite(vals).all():raise ValueError('nonfinite value')
    z[positions]=vals
    y=0.5*(np.roll(z,1)+np.roll(z,-1))-z
    if not np.isfinite(y).all():raise ValueError('nonfinite output')
    return y
