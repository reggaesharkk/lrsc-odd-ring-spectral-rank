"""V3-P2H operational selector profiling on P2F exploratory windows.

Reconstructs output y from archived public measurement snapshots, invokes
frozen P2B/P2C code, times fixed candidate menus versus exhaustive search.
This is development-only; does not read any reserved holdout.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics
import sys
sys.dont_write_bytecode = True
import time
import traceback
from collections import Counter, defaultdict

import numpy as np

TOL = 0.001
N = 99


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def load_original_p2f(root):
    path = root/'future_work/lrsc_operator_output_v3/real_data_p2f/run_p2f.py'
    report = json_load(root/'results/lrsc_operator_output_v3/p2f_real_data/p2f_summary.json')
    if sha(path).lower() != report['source_script_sha256'].lower():
        raise RuntimeError('P2F original script SHA256 mismatch')
    spec = importlib.util.spec_from_file_location('historical_p2f', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, report


def rel_err(x, decoded):
    d = np.asarray(decoded, dtype=np.float64)
    if d.shape != (N,) or not np.isfinite(d).all():
        return math.inf
    norm = float(np.linalg.norm(x))
    residual = float(np.linalg.norm(x-d))
    return residual/norm if norm else (0.0 if residual == 0 else math.inf)


def build_chooser(root, orig):
    enc_base, dec_base, enc_p2c, dec_p2c = orig.load_frozen_code(root)
    from v3p2b_benchmark import make_blob, pack_float

    def accept(y, name, blob, decoder):
        if blob is None:
            return None
        decoded = decoder(blob)
        error = rel_err(y, decoded)
        if error > TOL:
            return None
        return (len(blob), name, error, blob)

    def dense_candidate(y, bits, compression):
        try:
            payload = pack_float(y, bits//8)
        except (OverflowError, ValueError):
            return None
        blob = make_blob(0, bits//8, compression, payload)
        suffix = ('raw', 'zlib', 'zstd')[compression]
        return accept(y, f'P2B:dense_fp{bits}_{suffix}', blob, dec_base)

    def conventional(y):
        dense = dense_candidate(y, 16, 1)
        if dense is not None:
            return dense
        dense = dense_candidate(y, 32, 0)
        if dense is not None:
            return dense
        return dense_candidate(y, 64, 0)

    def two_mode(y):
        choices = []
        index = enc_p2c(y, 0)
        if index is not None:
            accepted = accept(y, 'P2C:index', index, dec_p2c)
            if accepted is not None:
                choices.append(accepted)
        dense = dense_candidate(y, 16, 1)
        if dense is not None:
            choices.append(dense)
        if not choices:
            fall = dense_candidate(y, 32, 0)
            if fall is None:
                fall = dense_candidate(y, 64, 0)
            if fall is None:
                raise RuntimeError('No passing fallback')
            choices.append(fall)
        return min(choices, key=lambda t: (t[0], t[1]))

    def exhaustive(y):
        choices = []
        for label, mode, blob in enc_base(y):
            candidate = accept(y, 'P2B:'+label, blob, dec_base)
            if candidate is not None:
                choices.append(candidate)
        for mode,name in ((0,'index'), (1,'runs')):
            blob = enc_p2c(y, mode)
            if blob is not None:
                candidate = accept(y, 'P2C:'+name, blob, dec_p2c)
                if candidate is not None:
                    choices.append(candidate)
        if not choices:
            raise RuntimeError('No passing exhaustive candidate')
        return min(choices, key=lambda t: (t[0], t[1]))

    return {
        'conventional': conventional,
        'two_mode': two_mode,
        'exhaustive': exhaustive,
    }


def main(root, out, repeats):
    if repeats not in (2, 3, 4, 5):
        raise ValueError('Timing repeats must be 2,3,4,or 5')
    if out.exists():
        raise RuntimeError('Output directory exists; refusing overwrite')
    orig, history = load_original_p2f(root)
    p2f_dir = root/'results/lrsc_operator_output_v3/p2f_real_data'
    p2g = json_load(root/'results/lrsc_operator_output_v3/p2g_linux_audit/p2g_summary.json')
    if (p2g['windows_checked'] != 142 or
        p2g['windows_matching_reported_windows_results'] != 142 or
        p2g['final_test_windows_evaluated'] != 0):
        raise RuntimeError('P2G evidence gate mismatch')
    if history['encoded_windows'] != 142 or history['final_test_windows_evaluated'] != 0:
        raise RuntimeError('P2F scope mismatch')
    source_work = root/'future_work/lrsc_operator_output_v3/real_data_p2f'
    specs_path = source_work/'SOURCE_SPECS.json'
    if sha(specs_path).lower() != history['source_specs_sha256'].lower():
        raise RuntimeError('Source spec hash mismatch')
    specs = json_load(specs_path)
    with (p2f_dir/'p2f_cases.csv').open(encoding='utf-8-sig',newline='') as f:
        historical_rows = list(csv.DictReader(f))
    if len(historical_rows) != 142:
        raise RuntimeError('Expected 142 historical rows')
    sources = {item['source']:item for item in history['source_files']}
    signals = []
    for source in specs['sources']:
        snap = source_work/'source_snapshots'/source['filename']
        original = sources[source['id']]
        if sha(snap).lower() != original['sha256'].lower():
            raise RuntimeError(f'Archived source hash mismatch: {snap}')
        values,row_count = orig.load_csv_series(snap, source['columns'], source['min_rows'])
        if row_count != original['row_count']:
            raise RuntimeError(f'CSV count mismatch: {snap}')
        for col in source['columns']:
            for rec in orig.iterate_windows(values[col],source['id'],col):
                if rec['invalid_count']:
                    raise RuntimeError('Missing windows unexpected for frozen P2F')
                y = orig.make_target(rec['readings'])
                if y.shape != (N,) or not np.isfinite(y).all():
                    raise RuntimeError('Invalid output')
                signals.append((source['id'],col,rec['start'],y))
    if len(signals) != 142:
        raise RuntimeError(f'Unexpected count {len(signals)}')

    choose = build_chooser(root, orig)
    # Warm up JIT-free libraries, compression and FFT to reduce first-call effect.
    for _,_,_,y in signals[:3]:
        for f in choose.values():
            f(y)

    rows = []
    for i, (source,col,start,y) in enumerate(signals):
        old=historical_rows[i]
        if (int(old['index'])!=i or old['source']!=source or
            old['column']!=col or int(old['start'])!=start or
            old['status']!='encoded'):
            raise RuntimeError(f'Historical row mismatch {i}')
        results = {}
        for key,fn in choose.items():
            durations=[]
            selections=[]
            for _ in range(repeats):
                before=time.perf_counter_ns()
                chosen=fn(y)
                durations.append((time.perf_counter_ns()-before)/1e6)
                selections.append(chosen)
            first=selections[0]
            if any(t[0]!=first[0] or t[1]!=first[1] or t[3]!=first[3] for t in selections[1:]):
                raise AssertionError(f'Non-deterministic {key} output for case {i}')
            if first[2] > TOL:
                raise AssertionError(f'Distortion gate violation {key} {i}')
            results[key]=(first,statistics.median(durations))
        best=results['exhaustive'][0]
        prior_file=p2f_dir/'winner_streams'/f'{i:04d}.bin'
        if sha(prior_file).lower() != old['winner_sha256'].lower():
            raise RuntimeError(f'Prior stream hash mismatch {i}')
        if (best[0] != int(old['best_bytes']) or
            best[1] != old['best_mode'] or
            hashlib.sha256(best[3]).hexdigest().lower()!=old['winner_sha256'].lower()):
            raise AssertionError(f'Exhaustive byte-for-byte replay mismatch {i}')
        row={'index':i,'source':source,'column':col,'start':start}
        for name,(result,elapsed) in results.items():
            row[name+'_bytes']=result[0]
            row[name+'_mode']=result[1]
            row[name+'_relative_l2']=result[2]
            row[name+'_median_ms']=round(elapsed,6)
        row['two_mode_extra_bytes']=row['two_mode_bytes']-row['exhaustive_bytes']
        rows.append(row)
        if (i+1)%25==0:
            print(f'P2H profiled {i+1}/142 outputs',flush=True)
    out.mkdir(parents=True)
    with (out/'p2h_cases.csv').open('x',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
    totals={}
    for name in choose:
        totals[name]={
            'encoded_bytes':sum(r[name+'_bytes'] for r in rows),
            'median_case_encoding_ms':statistics.median(r[name+'_median_ms'] for r in rows),
            'sum_per_case_median_ms':round(sum(r[name+'_median_ms'] for r in rows),6),
            'max_relative_l2':max(r[name+'_relative_l2'] for r in rows),
            'modes':dict(Counter(r[name+'_mode'] for r in rows)),
        }
    report={
        'status':'P2H_EXPLORATORY_SELECTOR_TIMING_NOT_FINAL',
        'cases':len(rows),
        'timing_repeats':repeats,
        'prior_winner_files_byte_for_byte_replayed':len(rows),
        'prior_full_selector_total_bytes':history['families_and_series']['european_stock_indices']['all_valid']['best_bytes'] + history['families_and_series']['seattle_weather']['all_valid']['best_bytes'] + history['families_and_series']['mauna_loa_co2']['all_valid']['best_bytes'],
        'final_windows_evaluated':0,
        'target':'operator outputs from archived public measured series',
        'selector_modes':{
            'conventional':'dense FP16 zlib; fallback dense FP32 raw, then FP64 raw',
            'two_mode':'P2C index and dense FP16 zlib; fallback dense FP32 raw, then FP64 raw',
            'exhaustive':'all existing P2B candidates and P2C index/runs',
        },
        'totals':totals,
        'p2f_source_sha256':sha(source_work/'run_p2f.py'),
        'p2h_script_sha256':sha(Path(__file__)),
        'limitations':[
            'Replays previously explored data: not a fresh blind evaluation',
            'All three selectors contain full stream headers; no external format tag required',
            'Per-window median timings reflect this CPU and software state, not independently benchmarked performance',
            'Time includes generating and validating candidates; does not measure disk I/O or energy',
            'Mode choice uses only the output samples y',
            'Original measurements are not compressed',
            'No LRSC-specific advantage established; generic sparse Laplacian mechanism',
            'Neither reserved final holdout was read',
        ],
    }
    if totals['exhaustive']['encoded_bytes']!=12169:
        raise AssertionError('Full selector total must reproduce 12,169 bytes')
    (out/'p2h_summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)
    print('PASS: P2H 142 CASES, FULL CODEC BYTE-FOR-BYTE REPLAY',flush=True)
    print('Final holdout evaluated: 0',flush=True)

if __name__ == '__main__':
    try:
        parser=argparse.ArgumentParser()
        parser.add_argument('--root',required=True,type=Path)
        parser.add_argument('--out',required=True,type=Path)
        parser.add_argument('--repeats',type=int,default=3)
        args=parser.parse_args()
        main(args.root,args.out,args.repeats)
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
