"""Source-blind, fully framed sparse-preimage support coding experiment."""
from __future__ import annotations
import math,struct,zlib
import numpy as np
from p7_decoder import N,HEADER,CRC,decode,mask,width


def combinadic_rank(sorted_ascending,n):
    if any(int(v)<0 or int(v)>=n for v in sorted_ascending):raise ValueError('rank out of range')
    if list(sorted_ascending)!=sorted(set(sorted_ascending)):
        raise ValueError('rank requires unique ascending positions')
    return sum(math.comb(int(v),i+1) for i,v in enumerate(sorted_ascending))


def encode(z,mode:int):
    z=np.asarray(z,dtype=np.float64)
    if z.shape!=(N,) or not np.isfinite(z).all():raise ValueError('invalid preimage')
    if mode not in (0,1,2):raise ValueError('unknown mode')
    indices=np.flatnonzero(z!=0).tolist()
    k=len(indices)
    if k>=N//2:return None
    values=np.asarray(z[indices],dtype='<f2')
    if not np.isfinite(values).all():return None
    payload=bytearray([k])
    if mode==0:
        rank=combinadic_rank(indices,N)
        payload.extend(rank.to_bytes(width(N,k),'little'))
    else:
        m=mask(mode);inside=np.flatnonzero(m);outside=np.flatnonzero(~m)
        in_pos=[i for i in indices if m[i]]
        out_pos=[i for i in indices if not m[i]]
        payload.append(len(in_pos))
        inmap={int(v):i for i,v in enumerate(inside)}
        outmap={int(v):i for i,v in enumerate(outside)}
        rin=combinadic_rank([inmap[v] for v in in_pos],len(inside))
        rout=combinadic_rank([outmap[v] for v in out_pos],len(outside))
        payload.extend(rin.to_bytes(width(len(inside),len(in_pos)),'little'))
        payload.extend(rout.to_bytes(width(len(outside),len(out_pos)),'little'))
    payload.extend(values.tobytes())
    body=HEADER.pack(b'L7S1',1,mode,N)+bytes(payload)
    blob=body+CRC.pack(zlib.crc32(body)&0xffffffff)
    if len(blob)!=HEADER.size+CRC.size+len(payload):raise AssertionError('frame bytes')
    return blob
