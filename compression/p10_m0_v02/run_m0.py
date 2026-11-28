#!/usr/bin/env python3
"""Offline P10-M0 numerical preflight; writes reproducible, local evidence files."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import random
import struct
import sys
import unittest

from p10_m0_math import curvature_from_signal, reconstruct_prefix, reconstruct_green_oracle


def fixtures():
    rng=random.Random(20261124)
    for n in [3,7,17,128,256]:
        t=[i/(n-1) for i in range(n)]
        scenarios={
            'zeros':[0.0]*n,
            'constant':[7.25]*n,
            'affine':[3.0+0.125*i for i in range(n)],
            'sinusoid':[math.sin(2*math.pi*2*z) for z in t],
            'step':[-4.0 if i<n//2 else 2.0 for i in range(n)],
            'spike':[4.0 if i==n//2 else 0.0 for i in range(n)],
            'decimal_quantized':[round(2.6*math.sin(10*z),1) for z in t],
            'rough':[rng.uniform(-2.0,2.0) for _ in range(n)],
            'large_offset':[1e9+0.25*math.sin(7*z) for z in t],
        }
        for family,x in scenarios.items():
            yield n,family,x


def run(output: Path) -> None:
    output.mkdir(parents=True,exist_ok=True)
    source=Path(__file__).resolve().parent
    suite=unittest.defaultTestLoader.discover(str(source),pattern='test_p10_m0.py',top_level_dir=str(source))
    ntests=suite.countTestCases()
    trace=io.StringIO()
    result=unittest.TextTestRunner(stream=trace,verbosity=2).run(suite)
    (output/'P10_M0_TESTS_CONSOLE.txt').write_bytes(trace.getvalue().encode('utf-8'))
    if not result.wasSuccessful():
        raise SystemExit('M0 tests FAILED; no passing evidence summary produced')

    rows=[]; max_e=0.; max_oracle=0.
    for n,family,x in fixtures():
        d=curvature_from_signal(x)
        ans=reconstruct_prefix(n,x[0],x[-1],d)
        oracle=reconstruct_green_oracle(n,x[0],x[-1],d)
        err=max(abs(a-b) for a,b in zip(ans,x))
        diff=max(abs(a-b) for a,b in zip(ans,oracle))
        max_e=max(max_e,err)
        max_oracle=max(max_oracle,diff)
        packed=b''.join(struct.pack('<d',a) for a in ans)
        rows.append(dict(length=n,family=family,max_abs_vs_input=repr(err),
                         max_abs_vs_oracle=repr(diff),decoded_binary64_sha256=hashlib.sha256(packed).hexdigest()))
    assert len(rows)==45

    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=list(rows[0].keys()),lineterminator='\n')
    w.writeheader(); w.writerows(rows)
    (output/'P10_M0_CASES.csv').write_bytes(buf.getvalue().encode('utf-8'))

    fingerprint=[]
    for n in (3,7,128,256):
        d={1:0.125,n-2:-0.0625} if n>3 else {1:0.125}
        values=reconstruct_prefix(n,1.25,-2.75,d)
        fingerprint.append({'n':n,'hex':[v.hex() for v in values]})
    fp=hashlib.sha256(json.dumps(fingerprint,sort_keys=True,separators=(',',':')).encode()).hexdigest()

    report={
      'status':'OFFLINE_MATH_PREFLIGHT_ONLY_NOT_A_COMPRESSOR',
      'protocol':'P10_DRAFT_V0_2_NOT_FROZEN',
      'no_new_network_or_prospective_data':True,
      'historical_final_holdouts_accessed':False,
      'independent_wire_decoder_implemented':False,
      'cross_platform_bitwise_parity_proven':False,
      'unit_tests_passed':ntests,
      'synthetic_cases':len(rows),
      'case_lengths':[3,7,17,128,256],
      'max_abs_difference_vs_original_toy_x':max_e,
      'max_abs_difference_vs_independent_green_oracle':max_oracle,
      'reference_binary64_hex_sha256':fp,
      'decoder_time_complexity':'O(n) arithmetic; no BLAS or matrix inversion',
      'numerical_claim':'Toy-case comparison only; no a priori uniform rounding bound',
      'future_stage':'M1 independent serialized bitstream decoder and corrupted-input tests'
    }
    (output/'P10_M0_SUMMARY.json').write_bytes((json.dumps(report,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode('utf-8'))
    hashes=[]
    for filename in ['P10_M0_CASES.csv','P10_M0_SUMMARY.json','P10_M0_TESTS_CONSOLE.txt']:
        hashv=hashlib.sha256((output/filename).read_bytes()).hexdigest()
        hashes.append(f'{hashv}  {filename}')
    (output/'P10_M0_EVIDENCE_SHA256.txt').write_bytes(('\n'.join(hashes)+'\n').encode('ascii'))
    print(f'PASS {ntests}/{ntests} unit tests; 45 toy cases, O(n) vs Green oracle')
    print('Max absolute error vs original toy data:',repr(max_e))
    print('Max absolute disagreement vs Green oracle:',repr(max_oracle))
    print('Reference binary64 SHA256:',fp)
    print('Evidence directory:',output)


if __name__=='__main__':
    pa=argparse.ArgumentParser()
    pa.add_argument('--output',type=Path,required=True)
    args=pa.parse_args()
    run(args.output)
