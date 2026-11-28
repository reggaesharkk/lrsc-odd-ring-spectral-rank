#!/usr/bin/env python3
"""LRSC V3 P2O: create a candidate SOURCE snapshot from verified P2N/P2M.

No new encoding, no source-measurement access, no holdout access, no alteration
of original P2M or P2N files. A source snapshot is not production approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

BASE = Path('results/lrsc_operator_output_v3')
PKG = Path('future_work/lrsc_operator_output_v3/portable_p2m')
OUTPUT = BASE / 'p2o_candidate_snapshot'
HEX = re.compile(r'^[0-9a-fA-F]{64}$')


def need(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def get_json(path: Path):
    need(path.is_file(), f'Missing required file: {path}')
    return json.loads(path.read_text(encoding='utf-8-sig'))


def verify_hash_file(directory: Path, manifest_name: str, count: int):
    manifest = directory / manifest_name
    need(manifest.is_file(), f'Missing manifest: {manifest}')
    result = {}
    for raw in manifest.read_text(encoding='utf-8-sig').splitlines():
        need(len(raw) > 66 and raw[64:66] == '  ', f'Bad manifest row: {raw!r}')
        digest, relative = raw[:64], raw[66:]
        p = Path(relative)
        need(HEX.fullmatch(digest) and relative and not p.is_absolute()
             and '..' not in p.parts and '\\' not in relative and relative not in result,
             'Invalid or repeated manifest entry')
        full = directory / p
        need(full.is_file() and not full.is_symlink(), f'Missing or symlink: {full}')
        need(sha256(full) == digest.lower(), f'SHA256 mismatch: {full}')
        result[relative] = digest.lower()
    need(len(result) == count, f'Expected {count} manifest entries, found {len(result)}')
    return result


def copy_checked(src: Path, dst: Path, expected_hash: str) -> None:
    need(src.is_file() and not src.is_symlink(), f'Invalid source file: {src}')
    need(sha256(src) == expected_hash, f'Source changed: {src}')
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    need(sha256(dst) == expected_hash, f'Copy mismatch: {dst}')


def freeze(root: Path, script: Path, protocol: Path):
    root = root.resolve()
    original = root / PKG
    preflight = root / BASE / 'p2n_rc_preflight'
    windows = root / BASE / 'p2m_portable'
    ubuntu = root / BASE / 'p2m_portable_ubuntu'
    dest = root / OUTPUT
    need(not dest.exists(), 'P2O output already exists; refusing overwrite')
    need(original.is_dir() and preflight.is_dir() and windows.is_dir()
         and ubuntu.is_dir(), 'Missing required P2M/P2N directories')

    sources = verify_hash_file(original, 'SHA256SUMS.txt', 160)
    p2n_evidence = verify_hash_file(preflight, 'P2N_EVIDENCE_SHA256.txt', 2)
    need(set(p2n_evidence) == {'P2N_PREFLIGHT.json','P2N_REVIEW.md'},
         'Unexpected P2N evidence files')
    p2n = get_json(preflight / 'P2N_PREFLIGHT.json')
    contract = get_json(original / 'CONTRACT.json')
    win = get_json(windows / 'p2m_summary.json')
    lin = get_json(ubuntu / 'p2m_summary.json')

    need(p2n.get('status') == 'P2N_RELEASE_READINESS_PREFLIGHT_VERIFIED_NOT_FROZEN',
         'P2N did not report a successful preflight')
    need(all(p2n.get(k) == n for k,n in (
        ('package_hashes_checked',160),
        ('windows_evidence_hashes_checked',153),
        ('ubuntu_evidence_hashes_checked',146),
        ('stream_pairs',142),
        ('windows_ubuntu_encoded_bytes',12251),
        ('new_holdouts_evaluated',0))), 'P2N gate count mismatch')
    need(p2n.get('win_ubuntu_case_csv_byte_equal') is True and
         p2n.get('win_ubuntu_encoded_streams_byte_equal') is True and
         p2n.get('candidate_source_frozen') is False and
         p2n.get('production_approved') is False, 'P2N status mismatch')
    need(contract.get('contract') ==
         'LRSC_OPERATOR_OUTPUT_V3_P2M_PORTABLE_DEVELOPMENT_V1' and
         contract.get('production_approved') is False and
         contract.get('historical_imports_during_encoding') is False and
         contract.get('historical_filesystem_paths_during_encoding') is False,
         'Portable contract mismatch')

    keys = ('status','cases','exact_encoded_byte_matches',
            'decoded_fp64_fingerprint_matches','corruption_rejections',
            'encoded_bytes','mode_counts','tolerance','encoder_source_sha256',
            'decoder_source_sha256','metric_source_sha256',
            'final_holdouts_evaluated','candidate_frozen')
    need(all(win.get(k) == lin.get(k) for k in keys),
         'P2M summaries differ between platforms')
    need(win.get('cases')==142 and win.get('encoded_bytes')==12251 and
         win.get('exact_encoded_byte_matches')==142 and
         win.get('decoded_fp64_fingerprint_matches')==142 and
         win.get('corruption_rejections')==142 and
         win.get('final_holdouts_evaluated')==0 and
         win.get('candidate_frozen') is False, 'P2M scope mismatch')
    need(win.get('mode_counts') == {'P2C:index':117,
                                  'P2B:dense_fp16_zlib':25}, 'Mode mismatch')
    need((windows/'p2m_cases.csv').read_bytes() ==
         (ubuntu/'p2m_cases.csv').read_bytes(), 'Windows/Ubuntu rows changed')
    check_src = {'encoder':'lrsc_p2m/encoder.py',
                 'decoder':'lrsc_p2m/decoder.py',
                 'metric':'lrsc_p2m/metric.py'}
    for label,relative in check_src.items():
        need(sources[relative] == win[f'{label}_source_sha256'] ==
             p2n['source_sha256'][label], f'{label} source differs from evidence')
    need(sha256(original/'CONTRACT.json') == p2n['source_sha256']['contract'],
         'Contract hash mismatch')

    # No files are created until all preflight checks above succeed.
    dest.mkdir(parents=True, exist_ok=False)
    package_dir = dest/'frozen_p2m_package'
    for relative,expected in sorted(sources.items()):
        copy_checked(original/relative, package_dir/relative, expected)
    copy_checked(original/'SHA256SUMS.txt',package_dir/'SHA256SUMS.txt',
                 sha256(original/'SHA256SUMS.txt'))

    evidence_files = {
        'P2N_PREFLIGHT.json':preflight/'P2N_PREFLIGHT.json',
        'P2N_REVIEW.md':preflight/'P2N_REVIEW.md',
        'P2N_EVIDENCE_SHA256.txt':preflight/'P2N_EVIDENCE_SHA256.txt',
        'P2M_WINDOWS_SUMMARY.json':windows/'p2m_summary.json',
        'P2M_UBUNTU_SUMMARY.json':ubuntu/'p2m_summary.json',
    }
    for name,src in evidence_files.items():
        copy_checked(src,dest/'evidence'/name,sha256(src))

    copy_checked(script,dest/'tooling'/'p2o_freeze.py',sha256(script))
    copy_checked(protocol,dest/'P2O_PROSPECTIVE_PROTOCOL_DRAFT.md',sha256(protocol))

    lock = {
        'status':'P2O_CANDIDATE_SOURCE_SNAPSHOT_FROZEN_NOT_PRODUCTION',
        'scope':'Source and archived development fixtures only',
        'input':'99 finite float64 operator-output samples',
        'tolerance_relative_l2':0.001,
        'source_package_contract':contract['contract'],
        'source_manifest_sha256':sha256(original/'SHA256SUMS.txt'),
        'p2n_preflight_sha256':sha256(preflight/'P2N_PREFLIGHT.json'),
        'p2n_review_sha256':sha256(preflight/'P2N_REVIEW.md'),
        'frozen_source_sha256':{
            label:sources[relative] for label,relative in check_src.items()},
        'reference_format_signatures':['L3C1 v1 mode0','P2B1 v1'],
        'selection':'smallest complete valid bytes; dense wins tie',
        'development_windows_replayed':142,
        'development_serialized_bytes':12251,
        'frozen_package_files':len(sources)+1,
        'prospective_protocol_finalized':False,
        'future_source_manifest_lock_required':True,
        'candidate_approved_for_production':False,
        'final_holdouts_accessed_in_this_step':False,
        'lrsc_specific_superiority_established':False,
    }
    (dest/'P2O_CANDIDATE_SOURCE_LOCK.json').write_text(
        json.dumps(lock,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    summary = {
        'status':'P2O_SOURCE_SNAPSHOT_CREATED',
        'package_entries':len(sources)+1,
        'p2n_evidence_entries':len(p2n_evidence),
        'p2n_status_verified':True,
        'development_streams':142,
        'development_encoded_bytes':12251,
        'source_code_frozen_for_research':True,
        'production_approved':False,
        'prospective_data_sources_frozen':False,
        'final_holdouts_evaluated_by_p2o':0,
        'source_lock_sha256':sha256(dest/'P2O_CANDIDATE_SOURCE_LOCK.json'),
    }
    (dest/'P2O_SUMMARY.json').write_text(
        json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')

    # External SHA256 manifest, deliberately excludes itself.
    target_manifest=dest/'P2O_SNAPSHOT_SHA256.txt'
    files=sorted(p for p in dest.rglob('*') if p.is_file() and p!=target_manifest)
    target_manifest.write_text(''.join(
        f'{sha256(p)}  {p.relative_to(dest).as_posix()}\n' for p in files),
        encoding='utf-8')
    frozen=verify_hash_file(dest,target_manifest.name,len(files))
    need(len(frozen)==len(files), 'Final snapshot manifest incomplete')
    print('P2O CANDIDATE SOURCE SNAPSHOT VERIFIED')
    print(f'Frozen P2M package files: {len(sources)+1}')
    print(f'New snapshot evidence hashes: {len(files)}/{len(files)}')
    print('P2N source/evidence gate: PASS')
    print('Development reference streams: 142; serialized bytes: 12251')
    print('Prospective data protocol: DRAFT ONLY; data sources not frozen')
    print('Production release: NOT APPROVED')
    print('Reserved final holdouts: NOT ACCESSED')
    print('Output:',dest)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',required=True,type=Path,
                    help='Path to D:/2111 (Windows) or /mnt/d/2111 (WSL)')
    args=ap.parse_args()
    source=Path(__file__).resolve()
    protocol=source.with_name('P2O_PROSPECTIVE_PROTOCOL_DRAFT.md')
    need(protocol.is_file(),f'Missing protocol draft: {protocol}')
    freeze(args.root,source,protocol)

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('P2O FREEZE FAILED:',exc,file=sys.stderr)
        raise SystemExit(1)
