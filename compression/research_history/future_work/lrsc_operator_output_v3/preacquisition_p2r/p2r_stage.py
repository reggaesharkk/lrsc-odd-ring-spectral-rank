"""Read-only P2O/P2P/P2Q provenance plus synthetic P2R ingestion gate.

No network library imports; no source measurements or holdout paths accessed.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

HIST = Path('results/lrsc_operator_output_v3')
DEV = Path('future_work/lrsc_operator_output_v3/comparator_p2q')
EXPECTED = {
 'p2o_manifest': '09d455d70458479db67a004d9046dc435f56fa130590a14248b03344db2797f6',
 'p2p_manifest': '34e470523988b05443dbbdeba620838984fa06adfcf78a38f35b6c3ae828cfb2',
 'p2o_lock': '90c1245c9b2f392ecc2a1fc828ec67c08aa55804696af5d67140b4a90e5ee2dd',
 'p2q_cases': '470d0e1e19b886a8a726e24a8deb853e07bb8f0ac2cec54b1819bd909a16beab',
 'p2q_summary': '12c2b461516051c0431eb76dd5be75ba04f5e1e443bfec1e5c7234e075f2c8f5',
 'p2q_tests': '4b5bb9a047ef1ca59e041d41d8a34f74a9bd88bdcb8ecdd9e9570e0e84e294c6',
 'p2m_encoder': '35d6f038792f2aa0af655c90e5aebd30d48dac1204452d767e602f4861873aff',
}

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for part in iter(lambda:f.read(1024*1024),b''):
            h.update(part)
    return h.hexdigest()


def verify_manifest(root, manifest, expected_count, exact_sha=None):
    if not manifest.is_file(): raise RuntimeError(f'Missing manifest {manifest}')
    if exact_sha and sha(manifest) != exact_sha: raise RuntimeError(f'Manifest digest mismatch {manifest}')
    rows = manifest.read_text(encoding='utf-8-sig').splitlines()
    if len(rows)!=expected_count:
        raise RuntimeError(f'Expected {expected_count} manifest rows, got {len(rows)}')
    seen=set(); root=root.resolve()
    for row in rows:
        match=re.fullmatch(r'([a-fA-F0-9]{64})  ([^\r\n]+)',row)
        if match is None: raise RuntimeError('Invalid manifest line')
        digest,name=match.groups()
        norm=name.replace('\\','/')
        path=Path(norm)
        if path.is_absolute() or '..' in path.parts or ':' in norm or norm in seen:
            raise RuntimeError('Unsafe/duplicate path in manifest')
        seen.add(norm)
        target=(root/path).resolve()
        if not target.is_relative_to(root) or not target.is_file() or sha(target)!=digest.lower():
            raise RuntimeError(f'Missing or mismatched file: {norm}')
    return seen


def case_reconcile(csv_path, summary_path, manifest_paths):
    report=json.loads(summary_path.read_text(encoding='utf-8-sig'))
    if report['status']!='P2Q_COMPARATORS_DEVELOPMENT_ONLY_NOT_FINAL_PREREGISTRATION':
        raise RuntimeError('Unexpected P2Q research status')
    for k,value in [('historical_development_cases',96),('binary_streams_saved',672),('unit_tests_passed',30),('corruption_rejections',672),('final_holdouts_evaluated',0),('p2o_manifest_verified',170),('p2p_manifest_verified',5)]:
        if report[k]!=value: raise RuntimeError(f'P2Q report {k} mismatch')
    names=set(); counts={}; total_by={}; max_by={}
    with csv_path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        for row in reader:
            name=row['method']; idx=int(row['index'])
            if not (0<=idx<96): raise RuntimeError('Unexpected P2Q case index')
            key=(name,idx)
            if key in names: raise RuntimeError('Duplicate method/index case')
            names.add(key)
            path=f'winner_streams/{name}/{idx:03d}.bin'
            if path not in manifest_paths: raise RuntimeError(f'Absent P2Q stream {path}')
            byt=int(row['encoded_bytes']); err=float(row['relative_l2'])
            if byt<1 or not (0<=err<=0.001): raise RuntimeError('Invalid P2Q case size/error')
            total_by[name]=total_by.get(name,0)+byt
            max_by[name]=max(max_by.get(name,0.0),err)
            counts[name]=counts.get(name,0)+1
    if len(names)!=672 or len(counts)!=7 or any(v!=96 for v in counts.values()):
        raise RuntimeError('Missing P2Q case or method')
    for method in counts:
        stats=report['methods'][method]
        if stats['encoded_bytes']!=total_by[method] or abs(stats['maximum_relative_l2']-max_by[method])>1e-14:
            raise RuntimeError(f'P2Q method stats mismatch: {method}')
    return sorted(counts)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args()
    root=args.root.resolve(); here=Path(__file__).resolve().parent
    verify_manifest(here,here/'SHA256SUMS.txt',6)
    base=root/HIST
    p2o=base/'p2o_candidate_snapshot';p2p=base/'p2p_protocol_design';p2q=base/'p2q_comparator_development'
    out=base/'p2r_preacquisition'
    if out.exists(): raise RuntimeError(f'Refusing to overwrite P2R evidence: {out}')
    verify_manifest(p2o,p2o/'P2O_SNAPSHOT_SHA256.txt',170,EXPECTED['p2o_manifest'])
    verify_manifest(p2p,p2p/'P2P_EVIDENCE_SHA256.txt',5,EXPECTED['p2p_manifest'])
    p2q_paths=verify_manifest(p2q,p2q/'P2Q_EVIDENCE_SHA256.txt',675)
    for item,name in [('p2q_cases','p2q_cases.csv'),('p2q_summary','p2q_summary.json'),('p2q_tests','unit_tests_console.txt')]:
        if sha(p2q/name)!=EXPECTED[item]:raise RuntimeError(f'P2Q artifact source hash mismatch: {name}')
    if sha(p2o/'P2O_CANDIDATE_SOURCE_LOCK.json')!=EXPECTED['p2o_lock']:
        raise RuntimeError('P2O source lock mismatch')
    lock=json.loads((p2o/'P2O_CANDIDATE_SOURCE_LOCK.json').read_text(encoding='utf-8'))
    if lock['frozen_source_sha256']['encoder']!=EXPECTED['p2m_encoder']:
        raise RuntimeError('Unexpected candidate encoder')
    methods=case_reconcile(p2q/'p2q_cases.csv',p2q/'p2q_summary.json',p2q_paths)
    source_dir=root/DEV
    p2q_source_files=verify_manifest(source_dir,source_dir/'SHA256SUMS.txt',10)
    p2q_source_lock={p:sha(source_dir/p) for p in sorted(p2q_source_files)}
    # The unit test suite operates only on synthetic readings constructed in code.
    tests=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(here),'-p','test_p2r.py','-v'],text=True,capture_output=True)
    test_output=tests.stdout+tests.stderr
    if tests.returncode or 'Ran 13 tests' not in test_output or '\nOK\n' not in test_output:
        raise RuntimeError('P2R synthetic ingestion tests failed:\n'+test_output)
    acquisition=json.loads((here/'P2R_ACQUISITION_SPEC.json').read_text())
    if (acquisition['total_target_slots']!=96 or len(acquisition['source_candidates'])!=3
        or acquisition['source_data_opened_or_downloaded'] is not False):
        raise RuntimeError('Unexpected P2R source candidate protocol')
    for s in acquisition['source_candidates']:
        if s['archive_content_sha256']!='UNKNOWN_UNTIL_FIRST_ACQUISITION':
            raise RuntimeError('P2R cannot treat acquired source digests as known')
    out.mkdir(parents=True,exist_ok=False)
    for name in ('README.md','P2R_PREACQUISITION_PROTOCOL.md','P2R_ACQUISITION_SPEC.json','p2r_ingest_transform.py','test_p2r.py','p2r_stage.py'):
        shutil.copy2(here/name,out/name)
    (out/'P2R_TESTS_CONSOLE.txt').write_text(test_output,encoding='utf-8')
    status={
        'status':'P2R_PREACQUISITION_VALIDATED_NOT_FINAL_PREREGISTRATION',
        'p2o_evidence_reverified':170,'p2p_evidence_reverified':5,'p2q_evidence_reverified':675,
        'p2q_existing_methods':methods,'p2q_existing_cases':96,'p2q_existing_streams':672,
        'unchanged_p2m_encoder_sha256':EXPECTED['p2m_encoder'],
        'p2q_source_lock':p2q_source_lock,
        'synthetic_ingest_transform_tests_passed':13,
        'candidate_p2m_modified':False,'prospective_source_observations_read':False,
        'prospective_data_downloaded':False,'final_holdouts_accessed':False,
        'final_preregistration_frozen':False,'production_approved':False,
        'remaining_gates':['Validate exact UCI archive endpoints without inspecting measurements',
            'Freeze and independently test complete prospective comparator evaluation runner',
            'Lock source acquisition policy and immutable raw-byte provenance before evaluation',
            'Do not access either historical reserved final holdout']
    }
    (out/'P2R_STAGE_SUMMARY.json').write_text(json.dumps(status,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    entries=sorted(p.name for p in out.iterdir() if p.is_file())
    (out/'P2R_EVIDENCE_SHA256.txt').write_text(''.join(f'{sha(out/n)}  {n}\n' for n in entries),encoding='utf-8')
    verify_manifest(out,out/'P2R_EVIDENCE_SHA256.txt',len(entries))
    print(json.dumps({k:v for k,v in status.items() if k!='p2q_source_lock'},indent=2))
    print(f'P2R PRE-ACQUISITION GATE VERIFIED; new evidence {len(entries)}/{len(entries)}')
    print('PROSPECTIVE DATA: NOT DOWNLOADED; FINAL HOLDOUTS: NOT ACCESSED')
    print('FINAL PREREGISTRATION: NOT YET FROZEN')
    print('Results:',out)

if __name__=='__main__': main()
