#!/usr/bin/env python3
"""P2N: read-only evidence and release-readiness preflight for P2M.

Reuses ONLY earlier development evidence. Never executes codecs, loads source
measurement datasets, or touches reserved holdout files.
"""
from __future__ import annotations
import argparse
import collections
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys

BASE = Path('results/lrsc_operator_output_v3')
WORK = Path('future_work/lrsc_operator_output_v3/portable_p2m')
OUT_NAME = 'p2n_rc_preflight'
HEX = re.compile(r'^[a-fA-F0-9]{64}$')


def digest(p: Path) -> str:
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise RuntimeError(msg)


def json_read(p: Path):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def hash_match(p: Path, sha: str) -> None:
    require(HEX.fullmatch(sha) is not None, f'Bad digest for {p}')
    require(p.is_file(), f'Missing required evidence: {p}')
    require(digest(p).lower()==sha.lower(), f'SHA256 mismatch: {p}')


def checked_package(pkg: Path) -> int:
    entries={}
    for line in (pkg/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        require(len(line)>66 and line[64:66]=='  ', 'Malformed P2M package hash line')
        sha, rel=line[:64],line[66:]
        path=Path(rel)
        require(HEX.fullmatch(sha) is not None and not path.is_absolute()
                and '..' not in path.parts and '\\' not in rel and rel not in entries,
                'Invalid/duplicate P2M package entry')
        entries[rel]=sha
    require(len(entries)==160, f'Expected 160 P2M package entries, got {len(entries)}')
    for rel,sha in entries.items():
        hash_match(pkg/rel,sha)
    return len(entries)


def checked_windows(win: Path) -> int:
    with (win/'P2M_EVIDENCE_SHA256.csv').open('r',encoding='utf-8-sig',newline='') as f:
        entries=list(csv.DictReader(f))
    require(len(entries)==153, f'Expected 153 Windows records, got {len(entries)}')
    seen=set()
    for e in entries:
        path=Path(e['Path'])
        require(str(path).lower() not in seen, 'Duplicate Windows manifest path')
        seen.add(str(path).lower())
        hash_match(path,e['SHA256'])
    return len(entries)


def checked_ubuntu(ub: Path) -> int:
    entries={}
    for line in (ub/'P2M_UBUNTU_EVIDENCE_SHA256.txt').read_text(encoding='utf-8').splitlines():
        require('  ' in line, 'Malformed Ubuntu sha256sum entry')
        sha, rel=line.split('  ', 1)
        path=Path(rel)
        require(HEX.fullmatch(sha) is not None and not path.is_absolute()
                and '..' not in path.parts and '\\' not in rel and rel not in entries,
                'Unsafe or repeated Ubuntu evidence entry')
        entries[rel]=sha
    require(len(entries)==146, f'Expected 146 Ubuntu records, got {len(entries)}')
    for rel,sha in entries.items():
        hash_match(ub/rel,sha)
    require(sum(name.startswith('winner_streams/') for name in entries)==142,
            'Ubuntu manifest does not list 142 winner streams')
    return len(entries)


def verify(root: Path):
    pkg=root/WORK
    win=root/BASE/'p2m_portable'
    ub=root/BASE/'p2m_portable_ubuntu'
    out=root/BASE/OUT_NAME
    require(not out.exists(), 'P2N output already exists; refusing overwrite')
    require(pkg.is_dir() and win.is_dir() and ub.is_dir(), 'Missing P2M work/results folders')
    package_files=checked_package(pkg)
    win_entries=checked_windows(win)
    ub_entries=checked_ubuntu(ub)
    require((win/'p2m_cases.csv').read_bytes()==(ub/'p2m_cases.csv').read_bytes(),
            'Windows and Ubuntu case CSVs differ')
    with (win/'p2m_cases.csv').open('r',encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    require(len(rows)==142 and set(int(r['index']) for r in rows)==set(range(142)),
            'Unexpected case count or index')
    contract=json_read(pkg/'CONTRACT.json')
    sw=json_read(win/'p2m_summary.json')
    su=json_read(ub/'p2m_summary.json')
    must_same=('status','cases','exact_encoded_byte_matches',
               'decoded_fp64_fingerprint_matches','corruption_rejections',
               'encoded_bytes','mode_counts','max_stable_relative_l2',
               'tolerance','p2l_snapshot_sha256','encoder_source_sha256',
               'decoder_source_sha256','metric_source_sha256',
               'candidate_frozen','final_holdouts_evaluated')
    for key in must_same:
        require(sw.get(key)==su.get(key), f'Windows–Ubuntu summary mismatch: {key}')
    require(sw['cases']==142 and sw['exact_encoded_byte_matches']==142
            and sw['decoded_fp64_fingerprint_matches']==142
            and sw['corruption_rejections']==142 and sw['encoded_bytes']==12251,
            'P2M summary gate mismatch')
    require(sw['tolerance']==0.001 and not sw['candidate_frozen']
            and sw['final_holdouts_evaluated']==0,
            'P2M scope mismatch')
    require(contract['contract']=='LRSC_OPERATOR_OUTPUT_V3_P2M_PORTABLE_DEVELOPMENT_V1'
            and contract['production_approved'] is False
            and contract['historical_filesystem_paths_during_encoding'] is False
            and contract['historical_imports_during_encoding'] is False,
            'Unexpected P2M contract')
    require(digest(pkg/'lrsc_p2m/encoder.py')==sw['encoder_source_sha256']
            and digest(pkg/'lrsc_p2m/decoder.py')==sw['decoder_source_sha256']
            and digest(pkg/'lrsc_p2m/metric.py')==sw['metric_source_sha256'],
            'Portable source digest does not match evidence')
    total=0
    modes=collections.Counter()
    maxerr=0.0
    for r in rows:
        idx=int(r['index'])
        length=int(r['encoded_bytes'])
        error=float(r['relative_l2'])
        require(0<=error<=0.001 and math.isfinite(error), f'Bad error for case {idx}')
        require(r['byte_exact_p2j'].lower()=='true' and r['fp64_fingerprint_match'].lower()=='true',
                f'Case {idx} failed replay flag')
        for directory in (win, ub):
            p=directory/'winner_streams'/f'{idx:04d}.bin'
            require(p.is_file() and p.stat().st_size==length, f'Stream size mismatch: {p}')
            hash_match(p,r['stream_sha256'])
        total+=length
        modes[r['mode']]+=1
        maxerr=max(maxerr,error)
    require(total==12251 and dict(modes)=={'P2C:index':117,'P2B:dense_fp16_zlib':25},
            'Aggregate bytes or modes mismatch')
    require(maxerr==sw['max_stable_relative_l2'], 'Case max error mismatch')
    risks=[
        'This is a development-data replay, not a new prospective or blind evaluation.',
        'The codec targets exactly 99 finite FP64 samples of a derived periodic-Laplacian output, not the source measurements or arbitrary files.',
        'L3C1 and P2B1 version 1 are the only supported binary formats; compatibility beyond these versions is not promised.',
        'CRC32 detects accidental corruption but does not provide authentication or protect against intentional forgery.',
        'The CLI requires NumPy even to read/write .npy for decode, although importing the decoder itself uses only the standard library.',
        'The CLI loads the .npy input before validating its shape; a future untrusted-input release should enforce bounded input-file sizes and resource limits.',
        'Platform and dependency support ranges, installer/wheel metadata, and independent adversarial/fuzz review are not yet completed.',
        'A prospective generic sparsity-matched comparison is still needed; no LRSC-specific superiority is established.',
        'Both reserved final holdouts must remain unopened until the candidate and evaluation protocol are frozen.'
    ]
    report={
        'status':'P2N_RELEASE_READINESS_PREFLIGHT_VERIFIED_NOT_FROZEN',
        'scope':'Read-only historical P2M Windows/Ubuntu evidence and portable package inspection',
        'package_hashes_checked':package_files,
        'windows_evidence_hashes_checked':win_entries,
        'ubuntu_evidence_hashes_checked':ub_entries,
        'win_ubuntu_case_csv_byte_equal':True,
        'win_ubuntu_encoded_streams_byte_equal':True,
        'stream_pairs':142,
        'windows_ubuntu_encoded_bytes':total,
        'mode_counts':dict(sorted(modes.items())),
        'max_recorded_relative_l2':maxerr,
        'tolerance':0.001,
        'source_sha256':{
            'encoder':sw['encoder_source_sha256'],
            'decoder':sw['decoder_source_sha256'],
            'metric':sw['metric_source_sha256'],
            'contract':digest(pkg/'CONTRACT.json'),
        },
        'new_holdouts_evaluated':0,
        'candidate_source_frozen':False,
        'production_approved':False,
        'readiness_gaps':risks,
    }
    return report,out


def write_report(report, out):
    out.mkdir(parents=False,exist_ok=False)
    (out/'P2N_PREFLIGHT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    text='''# P2N: Portable codec release-readiness preflight\n\n'''
    text+='**Status: evidence verified; candidate NOT frozen; production NOT approved.**\n\n'
    text+='This checks existing P2M Windows/Ubuntu evidence without encoding new data, changing historical sources or opening holdouts.\n\n'
    text+='## Verified\n\n'
    for label,key in [('Package source/fixture hashes','package_hashes_checked'),('Windows evidence hashes','windows_evidence_hashes_checked'),('Ubuntu evidence hashes','ubuntu_evidence_hashes_checked')]:
        text+=f'- {label}: **{report[key]}**\n'
    text+='- Exact Windows/Ubuntu case CSV match and saved stream hashes: **142/142**\n'
    text+='- Complete serialized bytes: **12,251**; 117 index, 25 dense\n'
    text+='- Maximum recorded relative L2: **%.16g**, below 0.001\n' % report['max_recorded_relative_l2']
    text+='\n## Release-readiness gaps\n\n'
    for n, risk in enumerate(report['readiness_gaps'],1):
        text+=f'{n}. {risk}\n'
    text+='\n## Research decision\n\nPreserve P2M and its sources exactly. Proceed with a separately versioned release-candidate package specification and prospective benchmark plan. No independent compression superiority is established and no final holdout may be accessed in this preflight.\n'
    (out/'P2N_REVIEW.md').write_text(text,encoding='utf-8')
    names=['P2N_PREFLIGHT.json','P2N_REVIEW.md']
    (out/'P2N_EVIDENCE_SHA256.txt').write_text(''.join(f'{digest(out/name)}  {name}\n' for name in names),encoding='utf-8')
    for name in names:
        require(digest(out/name) in (out/'P2N_EVIDENCE_SHA256.txt').read_text(), 'P2N output digest mismatch')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,required=True,help='Local D:/2111 root')
    args=ap.parse_args()
    report,out=verify(args.root)
    write_report(report,out)
    print('P2N RELEASE-READINESS PREFLIGHT VERIFIED')
    print('P2M package hashes: 160/160')
    print('Windows hashes: 153/153; Ubuntu hashes: 146/146')
    print('Windows–Ubuntu CSV and encoded streams: 142/142 byte-identical')
    print('Encoded bytes: 12251; relative-L2 max:',report['max_recorded_relative_l2'])
    print('Candidate source: NOT FROZEN; production: NOT APPROVED')
    print('Final holdouts: NOT ACCESSED BY THIS SCRIPT')
    print('Evidence:',out)

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('P2N PREFLIGHT FAILED:',exc,file=sys.stderr)
        raise SystemExit(1)
