"""Source-hash-locked, development-only LRSC-channel representation evaluation.

NO network. NO final/holdout access. This is not prospective preregistration.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import numpy as np
from lrsc_p5_encoder import dense_candidates,sparse_candidate
from lrsc_p5_decoder import decode
from lrsc_p5_model import robust_relative_l2,N,MODEL_NAMES


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_package(package):
    manifest=package/'SHA256SUMS.txt'
    if not manifest.is_file():raise RuntimeError('package manifest missing')
    entries=[]
    for line in manifest.read_text(encoding='utf-8').splitlines():
        if not line.strip():continue
        digest,name=line.split('  ',1)
        if '/' in name or '\\' in name or name.startswith('.') or len(digest)!=64 or name in [n for _,n in entries]:
            raise RuntimeError('invalid SHA manifest')
        path=package/name
        if not path.is_file() or path.is_symlink() or sha(path)!=digest:
            raise RuntimeError('package SHA mismatch: '+name)
        entries.append((digest,name))
    if len(entries)<7:raise RuntimeError('incomplete package manifest')
    return len(entries)


def report(args):
    pkg=Path(args.package).resolve(strict=True)
    pin_count=check_package(pkg)
    root=Path(args.root).resolve(strict=True)
    work=root/'results'/'lrsc_operator_output_v3'/'p2_development'
    data_path=work/'development_outputs.npy'
    index_path=work/'development_index.json'
    for p in (data_path,index_path):
        if not p.is_file() or p.is_symlink():
            raise RuntimeError('Missing or symbolic-link development input: '+str(p))
    index=json.loads(index_path.read_text(encoding='utf-8-sig'))
    if not isinstance(index,dict) or 'dataset_sha256' not in index:
        raise RuntimeError('development index missing original source digest')
    if sha(data_path)!=index['dataset_sha256']:
        raise RuntimeError('Development vector SHA-256 does not match original index')
    a=np.load(data_path,allow_pickle=False)
    if a.shape!=(96,N) or not np.issubdtype(a.dtype,np.floating) or not np.isfinite(a).all():
        raise RuntimeError('Expected 96 finite floating development-only windows')
    rows=index.get('rows')
    if not isinstance(rows,list) or len(rows)!=96:
        raise RuntimeError('Original development metadata invalid')
    for i,row in enumerate(rows):
        if not isinstance(row,dict) or row.get('index')!=i:
            raise RuntimeError('Development row index/order mismatch')
        if any('holdout' in str(k).lower() or 'final'==str(k).lower() for k in row):
            raise RuntimeError('Unexpected holdout/final metadata in development index')
    target=Path(args.out)
    if target.exists():raise RuntimeError('Output already exists: refusing overwrite')
    target.mkdir(parents=True,exist_ok=False)
    try:
        blobs=target/'streams';blobs.mkdir()
        records=[]
        methods=['dense_fp16_zlib','raw64']+[MODEL_NAMES[k] for k in (1,2,3)]
        costs={p:0 for p in ['lrsc_plus_fallback','orbit_shift_plus_fallback','fourier_plus_fallback']}
        choices={p:{} for p in costs}
        per_family={}
        comparison={'lrsc_smaller':0,'equal':0,'shifted_control_smaller':0}
        zero_counts={'zero_windows':0,'nonzero_windows':0}
        for i,y in enumerate(a):
            candidates=dense_candidates(y)
            for mid in (1,2,3):
                blob=sparse_candidate(y,mid)
                if blob is not None:candidates[MODEL_NAMES[mid]]=blob
            base=min((m for m in ('dense_fp16_zlib','raw64') if m in candidates),key=lambda m:(len(candidates[m]),m))
            families={
              'lrsc_plus_fallback':[base,'lrsc_original_mask'],
              'orbit_shift_plus_fallback':[base,'orbit_shifted_mask_control'],
              'fourier_plus_fallback':[base,'unmasked_fourier_control'],
            }
            winners={}
            for policy,options in families.items():
                eligible=[m for m in options if m in candidates]
                winner=min(eligible,key=lambda m:(len(candidates[m]),m))
                winners[policy]=winner
                costs[policy]+=len(candidates[winner])
                choices[policy][winner]=choices[policy].get(winner,0)+1
            family=str(rows[i].get('family','UNKNOWN'))
            stratum='zero_windows' if np.count_nonzero(y)==0 else 'nonzero_windows'
            zero_counts[stratum]+=1
            family_totals=per_family.setdefault(family,{p:0 for p in costs})
            for policy,winner in winners.items():
                family_totals[policy]+=len(candidates[winner])
            lsize=len(candidates[winners['lrsc_plus_fallback']]);ssize=len(candidates[winners['orbit_shift_plus_fallback']])
            comparison['lrsc_smaller' if lsize<ssize else ('shifted_control_smaller' if lsize>ssize else 'equal')]+=1
            for method,blob in candidates.items():
                rec=decode(blob)
                err=robust_relative_l2(y,rec)
                if not np.isfinite(err) or err>0.001:
                    raise RuntimeError(f'decoder error at {i}/{method}: {err}')
                if method=='raw64' and not np.array_equal(y.astype('<f8').view(np.uint64),rec.view(np.uint64)):
                    raise RuntimeError('raw64 exact failure')
                p=blobs/f'{i:03d}_{method}.bin'
                with p.open('xb') as f:f.write(blob)
                records.append({'index':i,'family':family,'method':method,
                                'nbytes':len(blob),'sha256':sha(p),'relative_l2':format(err,'.17g'),
                                'selected_lrsc':int(winners['lrsc_plus_fallback']==method),
                                'selected_shift':int(winners['orbit_shift_plus_fallback']==method),
                                'selected_fourier':int(winners['fourier_plus_fallback']==method)})
        with (target/'P5_CASES.csv').open('x',newline='',encoding='utf-8') as f:
            wr=csv.DictWriter(f,fieldnames=list(records[0]));wr.writeheader();wr.writerows(records)
        r={'status':'I3_P5_DEV_LRSC_MASK_CANDIDATE_EXPLORATORY_NOT_PREREGISTERED',
           'scope':'96 original hash-verified development operator-output vectors only',
           'source_file_sha256':sha(data_path),'source_index_sha256':sha(index_path),
           'source_path':str(data_path),'source_hash_verified':True,
           'theorem_parameters':{'M':99,'A':0.5,'theta':0.08,'active_orbits':41},
           'input_windows':96,'valid_candidate_records':len(records),'complete_serialized_policy_bytes':costs,
           'selected_modes':choices,'per_family_complete_serialized_bytes':per_family,
           'paired_lrsc_vs_orbit_shift':comparison,'zero_and_nonzero_window_counts':zero_counts,
           'methods':'LRSC masked theorem-channel dictionary vs same-size orbit-shift mask control and unmasked Fourier control; same OMP/FP16/CRC framing and dense fallback',
           'absolute_comparison_caution':'No LRSC-specific advantage may be claimed; this only probes mask dependence and not the full channel-rank/K11 theorem; results are development-only',
           'external_network_calls':0,'historical_holdouts_touched':False,
           'scientific_preregistration_frozen':False,'first_prospective_GET_authorized':False,
           'native_decoder_independence_certified':False,
           'package_source_hashes_verified':pin_count,
           'note':'No historical P2C performance equivalence inferred; this is a NEW codec with new framing and objective.'}
        (target/'P5_DEV_SUMMARY.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n',encoding='utf-8')
        files=sorted(p for p in target.rglob('*') if p.is_file())
        (target/'P5_EVIDENCE_SHA256.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(target).as_posix()}\n' for p in files),encoding='utf-8')
        print(json.dumps(r,sort_keys=True,indent=2))
        print('PASS: 96 HASH-VERIFIED DEVELOPMENT VECTORS; 0 HOLDOUTS; ZERO PUBLIC GET')
        print('Evidence:',target)
    except BaseException:
        (target/'P5_RUN_FAILED_UNTRUSTED.txt').write_text('Run failed; do not treat partial streams as scientific evidence.\n',encoding='utf-8')
        raise


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True)
    p.add_argument('--package',required=True)
    p.add_argument('--out',required=True)
    args=p.parse_args()
    report(args)
if __name__=='__main__':main()
