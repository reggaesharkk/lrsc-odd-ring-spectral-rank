"""P2S offline synthetic prospective-runner preflight: no network, no new observations.

Requires intact P2O/P2P/P2Q/P2R local archives, and *imports* the unchanged
P2M and P2Q implementation for integration. No changes to source or holdouts.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

HIST = Path('results/lrsc_operator_output_v3')
FUTURE = Path('future_work/lrsc_operator_output_v3')
EXPECT = {
    'p2o_manifest':'09d455d70458479db67a004d9046dc435f56fa130590a14248b03344db2797f6',
    'p2p_manifest':'34e470523988b05443dbbdeba620838984fa06adfcf78a38f35b6c3ae828cfb2',
    'p2o_lock':'90c1245c9b2f392ecc2a1fc828ec67c08aa55804696af5d67140b4a90e5ee2dd',
    'p2m_encoder':'35d6f038792f2aa0af655c90e5aebd30d48dac1204452d767e602f4861873aff',
    'p2r_summary':'3cdca407dcaaf86573cd0e09d705849105340a5226e4e21a58030509c0a8ba57',
    'p2r_acquisition':'3b4dec6c00bdc563f304305c671c7cec992e8b7cfab493732bc156743cfb7a22',
    'p2r_ingest':'352dd34b0a51a1dc52f0a3aa53136e47947a4b1a643656ea0e6c739c41ebd62e',
    'p2q_cases':'470d0e1e19b886a8a726e24a8deb853e07bb8f0ac2cec54b1819bd909a16beab',
}


def sha(p:Path)->str:
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def manifest(folder:Path,name:str,count:int,expected_digest=None):
    file=folder/name
    if not file.is_file() or expected_digest and sha(file)!=expected_digest:
        raise RuntimeError('Missing/changed evidence manifest: '+str(file))
    lines=file.read_text(encoding='utf-8-sig').splitlines()
    if len(lines)!=count:
        raise RuntimeError(f'Expected {count} manifest entries in {file}, found {len(lines)}')
    seen=set();base=folder.resolve()
    for line in lines:
        m=re.fullmatch(r'([a-fA-F0-9]{64})  ([^\r\n]+)',line)
        if not m:raise RuntimeError('Malformed manifest entry')
        expected,name=m.groups();name=name.replace('\\','/')
        p=Path(name)
        if p.is_absolute() or '..' in p.parts or ':' in name or name in seen:
            raise RuntimeError('Unsafe/duplicate manifest path: '+name)
        seen.add(name)
        resolved=(base/p).resolve()
        if not resolved.is_relative_to(base) or not resolved.is_file() or sha(resolved)!=expected.lower():
            raise RuntimeError('Manifest file changed or missing: '+str(resolved))
    return seen


def main():
    ap=argparse.ArgumentParser(description='P2S development-only synthetic integration gate')
    ap.add_argument('--root',required=True,type=Path)
    a=ap.parse_args()
    root=a.root.resolve();here=Path(__file__).resolve().parent
    manifest(here,'SHA256SUMS.txt',6)
    base=root/HIST
    p2o=base/'p2o_candidate_snapshot';p2p=base/'p2p_protocol_design'
    p2q=base/'p2q_comparator_development';p2r=base/'p2r_preacquisition'
    out=base/'p2s_synthetic_preflight'
    if out.exists():raise RuntimeError('Refusing overwrite: '+str(out))
    manifest(p2o,'P2O_SNAPSHOT_SHA256.txt',170,EXPECT['p2o_manifest'])
    manifest(p2p,'P2P_EVIDENCE_SHA256.txt',5,EXPECT['p2p_manifest'])
    manifest(p2q,'P2Q_EVIDENCE_SHA256.txt',675)
    manifest(p2r,'P2R_EVIDENCE_SHA256.txt',8)
    for path,digest in ((p2o/'P2O_CANDIDATE_SOURCE_LOCK.json',EXPECT['p2o_lock']),
                       (p2q/'p2q_cases.csv',EXPECT['p2q_cases']),
                       (p2r/'P2R_STAGE_SUMMARY.json',EXPECT['p2r_summary']),
                       (p2r/'P2R_ACQUISITION_SPEC.json',EXPECT['p2r_acquisition']),
                       (p2r/'p2r_ingest_transform.py',EXPECT['p2r_ingest'])):
        if sha(path)!=digest:raise RuntimeError('Locked source/report hash mismatch: '+str(path))
    p2r_summary=json.loads((p2r/'P2R_STAGE_SUMMARY.json').read_text(encoding='utf-8'))
    if (p2r_summary['status']!='P2R_PREACQUISITION_VALIDATED_NOT_FINAL_PREREGISTRATION'
        or p2r_summary['final_preregistration_frozen'] is not False
        or p2r_summary['prospective_source_observations_read'] is not False):
        raise RuntimeError('Unexpected P2R status')
    acq=json.loads((p2r/'P2R_ACQUISITION_SPEC.json').read_text(encoding='utf-8'))
    if (acq['total_target_slots']!=96 or len(acq['source_candidates'])!=3
        or acq['source_data_opened_or_downloaded'] is not False
        or any(x['archive_content_sha256']!='UNKNOWN_UNTIL_FIRST_ACQUISITION' for x in acq['source_candidates'])):
        raise RuntimeError('Invalid prospective preacquisition contract')
    frozen=p2o/'frozen_p2m_package'
    if sha(frozen/'lrsc_p2m'/'encoder.py')!=EXPECT['p2m_encoder']:
        raise RuntimeError('P2M candidate changed')
    qsource=root/FUTURE/'comparator_p2q'
    manifest(qsource,'SHA256SUMS.txt',10)
    for rel,digest in p2r_summary['p2q_source_lock'].items():
        if sha(qsource/rel)!=digest:raise RuntimeError('P2Q comparator source changed: '+rel)
    # Unit test in a clean interpreter, with no UCI or holdout access.
    test=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(here/'tests'),'-p','test_p2s.py','-v'],
                        cwd=str(here),capture_output=True,text=True,env={**os.environ,'PYTHONPATH':str(here)})
    test_log=test.stdout+test.stderr
    if test.returncode or not re.search(r'(?m)^Ran 12 tests? in ',test_log) or not re.search(r'(?m)^OK\s*$',test_log):
        raise RuntimeError('P2S fixture unit tests failed:\n'+test_log)
    # Source imports happen only after checking the frozen sources.
    sys.path.insert(0,str(qsource));sys.path.insert(0,str(frozen));sys.path.insert(0,str(p2r))
    from lrsc_p2m.encoder import Encoder
    from lrsc_p2m.decoder import decode as portable_decode
    from p2q.run_p2q import choose
    from p2q.decoder import decode as compare_decode
    from p2q.experiment import stable_error
    from p2q.zstd_backend import implementation as zstd_impl
    from p2r_ingest_transform import extract_csv_bytes,read_column,fixed_slots,make_target
    from p2s_synthetic_runner import run_synthetic
    import numpy as np
    summary,rows,streams=run_synthetic(
        Encoder,portable_decode,choose,compare_decode,stable_error,
        extract_csv_bytes,read_column,fixed_slots,make_target)
    if len(rows)!=672 or len(streams)!=672:raise RuntimeError('Incomplete synthetic runner')
    summary.update({
        'p2o_manifest_reverified':170,'p2p_manifest_reverified':5,
        'p2q_manifest_reverified':675,'p2r_manifest_reverified':8,
        'unit_tests_passed':12,'python_version':sys.version.split()[0],
        'numpy_version':np.__version__,'platform':platform.platform(),
        'zstd_backend':zstd_impl(),
        'frozen_encoder_sha256':EXPECT['p2m_encoder'],
        'locked_comparator_sha256':p2r_summary['p2q_source_lock'],
        'locked_ingest_sha256':EXPECT['p2r_ingest'],
        'next_step':'Finalize verified acquisition endpoints, fixed runner hash and source acquisition log before first prospective observation.'
    })
    source_checks={
        'status':'P2S_OFFLINE_SOURCE_INTEGRATION_CHECK',
        'p2o_manifest_sha256':sha(p2o/'P2O_SNAPSHOT_SHA256.txt'),
        'p2p_manifest_sha256':sha(p2p/'P2P_EVIDENCE_SHA256.txt'),
        'p2q_manifest_sha256':sha(p2q/'P2Q_EVIDENCE_SHA256.txt'),
        'p2r_manifest_sha256':sha(p2r/'P2R_EVIDENCE_SHA256.txt'),
        'p2r_acquisition_spec_sha256':EXPECT['p2r_acquisition'],
        'p2r_ingest_source_sha256':EXPECT['p2r_ingest'],
        'candidate_encoder_sha256':EXPECT['p2m_encoder'],
        'comparator_source_sha256':p2r_summary['p2q_source_lock'],
        'synthetic_runner_sha256':sha(here/'p2s_synthetic_runner.py'),
        'stage_script_sha256':sha(here/'p2s_stage.py'),
    }
    out.mkdir(parents=True,exist_ok=False)
    stream_dir=out/'synthetic_streams'
    for name,data in sorted(streams.items()):
        dest=stream_dir/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
    with (out/'p2s_synthetic_cases.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    (out/'p2s_synthetic_summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    (out/'P2S_TESTS_CONSOLE.txt').write_text(test_log,encoding='utf-8')
    (out/'P2S_SOURCE_CHECKS.json').write_text(json.dumps(source_checks,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    files=sorted((x for x in out.rglob('*') if x.is_file()),key=lambda p:p.relative_to(out).as_posix())
    if len(files)!=676:raise RuntimeError('P2S evidence file count not 676')
    (out/'P2S_EVIDENCE_SHA256.txt').write_text(''.join(
        f'{sha(p)}  {p.relative_to(out).as_posix()}\n' for p in files),encoding='utf-8')
    manifest(out,'P2S_EVIDENCE_SHA256.txt',676)
    print(json.dumps({'status':summary['status'],'synthetic_slots':96,
                      'methods':7,'synthetic_streams':672,'tests':12,
                      'corruption_rejections':summary['corruption_rejections'],
                      'evidence_hashes':'676/676','zstd':summary['zstd_backend'],
                      'prospective_data_downloaded':False,
                      'reserved_final_holdouts_accessed':False,
                      'final_preregistration_frozen':False},indent=2),flush=True)
    print('PASS: P2S SYNTHETIC RUNNER INTEGRATION 96/96, STREAMS 672/672',flush=True)
    print('P2S EVIDENCE: 676/676; PROSPECTIVE OBSERVATIONS: NOT ACCESSED',flush=True)
    print('FINAL PREREGISTRATION: NOT FROZEN; RESULTS:',out,flush=True)

if __name__=='__main__':main()
