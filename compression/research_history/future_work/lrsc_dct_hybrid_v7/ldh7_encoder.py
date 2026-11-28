"""Experimental hybrid DCT + shifted LRSC bitstream encoder (NumPy)."""
from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

import numpy as np
from independent_ldh7_decoder import HEADER, DCT_ENTRY, LRSC_ENTRY, CRC, MAGIC, N, K, A, THETA, DCT_ONLY_HEADER, decode_ldh7, decode_dct7

TOL = 0.001
MAX_LRSC = 12
DCT_STEPS = (0, 4, 8, 12, 16, 24, 32, 40, 48)


def dct_basis() -> np.ndarray:
    n = np.arange(N, dtype=np.float64)[:, None]
    k = np.arange(1, N, dtype=np.float64)[None, :]
    return np.sqrt(2/N) * np.cos(np.pi*(n+0.5)*k/N)


def encode_frame(dct_ids, dct_values, atom_ids, atom_values, dc) -> bytes:
    if len(dct_ids) != len(dct_values) or len(atom_ids) != len(atom_values):
        raise ValueError('Indices and amplitudes mismatch')
    if len(dct_ids) > N-1 or len(atom_ids) > 48:
        raise ValueError('Too many coefficients')
    dct_pairs = sorted(zip(dct_ids, dct_values), key=lambda p: p[0])
    atom_pairs = sorted(zip(atom_ids, atom_values), key=lambda p: p[0])
    if not np.isfinite(dc) or abs(dc) > np.finfo(np.float32).max:
        raise ValueError('Unrepresentable DC')
    if not all(1 <= int(i) < N for i, _ in dct_pairs):
        raise ValueError('Invalid DCT ID')
    if not all(0 <= int(i) < N*11 for i, _ in atom_pairs):
        raise ValueError('Invalid LRSC ID')
    if len(set(i for i,_ in dct_pairs)) != len(dct_pairs) or len(set(i for i,_ in atom_pairs)) != len(atom_pairs):
        raise ValueError('Duplicate ID')
    all_values = np.asarray([v for _,v in dct_pairs] + [v for _,v in atom_pairs], dtype=np.float64)
    if not np.isfinite(all_values).all() or np.any(np.abs(all_values) > np.finfo(np.float16).max):
        raise ValueError('Non-finite/unrepresentable FP16 coefficients')
    header = HEADER.pack(MAGIC, 1, 0, N, K, A, THETA, float(dc), len(dct_pairs), len(atom_pairs))
    payload = b''.join(DCT_ENTRY.pack(int(i), float(v)) for i,v in dct_pairs)
    payload += b''.join(LRSC_ENTRY.pack(int(i), float(v)) for i,v in atom_pairs)
    body = header + payload
    return body + CRC.pack(zlib.crc32(body) & 0xffffffff)



def encode_dct7(dct_ids, dct_values, dc):
    """True compact DCT-only control (15 + 3*K bytes)."""
    if len(dct_ids) != len(dct_values):
        raise ValueError('DCT ID/coefficient count mismatch')
    pairs=sorted(zip(dct_ids,dct_values),key=lambda p:p[0])
    if len(pairs)>=N or len(set(i for i,_ in pairs)) != len(pairs):
        raise ValueError('Invalid coefficient index set')
    if not all(1<=int(i)<N for i,_ in pairs):
        raise ValueError('Invalid DCT index')
    if not np.isfinite(dc) or abs(dc)>np.finfo(np.float32).max:
        raise ValueError('Invalid DC')
    values=np.asarray([v for _,v in pairs],dtype=np.float64)
    if not np.isfinite(values).all() or np.any(np.abs(values)>np.finfo(np.float16).max):
        raise ValueError('Unrepresentable coefficients')
    head=DCT_ONLY_HEADER.pack(b'DCT7',1,N,float(dc),len(pairs))
    body=head+b''.join(DCT_ENTRY.pack(int(i),float(v)) for i,v in pairs)
    return body+CRC.pack(zlib.crc32(body)&0xffffffff)

def relative_error(signal, recon) -> float:
    nrm = np.linalg.norm(signal)
    return float(np.linalg.norm(signal-recon)/(nrm if nrm else 1.0))


def independent_check(signal, blob, expected=None):
    decoder = decode_dct7 if blob[:4]==b'DCT7' else decode_ldh7
    y = np.asarray(decoder(blob),dtype=np.float64)
    if y.shape != (N,) or not np.isfinite(y).all():
        raise AssertionError('Independent decoder invalid')
    if expected is not None:
        if relative_error(np.asarray(expected), y)>1e-9:
            raise AssertionError('Independent decoder disagrees with numerical encoder')
    return relative_error(signal,y)


