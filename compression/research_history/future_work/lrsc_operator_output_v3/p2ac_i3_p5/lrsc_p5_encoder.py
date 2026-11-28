"""Development candidate, OMP with quantized full framed streams and independent decode checks."""
import math
import struct
import warnings
import zlib
import numpy as np
from lrsc_p5_model import dictionary,robust_relative_l2,N
from lrsc_p5_decoder import decode

HEADER=struct.Struct('<4sBBBB')
TOL=0.001
MAX_K=20


def frame(mid,payload,count=0):
    body=HEADER.pack(b'L5C1',1,mid,N,count)+payload
    return body+struct.pack('<I',zlib.crc32(body)&0xffffffff)


def dense_candidates(y):
    a=np.asarray(y,dtype=np.float64)
    if a.shape!=(N,) or not np.isfinite(a).all():raise ValueError('not finite 99-vector')
    result={}
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',RuntimeWarning)
        half=a.astype('<f2')
    if np.isfinite(half).all():
        dense=frame(4,zlib.compress(half.tobytes(),9))
        if robust_relative_l2(a,decode(dense))<=TOL:
            result['dense_fp16_zlib']=dense
    raw=frame(5,a.astype('<f8').tobytes())
    if not np.array_equal(a.view(np.uint64),decode(raw).view(np.uint64)):
        raise RuntimeError('raw64 not bit-exact')
    result['raw64']=raw
    return result


def sparse_candidate(y,mid):
    if mid not in (1,2,3):raise ValueError('invalid dictionary')
    y=np.asarray(y,dtype=np.float64)
    if y.shape!=(N,) or not np.isfinite(y).all():raise ValueError('invalid vector')
    D=dictionary(mid)
    if np.count_nonzero(y)==0:
        ans=frame(mid,b'',0)
        assert robust_relative_l2(y,decode(ans))==0
        return ans
    chosen=[];residual=y.copy()
    for _ in range(MAX_K):
        scores=np.abs(D.T@residual)
        if chosen:scores[chosen]=-1
        idx=int(np.argmax(scores))
        if scores[idx]<0:break
        chosen.append(idx)
        c=np.linalg.lstsq(D[:,chosen],y,rcond=None)[0]
        if not np.isfinite(c).all():break
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',RuntimeWarning)
            half=np.asarray(c,dtype='<f2')
        if np.isfinite(half).all():
            payload=b''.join(bytes([ix])+struct.pack('<e',float(val)) for ix,val in zip(chosen,half))
            blob=frame(mid,payload,len(chosen))
            if robust_relative_l2(y,decode(blob))<=TOL:
                return blob
        residual=y-D[:,chosen]@c
    return None
