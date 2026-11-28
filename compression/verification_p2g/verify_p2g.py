"""Read-only V3-P2G audit of existing P2F winner bitstreams.

Run on WSL with --root /mnt/d/2111 and --out a new results directory.
Uses existing decoders, but NEVER calls an encoder or reads a holdout.
Reconstructs target from archived measured-source snapshots independently
of P2F's run_p2f.py, and independently evaluates reconstruction errors.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import struct
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path, PureWindowsPath

import numpy as np

N = 99
THETA = 0.08
TOL = 0.001


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path: Path):
    with path.open(newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def windows_path(win: str, root: Path) -> Path:
    path = PureWindowsPath(win)
    parts = path.parts
    if path.drive.lower() != 'd:' or len(parts) < 3 or parts[1].lower() != root.name.lower():
        raise AssertionError(f'Unsafe/unexpected evidence path: {win!r}')
    result = root.joinpath(*parts[2:])
    if not result.resolve().is_relative_to(root.resolve()):
        raise AssertionError('Manifest path escapes root')
    return result


def load_decoder(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.decode


def reference_y(readings):
    # Independent formulation with exactly the original specified convention.
    raw = np.array(readings, dtype=np.float64)
    assert raw.shape == (N,) and np.isfinite(raw).all()
    sd = float(np.std(raw, ddof=0))
    x = np.zeros(N, dtype=np.float64) if sd == 0 else 0.7 * (raw - float(np.mean(raw))) / sd
    left, right = np.roll(x, 1), np.roll(x, -1)
    minimum = np.minimum(np.minimum(left, x), right)
    stress = 0.5 * (np.square(x - left) + np.square(x - right))
    masked = np.where(stress > THETA, x - minimum, 0.0)
    return 0.5 * (np.roll(masked, -1) + np.roll(masked, 1)) - masked


def norm_error(reference, restored):
    numerator = float(np.linalg.norm(reference - restored))
    denominator = float(np.linalg.norm(reference))
    return numerator / denominator if denominator else (0.0 if numerator == 0 else float('inf'))


def expected_mode(blob: bytes) -> str:
    if blob[:4] == b'P2B1':
        if len(blob) < 14:
            raise AssertionError('Short P2B stream')
        magic, version, mode, precision, entropy, n = struct.unpack_from('<4sBBBBH', blob)
        if version != 1 or n != N:
            raise AssertionError('P2B version or length mismatch')
        mode_name = {0:'dense',1:'sparse_output',2:'sparse_preimage'}.get(mode)
        prec_name = {2:'fp16',4:'fp32',8:'fp64'}.get(precision)
        entropy_name = {0:'raw',1:'zlib',2:'zstd'}.get(entropy)
        if not mode_name or not prec_name or not entropy_name:
            raise AssertionError('Unknown P2B mode')
        return f'P2B:{mode_name}_{prec_name}_{entropy_name}'
    if blob[:4] == b'L3C1':
        if len(blob) < 13:
            raise AssertionError('Short P2C stream')
        magic, version, mode, n = struct.unpack_from('<4sBBH', blob)
        if version != 1 or n != N or mode not in (0, 1):
            raise AssertionError('P2C version/mode/length mismatch')
        return 'P2C:' + ('index' if mode == 0 else 'runs')
    raise AssertionError('Unknown stream family: no self-describing tag')


def main(root: Path, out: Path):
    if out.exists():
        raise FileExistsError(f'Refusing overwrite of existing results: {out}')
    p2f = root / 'results/lrsc_operator_output_v3/p2f_real_data'
    work = root / 'future_work/lrsc_operator_output_v3/real_data_p2f'
    raw = work / 'source_snapshots'
    manifest = p2f / 'P2F_EVIDENCE_SHA256.csv'
    evidence = read_csv(manifest)
    if len(evidence) != 156:
        raise AssertionError('Expected 156 prior evidence records')
    resolved_paths = [windows_path(e['Path'], root) for e in evidence]
    if len(set(resolved_paths)) != 156:
        raise AssertionError('Duplicate manifest entries')
    for entry, path in zip(evidence, resolved_paths):
        if not path.is_file() or sha(path).lower() != entry['SHA256'].lower():
            raise AssertionError(f'Prior P2F evidence changed: {path}')

    summary = json.loads((p2f/'p2f_summary.json').read_text(encoding='utf-8-sig'))
    specs = json.loads((work/'SOURCE_SPECS.json').read_text(encoding='utf-8-sig'))
    cases = read_csv(p2f/'p2f_cases.csv')
    if (summary['status'] != 'V3_P2F_EXTERNAL_SOURCES_EXPLORATORY_NOT_FINAL'
            or summary['window_slots'] != 142
            or summary['encoded_windows'] != 142
            or summary['missing_windows'] != 0
            or summary['final_test_windows_evaluated'] != 0
            or len(cases) != 142 or specs['n'] != N):
        raise AssertionError('Historical P2F scope mismatch')

    b_code = root/'future_work/lrsc_operator_output_v3/prospective_p2/baseline_p2b'
    c_code = root/'future_work/lrsc_operator_output_v3/prospective_p2/candidate_p2c'
    b_report = json.loads((root/'results/lrsc_operator_output_v3/p2_baselines/p2b_summary.json').read_text(encoding='utf-8-sig'))
    c_report = json.loads((root/'results/lrsc_operator_output_v3/p2_candidate/p2c_summary.json').read_text(encoding='utf-8-sig'))
    b_decoder_file = b_code/'v3p2b_decoder.py'
    c_decoder_file = c_code/'p2c_decoder.py'
    if sha(b_decoder_file).lower() != b_report['decoder_sha256'].lower():
        raise AssertionError('Frozen P2B decoder changed')
    if sha(c_decoder_file).lower() != c_report['decoder_sha256'].lower():
        raise AssertionError('Frozen P2C decoder changed')
    b_decode = load_decoder(b_decoder_file, '_verified_p2b_decoder')
    c_decode = load_decoder(c_decoder_file, '_verified_p2c_decoder')

    if sha(work/'run_p2f.py').lower() != summary['source_script_sha256'].lower():
        raise AssertionError('P2F runner hash changed')
    if sha(work/'SOURCE_SPECS.json').lower() != summary['source_specs_sha256'].lower():
        raise AssertionError('P2F source specification hash changed')
    if len(specs['sources']) != 3:
        raise AssertionError('Source count mismatch')

    # Read complete source snapshots, preserving original rows and order.
    source_series = {}
    expected_cases = []
    receipts = {row['SourceId']:row for row in read_csv(raw/'source_receipts.csv')}
    reported_sources = {row['source']:row for row in summary['source_files']}
    for spec in specs['sources']:
        source_id, file_name = spec['id'], spec['filename']
        source_file = raw / file_name
        published = reported_sources[source_id]
        if sha(source_file).lower() != published['sha256'].lower():
            raise AssertionError(f'Source snapshot hash mismatch: {source_id}')
        if sha(source_file).lower() != receipts[source_id]['SHA256'].lower():
            raise AssertionError(f'Source receipt hash mismatch: {source_id}')
        lines = read_csv(source_file)
        if len(lines) != published['row_count']:
            raise AssertionError(f'Unexpected source row count: {source_id}')
        for column in spec['columns']:
            try:
                readings = [float(row[column]) for row in lines[:(len(lines)//N)*N]]
            except (ValueError, TypeError) as exc:
                raise AssertionError(f'Invalid input in {source_id}/{column}') from exc
            source_series[source_id, column] = readings
            for start in range(0, len(readings)-N+1, N):
                expected_cases.append((source_id, column, start))
    if len(expected_cases) != 142:
        raise AssertionError('Reconstructed source window count mismatch')

    counts = Counter()
    groups = defaultdict(lambda: {'cases':0,'direct':0,'p2b':0,'best':0})
    records = []
    for i, (source, column, start) in enumerate(expected_cases):
        row = cases[i]
        if (int(row['index']) != i or row['source'] != source
                or row['column'] != column or int(row['start']) != start
                or row['status'] != 'encoded' or int(row['missing_samples']) != 0):
            raise AssertionError(f'Case indexing/label/coverage mismatch at {i}')
        source_window = source_series[source, column][start:start+N]
        y = reference_y(source_window)
        if not np.isfinite(y).all():
            raise AssertionError('Nonfinite reference output')
        stream = p2f/'winner_streams'/f'{i:04d}.bin'
        blob = stream.read_bytes()
        mode = expected_mode(blob)
        if mode != row['best_mode']:
            raise AssertionError(f'Mode header not self-identifying: {i}: {mode}')
        if len(blob) != int(row['best_bytes']):
            raise AssertionError(f'Encoded size mismatch at {i}')
        if hashlib.sha256(blob).hexdigest().lower() != row['winner_sha256'].lower():
            raise AssertionError(f'Winner SHA mismatch at {i}')
        decoder = b_decode if blob[:4] == b'P2B1' else c_decode
        restored = np.asarray(decoder(blob), dtype=np.float64)
        if restored.shape != (N,) or not np.isfinite(restored).all():
            raise AssertionError(f'Invalid decoded output: {i}')
        err = norm_error(y, restored)
        if err > TOL:
            raise AssertionError(f'Independent reconstruction failed at {i}: {err}')
        if abs(err - float(row['best_rel_l2'])) > 1e-9:
            raise AssertionError(f'Windows-vs-WSL reconstruction disagreement at {i}: {err}, {row["best_rel_l2"]}')
        if len(blob) < 5:
            raise AssertionError('Stream has no magic header')
        damaged = bytearray(blob)
        damaged[-1] ^= 1
        try:
            decoder(damaged)
        except ValueError:
            pass
        else:
            raise AssertionError(f'CRC corruption undetected at {i}')
        if float(np.linalg.norm(y)) <= 1e-12:
            raise AssertionError('Zero output unexpectedly included')
        if str(row['zero_output']).lower() != 'false':
            raise AssertionError('Reported zero-output flag mismatch')
        direct, baseline, best = (int(row[key]) for key in ('direct_bytes','p2b_best_bytes','best_bytes'))
        if not (best <= baseline <= direct):
            raise AssertionError(f'Nonmonotonic best-mode accounting: {i}')
        counts[mode] += 1
        g = groups[source]
        g['cases'] += 1
        g['direct'] += direct
        g['p2b'] += baseline
        g['best'] += best
        records.append({'index':i,'source':source,'column':column,'start':start,
                        'header_mode':mode, 'bytes':best, 'independent_relative_l2_error':err,
                        'reported_relative_l2_error':float(row['best_rel_l2'])})
    if dict(counts) != summary['winner_counts']:
        raise AssertionError('Winner-mode histogram mismatch')
    for source, t in groups.items():
        old = summary['families_and_series'][source]
        expected = old['nonzero_only']
        if (t['cases'] != old['encoded'] or t['direct'] != expected['direct_bytes']
                or t['p2b'] != expected['p2b_best_bytes'] or t['best'] != expected['best_bytes']):
            raise AssertionError(f'Family totals mismatch: {source}')

    out.mkdir(parents=True, exist_ok=False)
    with (out/'p2g_cases.csv').open('x', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    result = {'status':'P2G_WSL_READONLY_INDEPENDENT_DECODE_AUDIT',
              'windows_checked':len(records),
              'windows_matching_reported_windows_results':len(records),
              'historical_evidence_sha256_checked':len(evidence),
              'corruption_checks_passed':len(records),
              'final_test_windows_evaluated':0,
              'any_original_measurements_encoded':False,
              'winner_format_self_identifying':True,
              'separate_format_tag_bytes_needed_for_single_stream':0,
              'aggregate_direct_bytes':sum(x['direct'] for x in groups.values()),
              'aggregate_p2b_bytes':sum(x['p2b'] for x in groups.values()),
              'aggregate_winner_bytes':sum(x['best'] for x in groups.values()),
              'max_independent_relative_l2_error':max(q['independent_relative_l2_error'] for q in records),
              'source_totals':dict(groups), 'mode_counts':dict(counts),
              'audit_script_sha256':sha(Path(__file__)),
              'audit_boundary':'Imports only frozen decoders. Independently reconstructs target from exact archived measurement CSV snapshots. Does not invoke encoders, download data, or read holdouts.',
              'scientific_limit':'Exploratory derived signals only. Format dispatch can use existing magic bytes; encoder mode selection time and generic sparse-Laplacian comparison still require prospective study. Not LRSC-specific proof.'}
    (out/'p2g_summary.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    print('\nPASS: P2G 142 cross-platform independently decoded outputs')
    print('Final holdout: NOT TOUCHED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        main(args.root.resolve(), args.out)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        sys.exit(1)
