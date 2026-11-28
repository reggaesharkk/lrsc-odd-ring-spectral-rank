"""Independent frame decoder: no encoder imports. Experimental scientific encoding."""
import math
import struct
import zlib
import numpy as np

N=99
HEADER=struct.Struct('<4sBBBB')
CRC=struct.Struct('<I')


def _stencil(x):
    return 0.5*(np.roll(x,1)+np.roll(x,-1))-x


def independent_dictionary(mid):
    if mid not in (1,2,3):raise ValueError('unknown dictionary')
    n=N;k=(n-1)//2;i=np.arange(n,dtype=np.float64)
    x=1+0.5*np.cos(2*np.pi*k*i/n)
    before=np.roll(x,1);after=np.roll(x,-1)
    active=0.5*((x-before)**2+(x-after)**2)>0.08
    j=x-np.minimum(np.minimum(before,x),after)
    h=np.fft.fft(j).real/n
    orbits=active[:k+1]
    other=np.roll(orbits,7)[np.minimum(np.arange(n),n-np.arange(n))]
    out=[]
    for r in (range(1,42) if mid==3 else range(41)):
        if mid==3:z=np.cos(2*np.pi*r*i/n)
        else:
            mask=active if mid==1 else other
            z=(h[0] if r==0 else 2*h[r])*mask*np.cos(2*np.pi*r*i/n)
        v=_stencil(z)
        norm=float(np.linalg.norm(v))
        if not math.isfinite(norm) or norm<1e-13:raise ValueError('bad decoder dictionary')
        out.append(v/norm)
    return np.stack(out,axis=1)


def decode(blob):
    if not isinstance(blob,(bytes,bytearray,memoryview)):
        raise ValueError('not bytes')
    blob=bytes(blob)
    if len(blob)<HEADER.size+CRC.size:
        raise ValueError('truncated frame')
    body=blob[:-CRC.size]
    got=CRC.unpack(blob[-CRC.size:])[0]
    if zlib.crc32(body)&0xffffffff !=got:
        raise ValueError('CRC mismatch')
    magic,ver,mid,n,count=HEADER.unpack(body[:HEADER.size])
    if (magic,ver,n)!= (b'L5C1',1,N):
        raise ValueError('unknown frame version or length')
    payload=body[HEADER.size:]
    if mid in (1,2,3):
        if count>20 or len(payload)!=count*3:
            raise ValueError('invalid sparse payload size')
        indices=[];coefs=[]
        for p in range(count):
            idx=payload[3*p]
            if idx>=41 or idx in indices:
                raise ValueError('duplicate/out-of-range channel')
            val=struct.unpack_from('<e',payload,3*p+1)[0]
            if not math.isfinite(val):raise ValueError('nonfinite coefficient')
            indices.append(idx);coefs.append(val)
        if not indices:return np.zeros(N,dtype=np.float64)
        y=independent_dictionary(mid)[:,indices]@np.asarray(coefs,dtype=np.float64)
    elif mid==4:
        if count!=0 or len(payload)>500 or len(payload)<1:
            raise ValueError('invalid dense payload')
        try:
            d=zlib.decompressobj()
            raw=d.decompress(payload,2*N+1)
            if d.unconsumed_tail or not d.eof or d.unused_data or len(raw)!=2*N:
                raise ValueError('invalid decompressed length or trailing data')
        except zlib.error as exc:
            raise ValueError('invalid zlib stream') from exc
        y=np.frombuffer(raw,dtype='<f2').astype(np.float64)
    elif mid==5:
        if count!=0 or len(payload)!=8*N:
            raise ValueError('invalid raw64 payload')
        y=np.frombuffer(payload,dtype='<f8').copy()
    else:
        raise ValueError('invalid mode')
    if y.shape!=(N,) or not np.isfinite(y).all():
        raise ValueError('invalid decoded vector')
    return y
