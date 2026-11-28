"""V3-P2J engineering-only replay of P2H's existing 142 explored windows.

No network calls. No holdout paths. Exact P2H mode/byte replay required.
Uses frozen P2B/P2C encoders and the standalone P2J independent decoder.
"""
from __future__ import annotations
import argparse
import csv
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics
import sys
import time

import numpy as np
from p2j_decoder import decode
from p2j_encoder import Encoder
from p2j_metric import relative_l2, TOL

N=99


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def readjson(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def check_csv_manifest(path, expected):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    if len(rows)!=expected or len({r['Path'] for r in rows})!=expected:
        raise RuntimeError('Manifest length/uniqueness failure: '+str(path))
    for r in rows:
        if sha(r['Path']).lower()!=r['SHA256'].lower():
            raise RuntimeError('Prior evidence source hash mismatch: '+r['Path'])


def load_original_p2f(root):
    p2f_dir=root/'results/lrsc_operator_output_v3/p2f_real_data'
    work=root/'future_work/lrsc_operator_output_v3/real_data_p2f'
    info=readjson(p2f_dir/'p2f_summary.json')
    script=work/'run_p2f.py'
    specs=work/'SOURCE_SPECS.json'
    if sha(script)!=info['source_script_sha256'] or sha(specs)!=info['source_specs_sha256']:
        raise RuntimeError('P2F frozen script/spec hashes mismatch')
    p=importlib.util.spec_from_file_location('frozen_p2f_functions',script)
    module=importlib.util.module_from_spec(p)
    p.loader.exec_module(module)
    return module,info,readjson(specs),work,p2f_dir


def main(root, out):
    if out.exists():
        raise RuntimeError('Output exists. Refusing overwrite: '+str(out))
    base=root/'results/lrsc_operator_output_v3'
    p2h_dir=base/'p2h_selector_profile'
    check_csv_manifest(p2h_dir/'P2H_EVIDENCE_SHA256.csv',4)
    p2f_dir=base/'p2f_real_data'
    check_csv_manifest(p2f_dir/'P2F_EVIDENCE_SHA256.csv',156)
    p2i=root/'results/lrsc_operator_output_v3/p2i_design_lock/P2I_DESIGN_SHA256.csv'
    check_csv_manifest(p2i,2)
    p2i_sources=root/'future_work/lrsc_operator_output_v3/selector_p2i/P2I_SOURCE_DEPENDENCIES_SHA256.csv'
    check_csv_manifest(p2i_sources,4)

    history=readjson(p2h_dir/'p2h_summary.json')
    if history['cases']!=142 or history['final_windows_evaluated']!=0 or history['totals']['two_mode']['encoded_bytes']!=12251:
        raise RuntimeError('P2H historical evidence mismatch')
    if sha(root/'future_work/lrsc_operator_output_v3/selector_p2h/audit_p2h.py')!=history['p2h_script_sha256']:
        raise RuntimeError('P2H script hash changed')
    with (p2h_dir/'p2h_cases.csv').open(encoding='utf-8-sig',newline='') as f:
        expected=list(csv.DictReader(f))
    if len(expected)!=142:
        raise RuntimeError('P2H historical cases incomplete')

    old, old_report, specs, work, _=load_original_p2f(root)
    if old_report['encoded_windows']!=142 or old_report['final_test_windows_evaluated']!=0:
        raise RuntimeError('P2F scope mismatch')
    snapshots={r['source']:r for r in old_report['source_files']}
    signals=[]
    for source in specs['sources']:
        snap=work/'source_snapshots'/source['filename']
        if sha(snap)!=snapshots[source['id']]['sha256']:
            raise RuntimeError('Archived measurement hash mismatch: '+str(snap))
        values,row_count=old.load_csv_series(snap,source['columns'],source['min_rows'])
        if row_count!=snapshots[source['id']]['row_count']:
            raise RuntimeError('Unexpected source rows')
        for col in source['columns']:
            for rec in old.iterate_windows(values[col],source['id'],col):
                if rec['invalid_count']:
                    raise RuntimeError('Missing sample in historical P2F window')
                y=old.make_target(rec['readings'])
                if y.shape != (N,) or not np.isfinite(y).all():
                    raise RuntimeError('Invalid target')
                signals.append((source['id'],col,rec['start'],y))
    if len(signals)!=142:
        raise RuntimeError('Expected 142 historical targets')
    enc=Encoder(root)
    # Independently confirm compatibility with original decoders, not encoders.
    from v3p2b_decoder import decode as old_p2b_decode
    from p2c_decoder import decode as old_p2c_decode

    streams=out/'winner_streams'
    streams.mkdir(parents=True,exist_ok=False)
    rows=[]
    counts=Counter()
    decode_times=[]
    encode_times=[]
    for i,(source,col,start,y) in enumerate(signals):
        old_row=expected[i]
        if (int(old_row['index'])!=i or old_row['source']!=source or old_row['column']!=col
            or int(old_row['start'])!=start):
            raise RuntimeError('P2H historical case identity mismatch '+str(i))
        start_time=time.perf_counter_ns()
        choice=enc.encode(y)
        encode_ms=(time.perf_counter_ns()-start_time)/1e6
        t0=time.perf_counter_ns()
        rec=decode(choice.blob)
        decode_ms=(time.perf_counter_ns()-t0)/1e6
        old_decoder=old_p2b_decode if choice.blob.startswith(b'P2B1') else old_p2c_decode
        reference=old_decoder(choice.blob)
        if tuple(rec)!=tuple(reference):
            raise RuntimeError('Standalone decoder disagrees with historical decoder: '+str(i))
        score=relative_l2(y,rec)
        if not math.isfinite(score) or score > TOL:
            raise RuntimeError('Reconstruction tolerance failed: '+str(i))
        if (choice.mode!=old_row['two_mode_mode'] or len(choice.blob)!=int(old_row['two_mode_bytes'])):
            raise RuntimeError('P2J does not reproduce P2H two-mode case '+str(i)+': '+repr((choice.mode,len(choice.blob),old_row['two_mode_mode'],old_row['two_mode_bytes'])))
        # Every selected stream must reject a damaged checksum.
        bad=bytearray(choice.blob)
        bad[-1]^=1
        try:
            decode(bad)
        except ValueError:
            pass
        else:
            raise RuntimeError('Corrupt stream accepted: '+str(i))
        file=streams/f'{i:04d}.bin'
        with file.open('xb') as f:
            f.write(choice.blob)
        digest=sha(file)
        if digest!=hashlib.sha256(choice.blob).hexdigest():
            raise RuntimeError('Saved stream digest mismatch')
        if len(file.read_bytes())!=len(choice.blob):
            raise RuntimeError('File length mismatch')
        counts[choice.mode]+=1
        encode_times.append(encode_ms)
        decode_times.append(decode_ms)
        rows.append(dict(index=i,source=source,column=col,start=start,
                         input_fp64_sha256=hashlib.sha256(np.asarray(y,dtype='<f8').tobytes()).hexdigest(),
                         mode=choice.mode,encoded_bytes=len(choice.blob),
                         relative_l2=score,encode_ms=round(encode_ms,6),
                         decode_ms=round(decode_ms,6),stream_sha256=digest))
        if (i+1)%25==0:
            print('P2J replayed',i+1,'/142',flush=True)
    total=sum(r['encoded_bytes'] for r in rows)
    if total!=12251 or counts!=Counter({'P2C:index':117,'P2B:dense_fp16_zlib':25}):
        raise RuntimeError('P2J replay totals diverged from P2H')
    with (out/'p2j_cases.csv').open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
    report=dict(status='P2J_ENGINEERING_REPLAY_NOT_FINAL',cases=142,
                final_holdout_cases_evaluated=0,original_measurements_compressed=False,
                candidate_frozen=False,
                verified_frozen_encoder_sources=enc.identity,
                p2h_expected_two_mode_bytes=12251,replayed_bytes=total,
                decoder_agreement=142,corruption_rejection=142,
                stable_max_relative_l2=max(r['relative_l2'] for r in rows),
                mode_counts=dict(counts),
                median_encoding_ms=statistics.median(encode_times),
                median_decoding_ms=statistics.median(decode_times),
                p2h_summary_sha256=sha(p2h_dir/'p2h_summary.json'),
                p2h_cases_sha256=sha(p2h_dir/'p2h_cases.csv'),
                timings_scope='Single unpinned replay, not P2H comparable benchmarking',
                limitations=['Development re-use, not new blind measurement',
                            'Frozen original P2C encoder retained unmodified',
                            'Encoder validated reconstruction from output y; decoder cannot establish fidelity without y',
                            'No LRSC-specific compression theorem',
                            'Final holdouts not read'])
    (out/'p2j_summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)
    print('PASS: P2J STANDALONE POLICY AND DECODER REPLAY 142/142',flush=True)
    print('Final holdout: NOT EVALUATED',flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    main(args.root,args.out)
