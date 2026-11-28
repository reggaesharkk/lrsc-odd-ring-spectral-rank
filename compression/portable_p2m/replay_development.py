"""P2M development-only exact encoder replay from existing P2F CSV snapshots.

Unlike the portable codec itself, this *audit harness* accepts --root to locate
previously explored P2F observations. It NEVER downloads, evaluates reserved
holdouts, or modifies historical artifacts. It does not import old encoders.
"""
from __future__ import annotations
import argparse
import csv
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
from lrsc_p2m import Encoder, decode, relative_l2, N, TOL


PACKAGE = Path(__file__).resolve().parent
REF = PACKAGE / 'reference'
P2L_SHA256 = 'a64376ab5774ec55437e09adb006577a2fcee94ebcb0bf80a624e5d86de49d1d'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def load_csv_series(path: Path, columns: list[str], min_rows: int):
    """Independent, exact P2F CSV conversion; no data interpolation."""
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not set(columns).issubset(reader.fieldnames):
            raise ValueError(f'CSV missing required columns: {path}')
        values = {column: [] for column in columns}
        count = 0
        for row in reader:
            count += 1
            for column in columns:
                text = (row.get(column) or '').strip()
                if text.lower() in ('', 'na', 'nan', 'null', 'none', '-999', '-99.99'):
                    values[column].append(None)
                    continue
                try:
                    num = float(text)
                except ValueError:
                    num = None
                values[column].append(num if num is not None and math.isfinite(num) else None)
    if count < min_rows:
        raise ValueError(f'Not enough source rows: {path}')
    return values, count


def make_target(samples):
    """Exact historical P2F numerical operation; used only in audit harness."""
    samples = np.asarray(samples, dtype=np.float64)
    if samples.shape != (N,) or not np.isfinite(samples).all():
        raise ValueError('Invalid P2F data window')
    sd = float(np.std(samples, ddof=0))
    x = np.zeros(N, dtype=np.float64) if sd == 0.0 else (
        0.7 * (samples - float(np.mean(samples))) / sd
    )
    l = np.roll(x, 1)
    r = np.roll(x, -1)
    j = x - np.minimum(np.minimum(l, x), r)
    stress = 0.5 * ((x-l)**2 + (x-r)**2)
    z = np.where(stress > 0.08, j, 0.0)
    y = 0.5*(np.roll(z, 1)+np.roll(z, -1))-z
    if not np.isfinite(y).all():
        raise ValueError('Nonfinite P2F derived target')
    return y


def archived_targets(root: Path, expected_rows: list[dict]):
    work = root/'future_work/lrsc_operator_output_v3/real_data_p2f'
    evidence = root/'results/lrsc_operator_output_v3/p2f_real_data'
    summary = read_json(evidence/'p2f_summary.json')
    if (summary.get('status') != 'V3_P2F_EXTERNAL_SOURCES_EXPLORATORY_NOT_FINAL' or
            summary.get('encoded_windows') != 142 or summary.get('window_slots') != 142 or
            summary.get('final_test_windows_evaluated') != 0):
        raise RuntimeError('Historical P2F summary scope mismatch')
    if (sha(work/'run_p2f.py') != summary['source_script_sha256'] or
            sha(work/'SOURCE_SPECS.json') != summary['source_specs_sha256']):
        raise RuntimeError('Historical P2F code or specs hash mismatch')
    specs = read_json(work/'SOURCE_SPECS.json')
    if (specs.get('protocol') != 'LRSC_V3_P2F_REAL_OBSERVATIONS_EXPLORATORY' or
            specs.get('n') != N or specs.get('input_window_stride') != N or
            specs.get('relative_l2_tolerance') != TOL or len(specs.get('sources', [])) != 3):
        raise RuntimeError('Historical P2F source protocol mismatch')
    snapshots = {r['source']: r for r in summary['source_files']}
    generated = []
    for source in specs['sources']:
        spec = snapshots[source['id']]
        path = work/'source_snapshots'/source['filename']
        if sha(path) != spec['sha256']:
            raise RuntimeError('Historical measurement snapshot hash mismatch: '+str(path))
        series, rowcount = load_csv_series(path, source['columns'], source['min_rows'])
        if rowcount != spec['row_count']:
            raise RuntimeError('Measurement row count mismatch')
        for column in source['columns']:
            vals = series[column]
            for start in range(0, len(vals)-N+1, N):
                window = vals[start:start+N]
                if any(v is None for v in window):
                    raise RuntimeError('Unexpected missing P2F development window')
                y = make_target(window)
                generated.append((source['id'], column, start, y))
    if len(generated) != 142:
        raise RuntimeError('Expected exactly 142 archived P2F derived targets')
    # Comparing source SHA256 before encoding prevents a procedural mismatch.
    for i, ((source, column, start, y), case) in enumerate(zip(generated, expected_rows)):
        if (int(case['index']) != i or source != case['source'] or
                column != case['column'] or start != int(case['start'])):
            raise RuntimeError(f'P2F input identity mismatch: {i}')
        input_hash = hashlib.sha256(np.asarray(y, dtype='<f8').tobytes()).hexdigest()
        if input_hash != case['input_fp64_sha256']:
            raise RuntimeError(f'P2F original input FP64 hash mismatch: {i}')
    return generated, summary


