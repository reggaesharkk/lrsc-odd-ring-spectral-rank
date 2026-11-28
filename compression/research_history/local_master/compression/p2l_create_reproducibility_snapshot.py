#!/usr/bin/env python3
"""P2L development reproducibility snapshot. Read-only with respect to historical work.

Run on Windows with --root D:\\2111. The script will validate existing P2J and P2K
artifacts before creating a new release-candidate *source snapshot*. This is NOT a
production codec release, not new blind evidence, and does not read either holdout.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path, PureWindowsPath
import struct
import sys
import zipfile

N = 142
EXPECTED_BYTES = 12251
EXPECTED_P2J_MANIFEST = 155
EXPECTED_SOURCES = 9
EXPECTED_FINGERPRINT = 'd69437ef604cc8d583f7a79ec1e7c6a591df2e4526312af0cda3ea14166ee8fb'


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(p: Path) -> str:
    return sha_bytes(p.read_bytes())


def csv_rows(p: Path) -> list[dict[str, str]]:
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def wpath(text: str, root: Path) -> Path:
    p = PureWindowsPath(text)
    if (not p.is_absolute() or p.drive.lower() != 'd:' or
            len(p.parts) < 3 or p.parts[1].lower() != '2111' or
            any(part == '..' for part in p.parts)):
        raise ValueError('Manifest path is outside D:\\2111: ' + text)
    return root.joinpath(*p.parts[2:])


def check_win_csv_manifest(p: Path, root: Path, count: int) -> None:
    rows = csv_rows(p)
    if len(rows) != count:
        raise ValueError(f'{p.name}: expected {count} entries, got {len(rows)}')
    seen = set()
    for row in rows:
        canonical = str(PureWindowsPath(row['Path'])).lower()
        if canonical in seen:
            raise ValueError('Duplicate evidence entry: ' + canonical)
        seen.add(canonical)
        actual_path = wpath(row['Path'], root)
        if not actual_path.is_file() or sha_file(actual_path) != row['SHA256'].lower():
            raise ValueError('Evidence mismatch: ' + str(actual_path))


def check_p2k_manifest(stage: Path) -> None:
    lines = (stage/'P2K_EVIDENCE_SHA256.txt').read_text(encoding='utf-8').splitlines()
    if len(lines) != 2:
        raise ValueError('Expected two P2K SHA256 entries: ' + str(stage))
    if [line.split('  ', 1)[-1] for line in lines] != ['p2k_fingerprints.csv', 'p2k_summary.json']:
        raise ValueError('Unexpected P2K SHA256 entries')
    for line in lines:
        digest, name = line.split('  ', 1)
        if sha_file(stage/name) != digest:
            raise ValueError('P2K hash mismatch: ' + str(stage/name))


def check_p2j_source_manifest(work: Path) -> list[Path]:
    lines = (work/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
    if len(lines) != EXPECTED_SOURCES:
        raise ValueError('P2J source manifest must contain 9 entries')
    sources = []
    seen = set()
    for line in lines:
        digest, name = line.split('  ', 1)
        if not name or Path(name).name != name or name in seen:
            raise ValueError('Invalid P2J source-manifest name: ' + name)
        seen.add(name)
        path = work/name
        if not path.is_file() or sha_file(path) != digest:
            raise ValueError('P2J package source modified or missing: ' + name)
        sources.append(path)
    return sources


def get_decoder(path: Path):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('p2l_locked_p2j_decoder', path)
    if spec is None or spec.loader is None:
        raise RuntimeError('Cannot load saved P2J decoder')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.decode


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    if sys.platform != 'win32':
        raise RuntimeError('P2L snapshot must be created on Windows for manifest path checks')
    root = args.root.resolve(strict=True)
    workbase = root/'future_work/lrsc_operator_output_v3'
    results = root/'results/lrsc_operator_output_v3'
    src = workbase/'standalone_p2j'
    prior = results/'p2j_engineering'
    p2h = results/'p2h_selector_profile'
    p2k = results/'p2k_cross_platform'
    stages = {x: p2k/x for x in ('windows', 'ubuntu')}
    destination = results/'p2l_reproducibility_snapshot'
    if destination.exists():
        raise FileExistsError('Existing P2L snapshot; refusing overwrite: '+str(destination))

    source_files = check_p2j_source_manifest(src)
    check_win_csv_manifest(prior/'P2J_EVIDENCE_SHA256.csv', root, EXPECTED_P2J_MANIFEST)

    report = json.loads((prior/'p2j_summary.json').read_text(encoding='utf-8-sig'))
    if (report['status'] != 'P2J_ENGINEERING_REPLAY_NOT_FINAL' or
            report['cases'] != N or report['replayed_bytes'] != EXPECTED_BYTES or
            report['decoder_agreement'] != N or report['corruption_rejection'] != N or
            report['candidate_frozen'] is not False or
            report['final_holdout_cases_evaluated'] != 0 or
            report['mode_counts'] != {'P2C:index': 117, 'P2B:dense_fp16_zlib':25}):
        raise ValueError('P2J report contract mismatch')
    if (sha_file(p2h/'p2h_summary.json') != report['p2h_summary_sha256'] or
            sha_file(p2h/'p2h_cases.csv') != report['p2h_cases_sha256']):
        raise ValueError('P2H source evidence hash changed')

    frozen = {}
    for entry in report['verified_frozen_encoder_sources']:
        path = wpath(entry['path'], root)
        if sha_file(path) != entry['sha256']:
            raise ValueError('Frozen encoder source changed: '+str(path))
        frozen[path.name] = path
    if set(frozen) != {'v3p2b_benchmark.py','v3p2b_decoder.py',
                       'p2c_benchmark.py','p2c_decoder.py'}:
        raise ValueError('Unexpected frozen encoder dependencies')

    verifier = workbase/'cross_platform_p2k/p2k_cross_platform_verify.py'
    for stage in stages.values():
        check_p2k_manifest(stage)
    summaries = {name: json.loads((stage/'p2k_summary.json').read_text(encoding='utf-8'))
                 for name, stage in stages.items()}
    for name, summary in summaries.items():
        if (summary['stage'] != name or summary['cases'] != N or
                summary['reverified_p2j_evidence'] != 155 or
                summary['total_serialized_bytes'] != EXPECTED_BYTES or
                summary['candidate_frozen'] is not False or
                summary['final_holdouts_evaluated'] != 0 or
                summary['decoded_fp64_combined_sha256'] != EXPECTED_FINGERPRINT or
                summary['verifier_sha256'] != sha_file(verifier) or
                summary['frozen_decoder_sha256'] != sha_file(src/'p2j_decoder.py')):
            raise ValueError('P2K summary contract failed: '+name)
    if summaries['ubuntu'].get('cross_platform_matching_fingerprints') != N:
        raise ValueError('Ubuntu P2K cross-platform matching count is not 142')
    win_csv = (stages['windows']/'p2k_fingerprints.csv').read_bytes()
    lin_csv = (stages['ubuntu']/'p2k_fingerprints.csv').read_bytes()
    if win_csv != lin_csv:
        raise ValueError('Windows/Linux P2K per-case CSVs differ')
    fingerprints = csv_rows(stages['windows']/'p2k_fingerprints.csv')
    cases = csv_rows(prior/'p2j_cases.csv')
    if len(fingerprints) != N or len(cases) != N:
        raise ValueError('Incorrect case count')
    digest = sha_bytes(('\n'.join(r['decoded_fp64_sha256'] for r in fingerprints)+'\n').encode())
    if digest != EXPECTED_FINGERPRINT:
        raise ValueError('Combined vector digest mismatch')

    decode = get_decoder(src/'p2j_decoder.py')
    total = 0
    count = {'P2C:index':0,'P2B:dense_fp16_zlib':0}
    files: dict[str, Path] = {}
    for original in source_files:
        files[f'p2j/{original.name}'] = original
    files['p2j/SHA256SUMS.txt'] = src/'SHA256SUMS.txt'
    for source in frozen.values():
        prefix = 'frozen_p2b' if source.name.startswith('v3p2b') else 'frozen_p2c'
        files[f'{prefix}/{source.name}'] = source
    files['audit/p2k_cross_platform_verify.py'] = verifier
    files['audit/p2l_create_reproducibility_snapshot.py'] = Path(__file__).resolve()
    files['evidence/p2j/P2J_EVIDENCE_SHA256.csv'] = prior/'P2J_EVIDENCE_SHA256.csv'
    for name in ('p2j_cases.csv','p2j_summary.json','p2j_console.txt','unit_tests_console.txt'):
        files['evidence/p2j/'+name] = prior/name
    for name in ('p2h_cases.csv','p2h_summary.json'):
        files['evidence/p2h/'+name] = p2h/name
    for name, stage in stages.items():
        for filename in ('P2K_EVIDENCE_SHA256.txt','p2k_fingerprints.csv','p2k_summary.json'):
            files[f'evidence/p2k/{name}/{filename}'] = stage/filename

    for i, (row, fp) in enumerate(zip(cases,fingerprints)):
        if int(row['index']) != i or int(fp['index']) != i:
            raise ValueError('Case index mismatch')
        if row['mode'] != fp['selected_mode']:
            raise ValueError('Case mode mismatch')
        mode = row['mode']
        if mode not in count:
            raise ValueError('Unexpected selected mode')
        original = prior/'winner_streams'/f'{i:04d}.bin'
        raw = original.read_bytes()
        if (len(raw) != int(row['encoded_bytes']) or
                sha_bytes(raw) != row['stream_sha256'] or
                sha_bytes(raw) != fp['stream_sha256']):
            raise ValueError('Winner byte/hashes mismatch: '+str(i))
        reported_error = float(row['relative_l2'])
        if not math.isfinite(reported_error) or not 0 <= reported_error <= 0.001:
            raise ValueError('Invalid old reconstruction error: '+str(i))
        decoded = decode(raw)
        if len(decoded) != 99 or not all(math.isfinite(v) for v in decoded):
            raise ValueError('Invalid reconstruction: '+str(i))
        actual_fp = sha_bytes(struct.pack('<99d', *decoded))
        if actual_fp != fp['decoded_fp64_sha256']:
            raise ValueError('Reconstructed vector differs: '+str(i))
        tampered = bytearray(raw)
        tampered[-1] ^= 1
        try:
            decode(tampered)
        except ValueError:
            pass
        else:
            raise ValueError('CRC mutation accepted: '+str(i))
        files[f'fixtures/winner_streams/{i:04d}.bin'] = original
        total += len(raw)
        count[mode] += 1
    if total != EXPECTED_BYTES or count != report['mode_counts']:
        raise ValueError('Replay bytes or mode counts diverged')

    # No historical paths are changed. Snapshot is created only AFTER all preflights.
    destination.mkdir(parents=True, exist_ok=False)
    zip_path = destination/'P2L_SOURCE_AND_VECTOR_SNAPSHOT.zip'
    manifest = {
        'status': 'P2L_SOURCE_AND_VECTOR_SNAPSHOT_NOT_PRODUCTION_RELEASE',
        'original_candidate_frozen': False,
        'new_prospective_holdout_evaluated': False,
        'scope': '142 previously explored operator outputs; no new blind claim',
        'encoder_uses_original_p2b_p2c_source_paths': True,
        'self_contained_encoder': False,
        'decoder_is_self_contained': True,
        'stored_binaries': N,
        'stored_serialized_bytes': total,
        'mode_counts': count,
        'cross_platform_decoded_sha256': EXPECTED_FINGERPRINT,
        'notes': 'Exact source and bitstream evidence snapshot. The encoder still requires frozen original workspace paths, archives and Python dependencies; do not claim production portability.',
        'files': {name:sha_file(path) for name,path in sorted(files.items())},
    }
    manifest_data = (json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode('utf-8')
    with zipfile.ZipFile(zip_path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,path in sorted(files.items()):
            z.write(path,arcname=name)
        z.writestr('P2L_MANIFEST.json',manifest_data)
    with zipfile.ZipFile(zip_path,'r') as z:
        if len(z.namelist()) != len(files)+1 or len(set(z.namelist())) != len(z.namelist()):
            raise ValueError('Incomplete archive')
        if z.testzip() is not None:
            raise ValueError('Damaged compressed archive')
        saved = json.loads(z.read('P2L_MANIFEST.json'))
        for name,expected_sha in saved['files'].items():
            if sha_bytes(z.read(name)) != expected_sha:
                raise ValueError('Archive round-trip SHA mismatch: '+name)
    result = {
        'status': 'P2L_REPRODUCIBILITY_SNAPSHOT_VERIFIED',
        'historical_evidence_files_verified': EXPECTED_P2J_MANIFEST,
        'source_files_in_bundle': len(source_files)+len(frozen)+2,
        'binary_streams_verified': N,
        'binary_bytes': total,
        'cross_platform_matching_fp64': N,
        'manifest_entries': len(files),
        'snapshot_zip': str(zip_path),
        'snapshot_sha256': sha_file(zip_path),
        'holdouts_evaluated': 0,
        'candidate_approved_for_production': False,
        'note': 'Read-only snapshot of previously explored evidence; does not establish LRSC-specific compression gains.',
    }
    (destination/'p2l_summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    (destination/'P2L_ARCHIVE_SHA256.txt').write_text(result['snapshot_sha256']+'  '+zip_path.name+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))
    print('\nP2L REPRODUCIBILITY SNAPSHOT VERIFIED')
    print('Final holdouts: NOT ACCESSED')
    print('Production candidate: NOT YET APPROVED')


if __name__ == '__main__':
    main()
