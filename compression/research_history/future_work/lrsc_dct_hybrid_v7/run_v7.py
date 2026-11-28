"""LRSC v7: DCT-only versus hybrid DCT+LRSC residual on pinned v5 data.

Development benchmark (data already seen in v5/v6); NOT unseen validation.
Reads existing v1/v5/v6 evidence. Writes only results/v7.
Example: python run_v7.py --root D:\\2111
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import platform
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import ldh7_encoder as e
from independent_ldh7_decoder import N, HEADER, CRC, decode_ldh7, spatial_lrsc_atoms


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_module(name, path):
    spec=importlib.util.spec_from_file_location(name,path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Cannot import {path}')
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def run(root):
    root=Path(root)
    out=root/'results/v7'
    out.mkdir(parents=True,exist_ok=True)
    old5=json.loads((root/'results/v5/real_data_summary.json').read_text(encoding='utf-8-sig'))
    old6=json.loads((root/'results/v6/v6_summary.json').read_text(encoding='utf-8-sig'))
    base_rows=list(csv.DictReader((root/'results/v5/real_data_cases.csv').open('r',encoding='utf-8-sig',newline='')))
    prev6=list(csv.DictReader((root/'results/v6/v6_real_data_comparison.csv').open('r',encoding='utf-8-sig',newline='')))
    v1path=root/'future_work/lrsc_channel_codec_v1/codec_bitstream_v1.py'
    v6path=root/'future_work/lrsc_shift_hybrid_v6/run_v6.py'
    # Crucial: no silent changes to existing reference sources or input window data.
    if sha(v1path)!=old5['source_hashes']['v1']:
        raise RuntimeError('V1 source hash differs from pinned v5')
    if sha(v6path)!=old6['v6_source_sha256']:
        raise RuntimeError('V6 runner source hash differs from pinned v6')
    # V6 imports its companion independent decoder at module import time.
    if str(v6path.parent) not in sys.path:
        sys.path.insert(0, str(v6path.parent))
    v6=load_module('v6_pinned_reference',v6path)
    v1=load_module('v1_pinned_reference',v1path)
    _,ref_D=v1.reference()
    D=v6.build_normalized_dictionary(ref_D)
    basis=e.dct_basis()
    base=np.asarray(spatial_lrsc_atoms())
    # Independent real-space dictionary versus numerical FFT construction.
    drift=float(np.linalg.norm(ref_D[:,v6.WITNESS] / np.linalg.norm(ref_D[:,v6.WITNESS],axis=0) - base.T))
    if drift>1e-9:
        raise AssertionError(f'Independent LRSC base mismatch: {drift}')
    if D.shape!=(N,11*N) or basis.shape!=(N,N-1):
        raise AssertionError('Unexpected model dimensions')
    windows=v6.load_v5_windows(root,old5)
    if len(windows)!=67 or len(base_rows)!=67 or len(prev6)!=67:
        raise RuntimeError('Missing v5/v6 rows')
    results=[]
    for index, ((dataset,start,x),old_row,old6row) in enumerate(zip(windows,base_rows,prev6)):
        if dataset != old_row['dataset'] or start != int(old_row['start_index']) or dataset != old6row['dataset'] or start != int(old6row['start_index']):
            raise RuntimeError(f'Ordering mismatch at window {index}')
        budget=int(old_row['winning_bytes'])
        dct_only,order,coeff,dc,_=e.dct_search(x,basis)
        hybrid,diag=e.hybrid_search(x,basis,D,order,coeff,dc,min(budget,dct_only['bytes'] if dct_only else budget))
        best_name='v5_baseline'
        best_size=budget
        if dct_only and dct_only['bytes']<best_size:
            best_name='DCT_only'
            best_size=dct_only['bytes']
        if hybrid and hybrid['bytes']<best_size:
            best_name='DCT_plus_LRSC'
            best_size=hybrid['bytes']
        results.append({
            'dataset':dataset,'start_index':start,'v5_mode':old_row['winner'],
            'v5_bytes':budget,
            'dct_only_passed':dct_only is not None,
            'dct_only_bytes':dct_only['bytes'] if dct_only else '',
            'dct_only_coeffs':dct_only['dct'] if dct_only else '',
            'dct_only_error':dct_only['error'] if dct_only else '',
            'hybrid_passed':hybrid is not None,
            'hybrid_bytes':hybrid['bytes'] if hybrid else '',
            'hybrid_dct_coeffs':hybrid['dct'] if hybrid else '',
            'hybrid_lrsc_atoms':hybrid['lrsc'] if hybrid else '',
            'hybrid_error':hybrid['error'] if hybrid else '',
            'hybrid_best_fp64_error':diag['best_fp64_error'],
            'hybrid_best_fp16_error':diag['best_fp16_error'],
            'hybrid_max_atoms_tried':diag['maximum_lrsc_atoms_tried'],
            'winner':best_name,'winner_bytes':best_size,
            'bytes_saved_vs_v5':budget-best_size
        })
        if index==0 or (index+1)%10==0 or index+1==67:
            print(f'{index+1}/67 windows processed; {dataset} offset={start} baseline={budget}B winner={best_name} {best_size}B',flush=True)
    csvpath=out/'v7_real_data.csv'
    with csvpath.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
    summaries={}
    for dataset in old5['datasets']:
        group=[x for x in results if x['dataset']==dataset]
        summaries[dataset]={
            'windows':len(group),'winner_counts':dict(Counter(x['winner'] for x in group)),
            'dct_only_passing':sum(x['dct_only_passed'] for x in group),
            'hybrid_passing':sum(x['hybrid_passed'] for x in group),
            'hybrid_wins_over_v5_and_dct':sum(x['winner']=='DCT_plus_LRSC' for x in group),
            'mean_v5_bytes':sum(x['v5_bytes'] for x in group)/len(group),
            'mean_v7_bytes':sum(x['winner_bytes'] for x in group)/len(group),
            'saved_bytes':sum(x['bytes_saved_vs_v5'] for x in group),
            'minimum_hybrid_fp64_error':min((x['hybrid_best_fp64_error'] for x in group if x['hybrid_best_fp64_error'] is not None),default=None),
            'minimum_hybrid_fp16_error':min((x['hybrid_best_fp16_error'] for x in group if x['hybrid_best_fp16_error'] is not None),default=None)
        }
    report={
        'status':'experimental_not_certified','experiment':'LRSC_v7_DCT_only_vs_DCT_plus_shifted_LRSC',
        'cases':67,'tolerance':e.TOL,'model':'M=99,k=49,A=0.5,theta=0.08',
        'max_lrsc_residual_atoms':e.MAX_LRSC,'dct_prefixes':list(e.DCT_STEPS),
        'file_format':'DCT7 compact DCT-only (15+3K bytes), LDH7 hybrid (36+3K_DCT+4K_LRSC bytes), both with full headers and CRC32',
        'independent_decoder':'standalone stdlib only, exact file decode, cross-checked with NumPy',
        'basis_drift_frobenius':drift,'python':sys.version,'numpy':np.__version__,'platform':platform.platform(),
        'source_sha256':{
            'original_v1':sha(v1path),'original_v6':sha(v6path),'v5_summary':sha(root/'results/v5/real_data_summary.json'),
            'v6_summary':sha(root/'results/v6/v6_summary.json'),
            'encoder':sha(Path(__file__).with_name('ldh7_encoder.py')),
            'decoder':sha(Path(__file__).with_name('independent_ldh7_decoder.py')),
            'runner':sha(Path(__file__)),
        },
        'limitations':[
            'These 67 data windows were previously seen during v5/v6 development; this is not a fresh holdout.',
            'V5 compressed byte sizes are from archived evidence; its encoders are not rerun here.',
            'Greedy LRSC pursuit considers only the documented limited DCT prefixes and <=12 atoms.',
            'DCT-only has its own compact header with no LRSC model parameters; hybrid carries those parameters.',
            'All candidates use float16 transform coefficients and float32 mean; decode error is measured under relative L2.',
            'No zfp/SZ3 or full lossless comparison; no novel general-purpose compression claim.',
            'No one can infer a physical/compression breakthrough merely from CRC32 or matching source hashes.'
        ],
        'summary':summaries,
    }
    outfile=out/'v7_summary.json'
    outfile.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summaries,indent=2))
    print('\nPASS: V7 67-WINDOW DCT/SHIFTED-LRSC DEVELOPMENT STUDY')
    print('Saved:',outfile)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=Path('D:/2111'))
    opts=ap.parse_args()
    run(opts.root)
