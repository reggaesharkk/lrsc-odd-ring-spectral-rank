"""P2T offline prospective evaluator: pure function; never downloads or opens data paths.

The calling harness supplies archive bytes and already-source-verified codec functions.
No training, stochastic optimization, source labels, or preimages are passed to the encoder.
This code is staged on SYNTHETIC observations only; not a final preregistration.
"""
from __future__ import annotations

from dataclasses import dataclass
from collections import Counter
from hashlib import sha256
import math
from typing import Callable

import numpy as np

METHODS = ('p2m_frozen','raw_fp64','raw_fp32','dense_fp16_zlib',
           'dense_fp16_zstd','generic_identity_sparse','generic_support_matched')
TOL = 0.001
N = 99

@dataclass(frozen=True)
class Source:
    source_id: str
    member: str
    column: str
    archive_name: str
    archive_bytes: bytes


def evaluate_archives(sources: tuple[Source, ...], *, Encoder, portable_decode,
                      choose, comparator_decode, stable_error,
                      extract_csv_bytes, read_column, fixed_slots, make_target,
                      methods=METHODS, slots_per_source=32):
    """Evaluate all preassigned slots with explicit exclusions and exact stream accounting.

    This function is incapable of downloading data. Its only source inputs are
    explicit byte buffers. They must be acquired and SHA-locked separately by a
    future approved protocol; P2T only tests synthetic byte buffers.
    """
    if not sources or len({s.source_id for s in sources}) != len(sources):
        raise ValueError('Missing/duplicate source IDs')
    if not isinstance(slots_per_source,int) or isinstance(slots_per_source,bool) or slots_per_source<1:
        raise ValueError('Invalid slot count')
    if not methods or len(set(methods))!=len(methods) or 'p2m_frozen' not in methods or 'dense_fp16_zlib' not in methods:
        raise ValueError('Required methods missing or duplicated')
    portable=Encoder(); portable.decoder=portable_decode
    rows=[]; slot_rows=[]; streams={}; totals=Counter(); corruptions=0
    zeros=0; excluded=0; source_summary={}
    for src in sources:
        if not isinstance(src.archive_bytes,bytes):
            raise ValueError('Unsealed source byte input')
        raw=extract_csv_bytes(src.archive_bytes,src.archive_name,src.member)
        readings=read_column(raw,src.column)
        slots=fixed_slots(readings,slots_per_source)
        if len(slots)!=slots_per_source:
            raise RuntimeError('Missing slot: no reallocation or sliding')
        src_valid=0;src_excluded=0;src_savings=0;src_wins=0;src_ties=0;src_losses=0
        for i,slot in enumerate(slots):
            if slot.index!=i or slot.start_row!=i*N:
                raise RuntimeError('Noncanonical fixed slot indices')
            if slot.invalid_count:
                excluded+=1;src_excluded+=1
                slot_rows.append({'source':src.source_id,'index':i,'start_row':i*N,
                                  'status':'EXCLUDED_MISSING_OR_INVALID','invalid_count':slot.invalid_count,
                                  'zero_target':'','p2m_bytes':'','dense_fp16_zlib_bytes':'',
                                  'paired_saving_bytes':''})
                continue
            y=make_target(slot.readings)
            if np.asarray(y).shape!=(N,) or not np.isfinite(y).all():
                raise RuntimeError('Malformed finite derived target')
            zero=not np.any(y);zeros+=int(zero)
            selected,direct,k=choose(y,portable)
            if set(selected)!=set(methods):
                raise RuntimeError('Pre-locked method set mismatch')
            current={}
            # No selection between the 7 methods. ALL methods are evaluated and reported.
            for method in methods:
                outcome=selected[method]
                blob=bytes(outcome.blob)
                decoder=portable_decode if method=='p2m_frozen' else comparator_decode
                rec=decoder(blob)
                error=stable_error(y,rec)
                if (not math.isfinite(error) or not 0<=error<=TOL
                    or not math.isfinite(outcome.error) or abs(error-outcome.error)>1e-12):
                    raise RuntimeError('Decoder disagreement or L2 threshold violation')
                invalid=bytearray(blob);invalid[-1]^=1
                try: decoder(invalid)
                except (TypeError,ValueError,OverflowError): corruptions+=1
                else: raise RuntimeError('Corrupted stream accepted')
                key=f'{src.source_id}/{i:03d}/{method}.bin'
                if key in streams:raise RuntimeError('Duplicate stream output')
                streams[key]=blob;totals[method]+=len(blob);current[method]=len(blob)
                rows.append({'source':src.source_id,'index':i,'start_row':i*N,
                             'method':method,'mode':outcome.label,'encoded_bytes':len(blob),
                             'relative_l2':format(error,'.17g'),
                             'used_fallback':bool(outcome.fallback),
                             'direct_candidate_valid':bool(direct[method] and not outcome.fallback),
                             'source_matched_support_K':k if k is not None else '',
                             'sha256':sha256(blob).hexdigest()})
            saving=current['dense_fp16_zlib']-current['p2m_frozen']
            src_savings+=saving
            if saving>0: src_wins+=1
            elif saving==0: src_ties+=1
            else: src_losses+=1
            src_valid+=1
            slot_rows.append({'source':src.source_id,'index':i,'start_row':i*N,
                              'status':'VALID','invalid_count':0,'zero_target':bool(zero),
                              'p2m_bytes':current['p2m_frozen'],
                              'dense_fp16_zlib_bytes':current['dense_fp16_zlib'],
                              'paired_saving_bytes':saving})
        source_summary[src.source_id]={'target_slots':slots_per_source,'valid_slots':src_valid,
                                      'excluded_slots':src_excluded,
                                      'p2m_vs_zlib_paired_saving_bytes':src_savings,
                                      'wins':src_wins,'ties':src_ties,'losses':src_losses}
    valid=len(slot_rows)-excluded
    if (len(slot_rows)!=len(sources)*slots_per_source or
        len(rows)!=valid*len(methods) or len(streams)!=len(rows) or corruptions!=len(rows)):
        raise RuntimeError('Method/slot coverage incomplete')
    summary={'status':'P2T_SYNTHETIC_PROSPECTIVE_EVALUATOR_REHEARSAL_NOT_FINAL',
             'source_slots':len(slot_rows),'valid_slots':valid,'excluded_slots':excluded,
             'zero_target_slots':zeros,'methods':list(methods),'streams':len(streams),
             'corruption_rejections':corruptions,'method_byte_totals':dict(totals),
             'source_summaries':source_summary,
             'primary_comparison':'paired complete stream bytes: frozen P2M vs dense FP16+zlib',
             'paired_saving_bytes':totals['dense_fp16_zlib']-totals['p2m_frozen'],
             'prospective_observations_evaluated':0,'final_holdouts_evaluated':0,
             'research_limit':'Synthetic fixture ONLY. Generic comparators are not a matched synthesis-dictionary ablation.'}
    return summary,rows,slot_rows,streams