def run(root: Path, out: Path):
    if out.exists():
        raise RuntimeError('Output exists; refusing overwrite: '+str(out))
    cases = read_csv(REF/'p2j_cases.csv')
    fingerprints = read_csv(REF/'p2k_fingerprints.csv')
    if len(cases) != 142 or len(fingerprints) != 142:
        raise RuntimeError('Wrong archived reference counts')
    prior_zip = root/'results/lrsc_operator_output_v3/p2l_reproducibility_snapshot/P2L_SOURCE_AND_VECTOR_SNAPSHOT.zip'
    if sha(prior_zip) != P2L_SHA256:
        raise RuntimeError('P2L archival ZIP hash mismatch')
    # Cryptographic provenance and all input hashes checked BEFORE creating output.
    targets, source_info = archived_targets(root, cases)
    streams = out/'winner_streams'
    streams.mkdir(parents=True, exist_ok=False)
    encoder = Encoder()
    rows = []
    counts = Counter()
    for i, ((source, column, start, y), expected, fp) in enumerate(zip(targets, cases, fingerprints)):
        record = encoder.encode(y)
        old = (REF/'winner_streams'/f'{i:04d}.bin').read_bytes()
        if (record.mode != expected['mode'] or
                len(record.blob) != int(expected['encoded_bytes']) or
                record.blob != old):
            raise RuntimeError(f'New encoder differs from frozen P2J bytes/mode: {i}')
        if sha(REF/'winner_streams'/f'{i:04d}.bin') != expected['stream_sha256']:
            raise RuntimeError('P2L source stream mismatch')
        restored = decode(record.blob)
        score = relative_l2(y, restored)
        if not math.isfinite(score) or score > TOL:
            raise RuntimeError(f'P2M distortion violation: {i}')
        import struct
        digest = hashlib.sha256(struct.pack('<99d', *restored)).hexdigest()
        if digest != fp['decoded_fp64_sha256']:
            raise RuntimeError(f'P2M decoded fingerprint mismatch: {i}')
        damaged = bytearray(record.blob)
        damaged[-1] ^= 1
        try:
            decode(damaged)
        except ValueError:
            pass
        else:
            raise RuntimeError(f'P2M accepted corrupt stream: {i}')
        output = streams/f'{i:04d}.bin'
        with output.open('xb') as f:
            f.write(record.blob)
        rows.append({
            'index':i, 'source':source,'column':column,'start':start,
            'input_fp64_sha256':expected['input_fp64_sha256'],
            'mode':record.mode, 'encoded_bytes':len(record.blob),
            'relative_l2':score, 'stream_sha256':sha(output),
            'byte_exact_p2j':True, 'fp64_fingerprint_match':True
        })
        counts[record.mode] += 1
        if (i+1)%25 == 0:
            print(f'P2M exact re-encode {i+1}/142',flush=True)
    total = sum(row['encoded_bytes'] for row in rows)
    if (total != 12251 or counts != Counter({'P2C:index':117,'P2B:dense_fp16_zlib':25})):
        raise RuntimeError('P2M replay aggregate mismatch')
    with (out/'p2m_cases.csv').open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary = {
        'status':'P2M_PORTABLE_ENCODER_DEVELOPMENT_REPLAY_NOT_FINAL',
        'generated_utc':datetime.now(timezone.utc).isoformat(),
        'cases':len(rows), 'exact_encoded_byte_matches':len(rows),
        'decoded_fp64_fingerprint_matches':len(rows),
        'corruption_rejections':len(rows),
        'encoded_bytes':total,
        'mode_counts':dict(counts),
        'max_stable_relative_l2':max(row['relative_l2'] for row in rows),
        'tolerance':TOL,
        'p2l_snapshot_sha256':P2L_SHA256,
        'source_snapshots':[{ 'id':s['source'],'sha256':s['sha256']} for s in source_info['source_files']],
        'encoder_source_sha256':sha(PACKAGE/'lrsc_p2m/encoder.py'),
        'decoder_source_sha256':sha(PACKAGE/'lrsc_p2m/decoder.py'),
        'metric_source_sha256':sha(PACKAGE/'lrsc_p2m/metric.py'),
        'source_data_policy':'P2F exploratory archived CSVs, 142 previously inspected windows only',
        'encoder_requires_historical_paths':False,
        'audit_harness_requires_archived_source_paths':True,
        'candidate_frozen':False,
        'final_holdouts_evaluated':0,
        'limits':[ 'Development replay, not prospective or blind evaluation',
                   'Derived periodic-Laplacian operator outputs, not original measured series',
                   'Generic sparse signal coding, no LRSC-specific compression theorem',
                   'Timings are deliberately not compared in this replay',
                   'Decoded fidelity needs reference output y, checked by the audit harness' ]
    }
    (out/'p2m_summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    log=('PASS: P2M PORTABLE EXACT ENCODER REPLAY 142/142\n'
         'Bitstream bytes: 12251; modes: P2C:index=117 P2B:dense_fp16_zlib=25\n'
         'Decoded fingerprints: 142/142; corruption rejected: 142/142\n'
         'Final holdouts evaluated: 0; candidate frozen: false\n')
    (out/'p2m_replay_console.txt').write_text(log,encoding='utf-8')
    print(json.dumps(summary,indent=2),flush=True)
    print(log, end='',flush=True)


def main() -> int:
    parser=argparse.ArgumentParser(description='P2M historically explored P2F development-only exact replay')
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    run(args.root,args.out)
    return 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f'P2M REPLAY FAILED: {exc}',file=sys.stderr,flush=True)
        raise
