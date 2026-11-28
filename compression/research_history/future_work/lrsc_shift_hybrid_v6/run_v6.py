"""LRSC shifted-atom v6 experiment on pinned v5 observational data.

Usage: python run_v6.py --root D:\\2111   (Windows)

The script reads, but never writes to, v0-v5 code and data. Output goes under
D:\\2111\\results\\v6. Reuse of the same 67 v5 windows is a DEVELOPMENT
experiment, not a new independent held-out test. No theorem is modified.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import platform
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
from independent_lsh6_decoder import (
    A, THETA, K, M, WITNESS, HEADER, ENTRY, CRC,
    normalized_spatial_atoms, decode_lsh6
)

MAX_CHANNELS = 48
TOL = 0.001


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def import_from_file(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Could not import {path}')
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def serialize_lsh6(ids: list[int], coefficients: np.ndarray, dc: float) -> bytes:
    if len(ids) != len(coefficients):
        raise ValueError('IDs and coefficients have different lengths')
    records = sorted(zip(ids, coefficients), key=lambda p:p[0])
    if any(p[0] < 0 or p[0] >= M*len(WITNESS) for p in records):
        raise ValueError('Invalid atom ID')
    if len({p[0] for p in records}) != len(records):
        raise ValueError('Duplicate atom ID')
    head = HEADER.pack(b'LSH6', 1, 0, M, K, A, THETA, dc, len(ids))
    entries = b''.join(ENTRY.pack(int(i), float(c)) for i,c in records)
    without_crc = head + entries
    return without_crc + CRC.pack(zlib.crc32(without_crc) & 0xffffffff)


def shifted_dictionary(base: np.ndarray) -> np.ndarray:
    # Base shape 99x11, columns in WITNESS order.
    return np.column_stack([
        np.roll(base[:, base_idx], shift)
        for base_idx in range(len(WITNESS)) for shift in range(M)
    ])


def build_normalized_dictionary(reference_D: np.ndarray) -> np.ndarray:
    # Independent implementation and encoder Fourier implementation are compared.
    raw = reference_D[:, WITNESS]
    lengths = np.linalg.norm(raw, axis=0)
    if not np.all(np.isfinite(lengths)) or np.any(lengths <= 0):
        raise RuntimeError('Bad LRSC column norms')
    base = raw / lengths
    independently_built = np.asarray(normalized_spatial_atoms(),dtype=np.float64).T
    disagreement = np.linalg.norm(base - independently_built)
    if disagreement > 1e-9:
        raise AssertionError(f'Source and independent dictionary disagree: {disagreement}')
    return shifted_dictionary(base)


def experiment_encode(signal: np.ndarray, dictionary: np.ndarray, budget: int):
    """OMP, storing full fixed-format byte cost; independent decoder checks candidates."""
    dc = float(np.float32(np.mean(signal)))
    centered = signal - dc
    sig_norm = float(np.linalg.norm(signal))
    if sig_norm == 0:
        sig_norm = 1.0
    # A constant or sufficiently low-variation window needs no atom IDs.
    dc_only = serialize_lsh6([], np.zeros(0, dtype=np.float16), dc)
    dc_reconstruction = np.asarray(decode_lsh6(dc_only), dtype=np.float64)
    dc_error = float(np.linalg.norm(signal-dc_reconstruction)/sig_norm)
    if dc_error <= TOL:
        return {'passes': True, 'bytes': len(dc_only), 'channels': 0,
                'error': dc_error, 'blob': dc_only,
                'beats_baseline': len(dc_only) < budget}
    selected = []
    residual = centered.copy()
    first_passing = None
    first_error = None
    first_k = None
    for step in range(1, MAX_CHANNELS + 1):
        scores = np.abs(dictionary.T @ residual)
        if selected:
            scores[selected] = -1.0
        atom_index = int(np.argmax(scores))
        if not np.isfinite(scores[atom_index]) or scores[atom_index] <= 1e-13*sig_norm:
            break
        selected.append(atom_index)
        mat = dictionary[:, selected]
        fitted = np.linalg.lstsq(mat, centered, rcond=1e-12)[0]
        residual = centered - mat @ fitted
        if not np.isfinite(fitted).all() or np.max(np.abs(fitted)) > np.finfo(np.float16).max:
            continue
        try:
            quantized = fitted.astype(np.float16)
            blob = serialize_lsh6(selected, quantized, dc)
            # The independent stdlib decoder is authoritative for this candidate.
            decoded = np.asarray(decode_lsh6(blob), dtype=np.float64)
            error = float(np.linalg.norm(signal-decoded)/sig_norm)
        except (ValueError, OverflowError):
            continue
        if error <= TOL:
            first_passing, first_error, first_k = blob, error, step
            break
    if first_passing is None:
        return {'passes': False, 'bytes': None, 'channels': None, 'error': None, 'blob': None}
    return {'passes': True, 'bytes': len(first_passing), 'channels': first_k,
            'error': first_error, 'blob': first_passing, 'beats_baseline': len(first_passing) < budget}


def load_v5_windows(root: Path, baseline_report: dict):
    column_map = {'melbourne_temperature':'Temp', 'monthly_sunspots':'Sunspots', 'daily_birth_counts':'Births'}
    windows = []
    for dataset, meta in baseline_report['datasets'].items():
        source_url=meta['source_url']
        path = root / 'results/v5/datasets' / source_url.rsplit('/',1)[-1]
        if sha256(path) != meta['source_sha256']:
            raise RuntimeError(f'Dataset hash mismatch for {dataset}')
        with path.open('r', encoding='utf-8-sig', newline='') as f:
            reader=csv.DictReader(f)
            values=np.asarray([float(row[column_map[dataset]]) for row in reader],dtype=np.float64)
        if not np.isfinite(values).all():
            raise ValueError(f'Nonfinite {dataset} samples')
        for start in range(0, len(values)-98, 99):
            windows.append((dataset, start, values[start:start+99]))
    return windows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path('D:/2111'))
    args=parser.parse_args()
    root=args.root
    out=root/'results/v6'
    out.mkdir(parents=True,exist_ok=True)
    v5report=json.loads((root/'results/v5/real_data_summary.json').read_text(encoding='utf-8-sig'))
    v5rows=list(csv.DictReader((root/'results/v5/real_data_cases.csv').open('r',encoding='utf-8-sig',newline='')))
    sources={
      'v1':root/'future_work/lrsc_channel_codec_v1/codec_bitstream_v1.py',
      'v2':root/'future_work/lrsc_adaptive_v2/adaptive_probe.py',
      'v3':root/'future_work/lrsc_fourier_comparison_v3/compare.py',
      'independent_decoder':root/'future_work/lrsc_real_data_v5/independent_decoder.py',
      'v5_runner':root/'future_work/lrsc_real_data_v5/real_data_benchmark.py',
    }
    for label, path in sources.items():
        expected=v5report['source_hashes'][label]
        actual=sha256(path)
        if actual!=expected:
            raise RuntimeError(f'PINNED SOURCE CHANGED: {label}; expected {expected}; got {actual}')
    codec=import_from_file('lrsc_v1_unchanged',sources['v1'])
    _, reference_D=codec.reference()
    D=build_normalized_dictionary(reference_D)
    singular=np.linalg.svd(D,compute_uv=False)
    rank=int(np.sum(singular>singular[0]*1e-10))
    if rank!=98:
        raise AssertionError(f'Unexpected shifted dictionary rank {rank}')
    print(f'Shifted witness atom dictionary: shape={D.shape}, numerical zero-mean rank={rank}',flush=True)

    # A separate full-span test establishes the representation's capacity,
    # independent of the specific 48-atom pursuit stopping criterion.
    windows=load_v5_windows(root,v5report)
    if len(windows)!=len(v5rows):
        raise AssertionError(f'Window count mismatch: {len(windows)}, expected {len(v5rows)}')
    pairs=[]
    for i, ((dataset, start, signal), row) in enumerate(zip(windows,v5rows)):
        if dataset!=row['dataset'] or start!=int(row['start_index']):
            raise AssertionError(f'Window ID mismatch at row {i}')
        baseline=int(row['winning_bytes'])
        candidate=experiment_encode(signal,D,baseline)
        winner='shifted_LRSC' if candidate['passes'] and candidate['bytes']<baseline else row['winner']
        chosen_size=min(baseline,candidate['bytes']) if candidate['passes'] else baseline
        pairs.append({
          'dataset':dataset,'start_index':start,'baseline_v5_winner':row['winner'],
          'baseline_v5_bytes':baseline, 'shifted_lrsc_passes':candidate['passes'],
          'shifted_lrsc_bytes':candidate['bytes'],'shifted_lrsc_atoms':candidate['channels'],
          'shifted_lrsc_error':candidate['error'],'winner_v6':winner,
          'winner_v6_bytes':chosen_size,'bytes_saved':baseline-chosen_size,
          'candidate_sha256':hashlib.sha256(candidate['blob']).hexdigest() if candidate['blob'] else None
        })
        if i%10==0 or i+1==len(windows):
            print(f'{i+1}/{len(windows)} windows evaluated (latest {dataset} offset {start})',flush=True)
    csv_out=out/'v6_real_data_comparison.csv'
    with csv_out.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(pairs[0]));w.writeheader();w.writerows(pairs)
    families={}
    for dataset in v5report['datasets']:
        rows=[r for r in pairs if r['dataset']==dataset]
        families[dataset]={
            'windows':len(rows),
            'shifted_lrsc_passing':sum(r['shifted_lrsc_passes'] for r in rows),
            'shifted_lrsc_wins':sum(r['winner_v6']=='shifted_LRSC' for r in rows),
            'winner_counts':dict(Counter(r['winner_v6'] for r in rows)),
            'mean_v5_bytes':sum(r['baseline_v5_bytes'] for r in rows)/len(rows),
            'mean_v6_bytes':sum(r['winner_v6_bytes'] for r in rows)/len(rows),
            'bytes_saved':sum(r['bytes_saved'] for r in rows),
            'max_passing_shifted_error':max([r['shifted_lrsc_error'] for r in rows if r['shifted_lrsc_passes']],default=None),
        }
    report={
        'status':'exploratory_not_certified',
        'experiment':'v6_shifted_witness_lrsc_vs_pinned_v5_baselines',
        'cases':len(pairs), 'tolerance':TOL, 'max_omp_atoms':MAX_CHANNELS,
        'dictionary_columns':len(WITNESS)*M, 'dictionary_zero_mean_rank':rank,
        'bitstream_format':'LSH6 v1: 32-byte header incl. parameters/DC, 4 bytes per atom, 4-byte CRC32',
        'python':sys.version, 'numpy':np.__version__, 'platform':platform.platform(),
        'sha256':{label:sha256(path) for label,path in sources.items()},
        'v6_source_sha256':sha256(Path(__file__)),
        'independent_v6_decoder_sha256':sha256(Path(__file__).with_name('independent_lsh6_decoder.py')),
        'baseline_v5_sha256':sha256(root/'results/v5/real_data_summary.json'),
        'limitations':[
            'The 67 real-data windows were already used to develop and evaluate earlier codecs; this is not fresh independent held-out data.',
            'Shifted LRSC atoms form a new engineering dictionary, not an instance covered by the frozen LRSC rank theorem.',
            'OMP is greedy; an unsuccessful pursuit is not a proof of nonexistence of a more efficient representation.',
            'Every candidate uses the same relative L2 tolerance, but this is not equal to zfp/SZ3 pointwise error modes.',
            'The format uses 16-bit coefficients, float32 DC, explicitly included model parameters, 16-bit atom IDs, CRC32.',
            'The baseline v5 winners are read from the pinned v5 report, not re-encoded by their original algorithms in v6.',
            'CRC32 catches accidental corruption, not malicious tampering; model coefficients are regenerated from formulas.',
        ],
        'summary':families,
    }
    (out/'v6_summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(families,indent=2))
    print('\nPASS: V6 SHIFTED LRSC REAL-DATA COMPARISON')
    print('Report:',out/'v6_summary.json')

if __name__=='__main__':
    main()
