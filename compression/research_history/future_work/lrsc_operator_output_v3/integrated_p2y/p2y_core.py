"""LRSC V3-P2Y: strictly offline P2X -> P2R -> seven-codec integration.

Supplied archive bytes must be synthetic mock fixtures only. No network, path reads,
source acquisition, or data selection happens in this module. Do not use for
prospective measurements prior to independent protocol freeze/approval.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import math

import numpy as np

N = 99
TOL = 0.001
METHODS = ('p2m_frozen', 'raw_fp64', 'raw_fp32', 'dense_fp16_zlib',
           'dense_fp16_zstd', 'generic_identity_sparse', 'generic_support_matched')
SOURCE_IDS = ('appliance_energy_374', 'bike_hourly_275', 'metro_traffic_492')

@dataclass(frozen=True)
class Archive:
    source_id: str
    blob: bytes


def evaluate_mock_archives(archives, *, ingest, make_target, Encoder,
                           portable_decode, choose, comparator_decode, stable_error):
    """Complete seven-mode accounting for all fixed P2X windows; MOCK BYTES ONLY.

    The encoder receives only the derived 99-sample target y. No original source
    readings, source ID, normalization metadata, or preimages reach the selector.
    This routine neither writes archives nor inspects network resources.
    """
    archives = tuple(archives)
    if len(archives) != 3 or tuple(a.source_id for a in archives) != SOURCE_IDS:
        raise ValueError('Missing, reordered, substituted, or duplicate source families')
    if any(type(a.blob) is not bytes or not a.blob for a in archives):
        raise ValueError('Archives must be pre-supplied immutable nonempty bytes')
    portable = Encoder()
    portable.decoder = portable_decode
    rows, slots, streams = [], [], {}
    totals=Counter(); by_source={}; corruptions=0
    for item in archives:
        audit=ingest(item.blob, item.source_id)
        if (audit.get('source')!=item.source_id or len(audit.get('slots', []))!=32
            or audit.get('archive_sha256')!=sha256(item.blob).hexdigest()):
            raise RuntimeError('P2X ingestion integrity or coverage mismatch')
        stats={'valid':0,'excluded':0,'wins':0,'ties':0,'losses':0,'paired_saved_bytes':0}
        for index, slot in enumerate(audit['slots']):
            if slot.get('slot') != index or slot.get('start_row')!=index*N:
                raise RuntimeError('P2X noncanonical fixed slot')
            start=index*N
            record={'source':item.source_id,'slot':index,'start_row':start,
                    'status':slot['status'],'invalid_values':slot['invalid_values'],
                    'missing_rows':slot['missing_rows'],'p2m_bytes':'',
                    'dense_zlib_bytes':'','saved_bytes':'','zero_target':''}
            if slot['status']=='EXCLUDED':
                if (slot['values'] is not None or
                    slot['invalid_values']+slot['missing_rows']<=0):
                    raise RuntimeError('Excluded slot cannot expose readings')
                stats['excluded']+=1
                slots.append(record)
                continue
            if (slot['status']!='VALID' or slot['invalid_values'] or slot['missing_rows']
                or slot['observed_rows']!=N or not isinstance(slot['values'], tuple)
                or len(slot['values'])!=N):
                raise RuntimeError('Inconsistent valid P2X slot')
            readings=np.asarray(slot['values'],dtype=np.float64)
            if not np.isfinite(readings).all():
                raise RuntimeError('Invalid P2X numeric vector')
            y=np.asarray(make_target(tuple(readings)),dtype=np.float64)
            if y.shape!=(N,) or not np.isfinite(y).all():
                raise RuntimeError('Invalid P2R target')
            zero=not np.any(y)
            record['zero_target']=bool(zero)
            selected, direct, k = choose(y,portable)
            if set(selected)!=set(METHODS) or set(direct)!=set(METHODS):
                raise RuntimeError('Seven locked methods not completely evaluated')
            lengths={}
            for method in METHODS:
                candidate=selected[method]
                blob=bytes(candidate.blob)
                if not blob:raise RuntimeError('Empty encoded stream')
                decoder=portable_decode if method=='p2m_frozen' else comparator_decode
                decoded=np.asarray(decoder(blob),dtype=np.float64)
                if decoded.shape!=(N,) or not np.isfinite(decoded).all():
                    raise RuntimeError('Wrong/nonfinite independent decoded vector')
                error=float(stable_error(y,decoded))
                declared_error=float(candidate.error)
                if (not math.isfinite(error) or not 0<=error<=TOL
                    or not math.isfinite(declared_error) or abs(error-declared_error)>1e-12):
                    raise RuntimeError('Error budget/independent decoder mismatch')
                corrupt=bytearray(blob)
                corrupt[-1]^=1
                try:
                    decoder(corrupt)
                except (TypeError, ValueError, OverflowError):
                    corruptions+=1
                else:
                    raise RuntimeError('Bit-flipped stream was accepted')
                path=f'{item.source_id}/{index:03d}/{method}.bin'
                if path in streams:raise RuntimeError('Duplicate codec output')
                streams[path]=blob
                lengths[method]=len(blob)
                totals[method]+=len(blob)
                rows.append({'source':item.source_id,'slot':index,'start_row':start,
                             'method':method,'label':str(candidate.label),
                             'encoded_bytes':len(blob), 'relative_l2':format(error,'.17g'),
                             'fallback':bool(candidate.fallback),
                             'direct_valid':bool(direct[method] and not candidate.fallback),
                             'support_k':k if k is not None else '',
                             'stream_sha256':sha256(blob).hexdigest()})
            delta=lengths['dense_fp16_zlib']-lengths['p2m_frozen']
            stats['valid']+=1
            stats['paired_saved_bytes']+=delta
            if delta>0:stats['wins']+=1
            elif delta==0:stats['ties']+=1
            else:stats['losses']+=1
            record.update(p2m_bytes=lengths['p2m_frozen'],
                          dense_zlib_bytes=lengths['dense_fp16_zlib'],saved_bytes=delta)
            slots.append(record)
        if stats['valid']+stats['excluded']!=32:raise RuntimeError('Missing slots')
        by_source[item.source_id]=stats
    valid=sum(v['valid'] for v in by_source.values())
    excluded=sum(v['excluded'] for v in by_source.values())
    if (len(slots)!=96 or valid+excluded!=96 or len(rows)!=7*valid or
        len(streams)!=len(rows) or corruptions!=len(rows)):
        raise RuntimeError('Incomplete fixed-slot/stream coverage')
    return ({'status':'P2Y_OFFLINE_INTEGRATED_SYNTHETIC_REHEARSAL_NOT_FINAL',
             'mock_slots':len(slots),'valid':valid,'excluded':excluded,
             'all_method_streams':len(streams),'corruption_rejections':corruptions,
             'method_bytes':{m:totals[m] for m in METHODS},'by_source':by_source,
             'primary_paired_saved_bytes':totals['dense_fp16_zlib']-totals['p2m_frozen'],
             'original_observations_accessed':False,'final_holdouts_evaluated':0,
             'candidate_frozen':False,'final_preregistration_frozen':False},
            rows,slots,streams)
