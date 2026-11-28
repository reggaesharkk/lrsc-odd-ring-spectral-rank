"""P6 experimental bounded-error codec; development data ONLY.

This is NOT lossless: relative L2 target 0.001. The codec requires an external
version-pinned P5 dictionary model for mode 1. The exact original float64 y is
never embedded in a trial stream except for the explicitly counted raw64 mode.
No network calls, downloads, data acquisition or access to holdouts.
"""
from __future__ import annotations
import hashlib
import math
import struct
import zlib
import numpy as np

M=99
PAIR=49
TOLERANCE=.001
MAGIC=b'P6E1'
VERSION=1
HEADER=struct.Struct('<4sBBBBHHI') # 16 bytes including CRC32
MODE_DENSE=0
MODE_CHANNEL=1
MODE_RAW64=2
MODE_SPLIT=3
MAX_STREAM=4096

class CodecError(ValueError):
    pass

def vector(y):
    arr=np.asarray(y,dtype=np.float64)
    if arr.shape!=(M,) or not np.isfinite(arr).all():
        raise CodecError('requires finite float64 vector of length 99')
    return arr

def relerr(y,yh):
    """Scale both inputs for a bounded relative L2 calculation."""
    y=vector(y); yh=vector(yh)
    scale=max(float(np.max(np.abs(y))),float(np.max(np.abs(yh))))
    if scale==0:
        return 0.0
    ya=y/scale; yha=yh/scale
    den=float(np.linalg.norm(ya))
    num=float(np.linalg.norm(ya-yha))
    return (num/den) if den else (0.0 if num==0 else math.inf)

def split(y):
    y=vector(y)
    e=np.empty(50,dtype=np.float64); o=np.empty(49,dtype=np.float64)
    e[0]=y[0]
    for j in range(1,50):
        e[j]=(y[j]/2)+(y[M-j]/2)
        o[j-1]=(y[j]/2)-(y[M-j]/2)
    return e,o

def merge(e,o):
    e=np.asarray(e,dtype=np.float64);o=np.asarray(o,dtype=np.float64)
    if e.shape!=(50,) or o.shape!=(49,) or not (np.isfinite(e).all() and np.isfinite(o).all()):
        raise CodecError('invalid even/odd components')
    y=np.empty(M,dtype=np.float64)
    y[0]=e[0]
    for j in range(1,50):
        y[j]=e[j]+o[j-1]
        y[M-j]=e[j]-o[j-1]
    return y

def safe_half(a):
    a=np.asarray(a,dtype=np.float64)
    with np.errstate(over='ignore',invalid='ignore'):
        half=a.astype('<f2')
    if not np.isfinite(half).all():
        raise CodecError('FP16 overflow')
    return half.tobytes(order='C')

def safe_unzip(data,expected):
    if len(data)>MAX_STREAM:
        raise CodecError('compressed input too long')
    try:
        obj=zlib.decompressobj()
        output=obj.decompress(data, expected+1)
        if (len(output)!=expected or not obj.eof or obj.unused_data or
                obj.unconsumed_tail or obj.flush()):
            raise CodecError('zlib truncation, overflow or trailing bytes')
        return output
    except zlib.error as err:
        raise CodecError('zlib decode failure') from err

def seal(mode,model,k,payload,le,lo):
    if len(payload)>MAX_STREAM-HEADER.size or le>65535 or lo>65535 or not (0<=k<=41):
        raise CodecError('bad stream dimensions')
    prefix=HEADER.pack(MAGIC,VERSION,mode,model,k,le,lo,0)
    crc=zlib.crc32(prefix[:-4]+payload)&0xffffffff
    return HEADER.pack(MAGIC,VERSION,mode,model,k,le,lo,crc)+payload

def basis50(D):
    D=np.asarray(D,dtype=np.float64)
    if D.shape!=(99,41) or not np.isfinite(D).all():
        raise CodecError('expected original P5 99x41 dictionary')
    reflected=D[(-np.arange(M))%M]
    if not np.allclose(D,reflected,rtol=0.0,atol=2e-11):
        raise CodecError('P5 dictionary is not reflection even')
    return np.vstack((D[0:1,:],(D[1:50,:]+D[(-np.arange(1,50))%M,:])/2))

def encode_dense(y):
    y=vector(y)
    raw=safe_half(y)
    payload=zlib.compress(raw,level=9)
    return seal(MODE_DENSE,0,0,payload,len(payload),0)

def encode_raw64(y):
    return seal(MODE_RAW64,0,0,vector(y).astype('<f8').tobytes(),M*8,0)

def encode_split(y):
    e,o=split(y)
    pe=zlib.compress(safe_half(e),9)
    po=zlib.compress(safe_half(o),9)
    return seal(MODE_SPLIT,0,0,pe+po,len(pe),len(po))