def dct_search(signal, B):
    """Find smallest K (top-DCT magnitude ordering) that meets tolerance."""
    dc = float(np.float32(signal.mean()))
    residual = signal - dc
    coeff = B.T@residual
    order = np.argsort(-np.abs(coeff),kind='stable')
    best = None
    full_l2 = None
    for count in range(N):
        ids = np.sort(order[:count])
        vals64 = coeff[ids]
        if not np.isfinite(vals64).all() or np.any(np.abs(vals64) > np.finfo(np.float16).max):
            continue
        vals = vals64.astype('<f2')
        recon = dc + (B[:,ids] @ vals.astype(np.float64) if count else 0)
        err = relative_error(signal,recon)
        if count==N-1:
            full_l2=err
        if err <= TOL:
            blob = encode_dct7((ids+1).tolist(),vals,dc)
            err2=independent_check(signal,blob,recon)
            if err2>TOL:
                continue
            best={'file':blob,'bytes':len(blob),'dct':count,'lrsc':0,'error':err2}
            break
    return best, order, coeff, dc, full_l2


def hybrid_search(signal, B, D, order, coeff, dc, budget_bytes):
    """Diagnostic fixed DCT prefixes and up to 12 OMP LRSC residual atoms.

    DCT coefficients are held fixed; LRSC coefficients refit against the resulting
    residual. Returns best passing hybrid and diagnostic minima. No guarantee of
    globally optimal sparse approximation.
    """
    best = None
    min_fp64 = float('inf')
    min_fp16 = float('inf')
    min_fp64_k = None
    min_fp16_k = None
    candidates_checked=0
    max_evaluated_atoms=0
    for nd in DCT_STEPS:
        didx = np.sort(order[:nd])
        dc64=coeff[didx]
        if nd>0 and (not np.isfinite(dc64).all() or np.max(np.abs(dc64))>np.finfo(np.float16).max):
            continue
        qdc = dc64.astype('<f2')
        residual = signal - dc - (B[:,didx]@qdc.astype(np.float64) if nd else 0)
        # If basic file has already met requirement, no need for a hybrid.
        if relative_error(signal, signal-residual)<=TOL:
            continue
        selected = []
        for nl in range(1,MAX_LRSC+1):
            # A winning hybrid has to be smaller than BOTH v5 and DCT-only.
            size = HEADER.size+CRC.size+DCT_ENTRY.size*nd+LRSC_ENTRY.size*nl
            if size>=budget_bytes:
                break
            corr=np.abs(D.T@residual)
            if selected:
                corr[selected]=-1.0
            ix=int(np.argmax(corr))
            if not np.isfinite(corr[ix]) or corr[ix] <=1e-13*max(np.linalg.norm(signal),1.0):
                break
            selected.append(ix)
            mat=D[:, selected]
            target_residual=signal-dc-(B[:,didx]@qdc.astype(np.float64) if nd else 0)
            weights=np.linalg.lstsq(mat,target_residual,rcond=1e-12)[0]
            residual=target_residual-mat@weights
            ideal=relative_error(signal,signal-residual)
            if ideal<min_fp64:
                min_fp64=ideal;min_fp64_k=(nd,nl)
            max_evaluated_atoms=max(max_evaluated_atoms,nl)
            if not np.isfinite(weights).all() or np.max(np.abs(weights))>np.finfo(np.float16).max:
                continue
            quant=weights.astype('<f2')
            quant_recon=dc+(B[:,didx]@qdc.astype(np.float64) if nd else 0)+mat@quant.astype(np.float64)
            quant_err=relative_error(signal,quant_recon)
            if quant_err<min_fp16:
                min_fp16=quant_err;min_fp16_k=(nd,nl)
            if quant_err <=TOL:
                blob=encode_frame((didx+1).tolist(),qdc,selected,quant,dc)
                actual=independent_check(signal,blob,quant_recon)
                candidates_checked+=1
                if actual<=TOL and (best is None or len(blob)<best['bytes']):
                    best={'file':blob,'bytes':len(blob),'dct':nd,'lrsc':nl,'error':actual}
    diag={'best_fp64_error':None if not math.isfinite(min_fp64) else min_fp64,
          'best_fp16_error':None if not math.isfinite(min_fp16) else min_fp16,
          'best_fp64_counts':min_fp64_k,'best_fp16_counts':min_fp16_k,
          'passing_candidates_verified':candidates_checked,'maximum_lrsc_atoms_tried':max_evaluated_atoms}
    return best, diag
