"""Locked-shape descriptive scoring for P2AC artificial replay; no inferential claims."""
from __future__ import annotations
from collections import Counter
import math

METHODS=('p2m_frozen','raw_fp64','raw_fp32','dense_fp16_zlib',
         'dense_fp16_zstd','generic_identity_sparse','generic_support_matched')
SOURCE_IDS=('appliance_energy_374','bike_hourly_275','metro_traffic_492')
TOL=0.001


def summarize(rows,slots):
    if len(slots)!=96:raise ValueError('Expected exactly 96 fixed slots')
    byslot={}
    for slot in slots:
        key=(slot['source'],int(slot['slot']))
        if slot['source'] not in SOURCE_IDS or key in byslot or int(slot['start_row'])!=99*key[1] or not 0<=key[1]<32:
            raise ValueError('Invalid/duplicate slot key')
        byslot[key]=slot
    if set(byslot)!={(sid,i) for sid in SOURCE_IDS for i in range(32)}:
        raise ValueError('Source/slot population incomplete')
    records={};totals=Counter()
    for row in rows:
        key=(row['source'],int(row['slot']),row['method'])
        if key in records or row['method'] not in METHODS:raise ValueError('Duplicate or invalid codec record')
        status=byslot.get(key[:2],{}).get('status')
        if status!='VALID':raise ValueError('Codec output for excluded/unknown slot')
        err=float(row['relative_l2']);n=int(row['encoded_bytes'])
        if not math.isfinite(err) or not 0<=err<=TOL or n<1:
            raise ValueError('Invalid stream error or size')
        records[key]=row;totals[key[2]]+=n
    valid=[key for key,s in byslot.items() if s['status']=='VALID']
    excluded=[key for key,s in byslot.items() if s['status']=='EXCLUDED']
    if len(valid)+len(excluded)!=96:
        raise ValueError('Unknown slot status')
    expected={(s,i,m) for s,i in valid for m in METHODS}
    if set(records)!=expected:raise ValueError('Missing or extra stream method')
    sources={};zero_groups={True:Counter(),False:Counter()}
    for sid in SOURCE_IDS:
        pairs=[]
        for src,i in valid:
            if src!=sid:continue
            baseline=int(records[src,i,'dense_fp16_zlib']['encoded_bytes'])
            candidate=int(records[src,i,'p2m_frozen']['encoded_bytes'])
            diff=baseline-candidate
            pairs.append(diff)
            zero=by_slot_zero(byslot[src,i]['zero_target'])
            zero_groups[zero]['savings']+=diff
            zero_groups[zero]['slots']+=1
        sources[sid]={'allocated_slots':32,'eligible_slots':len(pairs),
                      'excluded_slots':sum(k[0]==sid for k in excluded),
                      'paired_saved_bytes':sum(pairs),'wins':sum(x>0 for x in pairs),
                      'ties':sum(x==0 for x in pairs),'losses':sum(x<0 for x in pairs)}
    if any(v['allocated_slots']!=v['eligible_slots']+v['excluded_slots'] for v in sources.values()):
        raise ValueError('Source denominator mismatch')
    return {'status':'P2AC_SYNTHETIC_DESCRIPTIVE_NOT_FINAL',
            'allocated_slots':96,'eligible_slots':len(valid),'excluded_slots':len(excluded),
            'streams':len(records),'serialized_bytes_by_method':{m:totals[m] for m in METHODS},
            'primary_saved_bytes':totals['dense_fp16_zlib']-totals['p2m_frozen'],
            'primary_saved_fraction_of_baseline':
                (totals['dense_fp16_zlib']-totals['p2m_frozen'])/totals['dense_fp16_zlib'] if totals['dense_fp16_zlib'] else None,
            'per_source':sources,'zero_target_strata':{str(k).lower():dict(v) for k,v in zero_groups.items()},
            'scope':'artificial deterministic fixtures, no scientific generalization',
            'selection_overhead':'NOT_INCLUDED; requires separate preregistered protocol accounting',
            'independent_decoder_implementation':'NOT_CERTIFIED'}


def by_slot_zero(flag):
    if isinstance(flag,bool):return flag
    if isinstance(flag,str) and flag.lower() in ('true','false'):return flag.lower()=='true'
    raise ValueError('Invalid zero-target flag')