def encode_channels(y,D,model,k):
    """Greedy even-component approximation plus explicitly stored even residual.

    The odd bytes are independent of D and exactly the same as split-only.
    No source-derived coefficients are smuggled in via an uncounted side channel.
    """
    if model not in (1,2,3) or k<1 or k>20:
        raise CodecError('invalid channel model or budget')
    e,o=split(y)
    B=basis50(D)
    selected=[]; residual=e.copy()
    for step in range(k):
        score=np.abs(B.T@residual)
        if selected:score[selected]=-1
        pick=int(np.argmax(score)); selected.append(pick)
        coeff=np.linalg.lstsq(B[:,selected],e,rcond=1e-12)[0]
        residual=e-B[:,selected]@coeff
    cb=safe_half(coeff)
    qc=np.frombuffer(cb,dtype='<f2').astype(np.float64)
    er=e-B[:,selected]@qc
    pe=zlib.compress(safe_half(er),9)
    po=zlib.compress(safe_half(o),9)
    body=bytes(selected)+cb+pe+po
    return seal(MODE_CHANNEL,model,k,body,len(pe),len(po))

def decode(data,dictionaries=None):
    if not isinstance(data,(bytes,bytearray)) or len(data)<HEADER.size or len(data)>MAX_STREAM:
        raise CodecError('invalid stream byte count')
    magic,version,mode,model,k,le,lo,crc=HEADER.unpack_from(data)
    body=bytes(data[HEADER.size:])
    if magic!=MAGIC or version!=VERSION:
        raise CodecError('unknown magic or version')
    zero_crc=HEADER.pack(magic,version,mode,model,k,le,lo,0)
    if zlib.crc32(zero_crc[:-4]+body)&0xffffffff!=crc:
        raise CodecError('CRC32 mismatch')
    if mode==MODE_DENSE:
        if k or model or lo or len(body)!=le:
            raise CodecError('bad dense framing')
        y=np.frombuffer(safe_unzip(body,198),dtype='<f2').astype(np.float64)
    elif mode==MODE_RAW64:
        if k or model or lo or le!=M*8 or len(body)!=le:
            raise CodecError('bad raw framing')
        y=np.frombuffer(body,dtype='<f8').astype(np.float64).copy()
    elif mode in (MODE_SPLIT, MODE_CHANNEL):
        if mode==MODE_SPLIT:
            if model or k or len(body)!=le+lo:
                raise CodecError('bad split framing')
            re,ro=body[:le],body[le:]
            estimated=None
        else:
            if model not in (1,2,3) or not (1<=k<=20) or dictionaries is None or model not in dictionaries:
                raise CodecError('unknown/missing external dictionary')
            if len(body)!=k*3+le+lo:
                raise CodecError('bad channel framing')
            inds=list(body[:k])
            if len(set(inds))!=k or any(i>=41 for i in inds):
                raise CodecError('duplicate or out-of-range index')
            coeff=np.frombuffer(body[k:k*3],dtype='<f2').astype(np.float64)
            if not np.isfinite(coeff).all():
                raise CodecError('non-finite coefficient')
            B=basis50(dictionaries[model]);estimated=B[:,inds]@coeff
            re,ro=body[k*3:k*3+le],body[k*3+le:]
        e=np.frombuffer(safe_unzip(re,100),dtype='<f2').astype(np.float64)
        o=np.frombuffer(safe_unzip(ro,98),dtype='<f2').astype(np.float64)
        if estimated is not None:e=e+estimated
        y=merge(e,o)
    else:
        raise CodecError('unknown mode')
    if not np.isfinite(y).all() or y.shape!=(M,):
        raise CodecError('nonfinite decoded vector')
    return y

def stream_sha(stream):
    return hashlib.sha256(stream).hexdigest()

def winner(y,dictionaries=None,model=None,tol=TOLERANCE):
    """Policy minimizing COMPLETE bytes at fixed error, with stable tie priority."""
    y=vector(y)
    options=[('raw64',encode_raw64(y))]
    try: options.append(('dense_fp16_zlib',encode_dense(y)))
    except CodecError: pass
    try: options.append(('even_odd_split_fp16_zlib',encode_split(y)))
    except CodecError: pass
    if model is not None:
        if dictionaries is None or model not in dictionaries:raise CodecError('missing model')
        for k in (1,2,4,8,12,16,20):
            try:options.append((f'p5_channel_k{k}',encode_channels(y,dictionaries[model],model,k)))
            except CodecError:pass
    valid=[]
    for label,blob in options:
        parsed=decode(blob,dictionaries)
        err=relerr(y,parsed)
        if err<=tol:
            valid.append((len(blob),len(valid),label,blob,err))
    assert valid,'raw64 must reconstruct identically'
    size,_,label,blob,err=min(valid,key=lambda v:(v[0],v[1]))
    return {'mode':label,'nbytes':size,'relerr':err,'sha256':stream_sha(blob),'data':blob,
            'valid_options':{entry[2]:entry[0] for entry in valid}}
