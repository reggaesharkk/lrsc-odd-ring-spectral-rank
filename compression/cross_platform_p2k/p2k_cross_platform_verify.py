#!/usr/bin/env python3
"""P2K development-only, Windows/Ubuntu cross-platform fingerprint audit.

Reads only the P2J frozen engineering artifacts. Does not encode, fetch sources,
reconstruct private targets, or access either reserved final holdout.
Runs once on Windows (--stage windows) then once under WSL (--stage ubuntu).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path, PureWindowsPath
import platform
import struct
import sys

EXPECTED_STREAMS = 142
EXPECTED_EVIDENCE = 155
EXPECTED_BYTES = 12251
ROOT_SUBDIR = Path('results/lrsc_operator_output_v3')
WORK_SUBDIR = Path('future_work/lrsc_operator_output_v3/standalone_p2j')


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def windows_path_to_root(path_text: str, root: Path) -> Path:
    path = PureWindowsPath(path_text)
    if (not path.is_absolute() or path.drive.lower() != 'd:' or
        len(path.parts) < 3 or path.parts[1].lower() != '2111' or
        '..' in path.parts):
        raise ValueError('Manifest path outside frozen D:\\2111 workspace')
    return root.joinpath(*path.parts[2:])


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def verify_package(work: Path) -> None:
    records = (work/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
    if len(records) != 9:
        raise RuntimeError('P2J package source manifest not nine records')
    seen = set()
    for record in records:
        parts = record.split('  ', 1)
        if len(parts) != 2:
            raise RuntimeError('Malformed source manifest row')
        digest, name = parts
        if (len(digest) != 64 or not all(c in '0123456789abcdef' for c in digest)
            or not name or Path(name).name != name or name in seen):
            raise RuntimeError('Invalid source digest or file name')
        seen.add(name)
        if sha256(work/name) != digest:
            raise RuntimeError('P2J source SHA256 mismatch: ' + name)


def verify_original_manifest(root: Path, base: Path) -> int:
    rows = load_csv(base/'p2j_engineering/P2J_EVIDENCE_SHA256.csv')
    if len(rows) != EXPECTED_EVIDENCE:
        raise RuntimeError(f'Expected {EXPECTED_EVIDENCE} P2J manifest entries')
    seen: set[str] = set()
    for row in rows:
        canonical = str(PureWindowsPath(row['Path'])).lower()
        if canonical in seen:
            raise RuntimeError('Duplicated P2J evidence path')
        seen.add(canonical)
        local_path = windows_path_to_root(row['Path'], root)
        if not local_path.is_file() or sha256(local_path) != row['SHA256'].lower():
            raise RuntimeError('P2J source or result hash mismatch: '+str(local_path))
    return len(rows)


def read_summary(base: Path) -> dict:
    info = json.loads((base/'p2j_engineering/p2j_summary.json').read_text(encoding='utf-8-sig'))
    if (info.get('cases') != EXPECTED_STREAMS or
        info.get('replayed_bytes') != EXPECTED_BYTES or
        info.get('decoder_agreement') != EXPECTED_STREAMS or
        info.get('corruption_rejection') != EXPECTED_STREAMS or
        info.get('candidate_frozen') is not False or
        info.get('final_holdout_cases_evaluated') != 0 or
        info.get('mode_counts') != {'P2C:index':117,'P2B:dense_fp16_zlib':25}):
        raise RuntimeError('Original P2J summary contract mismatch')
    return info


def load_decoder(work: Path):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('frozen_p2j_decoder', work/'p2j_decoder.py')
    if spec is None or spec.loader is None:
        raise RuntimeError('Cannot load frozen decoder')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.decode


def verify_streams(base: Path, decoder) -> list[dict]:
    source = base/'p2j_engineering'
    cases = load_csv(source/'p2j_cases.csv')
    if len(cases) != EXPECTED_STREAMS:
        raise RuntimeError('Expected 142 case rows')
    recorded: list[dict] = []
    byte_total = 0
    mode_counts = {'P2C:index':0,'P2B:dense_fp16_zlib':0}
    for index, row in enumerate(cases):
        if int(row['index']) != index:
            raise RuntimeError('Nonconsecutive stream indices')
        mode = row['mode']
        if mode not in mode_counts:
            raise RuntimeError('Unsupported P2J selection in case CSV')
        source_file = source/'winner_streams'/f'{index:04d}.bin'
        blob = source_file.read_bytes()
        if len(blob) != int(row['encoded_bytes']):
            raise RuntimeError('Stream length mismatch')
        stream_sha = hashlib.sha256(blob).hexdigest()
        if stream_sha != row['stream_sha256'].lower():
            raise RuntimeError('Stream digest mismatch')
        expected_magic = b'L3C1' if mode == 'P2C:index' else b'P2B1'
        if blob[:4] != expected_magic:
            raise RuntimeError('Stream magic/selected mode mismatch')
        score = float(row['relative_l2'])
        if not math.isfinite(score) or score < 0 or score > 0.001:
            raise RuntimeError('Historical reported error outside contract')
        values = decoder(blob)
        if len(values) != 99 or not all(math.isfinite(v) for v in values):
            raise RuntimeError('Invalid decoded output')
        # Canonical bit representation across Windows and Linux.
        bits = struct.pack('<99d', *values)
        decoded_sha = hashlib.sha256(bits).hexdigest()
        # Same original decoder must reject a damaged CRC on both platforms.
        invalid = bytearray(blob)
        invalid[-1] ^= 1
        try:
            decoder(invalid)
        except ValueError:
            pass
        else:
            raise RuntimeError('Corruption accepted by P2J decoder')
        byte_total += len(blob)
        mode_counts[mode] += 1
        recorded.append({'index':index,'selected_mode':mode,
                         'stream_sha256':stream_sha,'decoded_fp64_sha256':decoded_sha})
    if byte_total != EXPECTED_BYTES or mode_counts != {'P2C:index':117,'P2B:dense_fp16_zlib':25}:
        raise RuntimeError('P2J totals or mode distribution mismatch')
    return recorded


def write_json(path: Path, obj: dict) -> None:
    with path.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(obj,f,sort_keys=True,indent=2)
        f.write('\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--stage',choices=('windows','ubuntu'),required=True)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    base = root/ROOT_SUBDIR
    work = root/WORK_SUBDIR
    out = base/'p2k_cross_platform'
    stage_dir = out/args.stage
    if stage_dir.exists():
        raise RuntimeError('P2K output already exists, refusing overwrite: '+str(stage_dir))
    if args.stage == 'windows' and sys.platform != 'win32':
        raise RuntimeError('Windows reference stage must execute under Windows')
    if args.stage == 'ubuntu' and not sys.platform.startswith('linux'):
        raise RuntimeError('Ubuntu stage must execute under Linux/WSL')
    prior = out/'windows/p2k_summary.json'
    if args.stage == 'ubuntu' and not prior.is_file():
        raise RuntimeError('Run the Windows reference stage first')
    verify_package(work)
    evidence_count = verify_original_manifest(root,base)
    read_summary(base)
    script_digest = sha256(Path(__file__))
    decoder = load_decoder(work)
    fingerprints = verify_streams(base,decoder)
    combined_digest = hashlib.sha256(('\n'.join(x['decoded_fp64_sha256'] for x in fingerprints)+'\n').encode()).hexdigest()
    summary = {
        'status':'P2K_DEVELOPMENT_CROSS_PLATFORM_DECODER_AUDIT',
        'stage':args.stage,
        'cases':len(fingerprints),
        'reverified_p2j_evidence':evidence_count,
        'total_serialized_bytes':EXPECTED_BYTES,
        'decoded_fp64_combined_sha256':combined_digest,
        'verifier_sha256':script_digest,
        'frozen_decoder_sha256':sha256(work/'p2j_decoder.py'),
        'python_version':platform.python_version(),
        'architecture':platform.machine(),
        'final_holdouts_evaluated':0,
        'candidate_frozen':False,
        'limit':'Historical decoded streams only; no re-evaluation of source-relative L2 on this stage.'
    }
    if args.stage == 'ubuntu':
        reference = json.loads(prior.read_text(encoding='utf-8'))
        reference_cases_path = out/'windows/p2k_fingerprints.csv'
        reference_cases = load_csv(reference_cases_path)
        if (reference['verifier_sha256'] != script_digest or
            reference['frozen_decoder_sha256'] != summary['frozen_decoder_sha256'] or
            reference['decoded_fp64_combined_sha256'] != combined_digest or
            len(reference_cases) != len(fingerprints)):
            raise RuntimeError('Windows/Linux source or aggregate decoded fingerprint mismatch')
        for ref, check in zip(reference_cases,fingerprints):
            if (ref['index'] != str(check['index']) or
                ref['stream_sha256'] != check['stream_sha256'] or
                ref['decoded_fp64_sha256'] != check['decoded_fp64_sha256']):
                raise RuntimeError('Cross-platform decoded-vector mismatch')
        summary['cross_platform_matching_fingerprints'] = len(fingerprints)
    stage_dir.mkdir(parents=True,exist_ok=False)
    with (stage_dir/'p2k_fingerprints.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['index','selected_mode','stream_sha256','decoded_fp64_sha256'])
        w.writeheader();w.writerows(fingerprints)
    write_json(stage_dir/'p2k_summary.json',summary)
    evidence_files = [stage_dir/'p2k_fingerprints.csv',stage_dir/'p2k_summary.json']
    with (stage_dir/'P2K_EVIDENCE_SHA256.txt').open('x',encoding='utf-8') as f:
        for file in evidence_files:
            f.write(sha256(file)+'  '+file.name+'\n')
    print('PASS: P2K',args.stage.upper(),'142/142 VALID DECODED STREAMS')
    print('Prior P2J manifest rechecked: 155/155')
    print('Serialized bytes: 12251')
    if args.stage == 'ubuntu':
        print('Cross-platform decoded FP64 fingerprints: 142/142 MATCH')
    print('Final holdouts: NOT ACCESSED')
    print('Candidate: NOT FROZEN')
    print('Evidence:',stage_dir)
    print('Combined SHA256:',combined_digest)


if __name__ == '__main__':
    main()
