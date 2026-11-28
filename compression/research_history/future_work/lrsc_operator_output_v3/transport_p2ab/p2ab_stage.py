"""P2AB versioned offline source-domain + synthetic archive custody dry run.

Reads preexisting frozen evidence and synthetic fixtures. NEVER requests UCI data.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = Path('results/lrsc_operator_output_v3')
FUTURE = Path('future_work/lrsc_operator_output_v3')
SOURCES = ('appliance_energy_374','bike_hourly_275','metro_traffic_492')
PACKAGE_SOURCES = ('README.md','P2AB_PROTOCOL.md','P2AB_METADATA_REVIEW.md',
    'P2AB_DOMAIN_POLICY_DRAFT_v1.json','P2AB_SOURCE_LOCK.json',
    'p2ab_domain.py','p2ab_capture.py','p2ab_stage.py','RUN_P2AB.ps1','test_p2ab.py')


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):
            h.update(b)
    return h.hexdigest()


def manifest(folder, name, count):
    folder=Path(folder).resolve(strict=True)
    lines=(folder/name).read_text('utf-8-sig').splitlines()
    if len(lines)!=count:raise RuntimeError(f'Wrong manifest count {name}: {len(lines)}')
    seen=set()
    for line in lines:
        m=re.fullmatch(r'([a-fA-F0-9]{64})  ([^\r\n]+)',line)
        if m is None:raise RuntimeError(f'Malformed manifest line in {name}')
        expected,item=m.groups();rel=Path(item.replace('\\','/'))
        if item in seen or rel.is_absolute() or ':' in item or '..' in rel.parts:
            raise RuntimeError('Repeated or unsafe evidence manifest entry')
        seen.add(item)
        p=(folder/rel).resolve()
        if not p.is_relative_to(folder) or not p.is_file() or sha(p)!=expected.lower():
            raise RuntimeError('Prior evidence mismatch: '+str(p))
    return count


def main():
    ap=argparse.ArgumentParser(description='NO NETWORK P2AB frozen-code mock archive custody')
    ap.add_argument('--root',required=True,type=Path)
    args=ap.parse_args()
    root=args.root.resolve(strict=True)
    if not (root/'project'/'.venv').is_dir():raise RuntimeError('Wrong D: Python environment')
    out=root/BASE/'p2ab_transport_dryrun'
    if out.exists():raise RuntimeError('P2AB output exists; refusing overwrite')
    manifest(HERE,'SHA256SUMS.txt',len(PACKAGE_SOURCES))
    base=root/BASE
    folders={key:base/folder for key,folder in {
        'P2R':'p2r_preacquisition', 'P2T':'p2t_evaluator_dryrun',
        'P2X':'p2x_ingestion_preflight', 'P2Y':'p2y_integrated_mock',
        'P2Z':'p2z_policy_reconciliation', 'P2AA':'p2aa_domain_review'
    }.items()}
    prior={key:manifest(folders[key],f'{key}_EVIDENCE_SHA256.txt',n) for key,n in
        [('P2R',8),('P2T',9),('P2X',9),('P2Y',12),('P2Z',12),('P2AA',12)]}
    locks=json.loads((HERE/'P2AB_SOURCE_LOCK.json').read_text('utf-8'))
    pin_paths={
        'P2X_ingest':folders['P2X']/'p2x_ingest.py',
        'P2R_transform':folders['P2R']/'p2r_ingest_transform.py',
        'P2Y_core':folders['P2Y']/'p2y_core.py',
        'P2Y_fixtures':folders['P2Y']/'p2y_fixtures.py',
        'P2Y_cases':folders['P2Y']/'p2y_cases.csv',
        'P2Y_report':folders['P2Y']/'P2Y_REPORT.json',
        'P2Z_policy':folders['P2Z']/'p2z_policy.py',
        'P2AA_domain':folders['P2AA']/'p2aa_domain.py',
        'P2AA_policy':folders['P2AA']/'P2AA_DOMAIN_POLICY_DRAFT_v1.json',
        'P2AA_report':folders['P2AA']/'P2AA_REPORT.json',
        'P2M_encoder':base/'p2o_candidate_snapshot'/'frozen_p2m_package'/'lrsc_p2m'/'encoder.py',
    }
    if set(pin_paths)!=set(locks['source_sha256']):raise RuntimeError('Source lock keys changed')
    for key,path in pin_paths.items():
        if sha(path)!=locks['source_sha256'][key]:
            raise RuntimeError(f'Frozen source drift: {key} ({path})')
    prior_report=json.loads((folders['P2AA']/'P2AA_REPORT.json').read_text('utf-8'))
    yreport=json.loads((folders['P2Y']/'P2Y_REPORT.json').read_text('utf-8'))
    if (prior_report['status']!='P2AA_OFFLINE_DOMAIN_POLICY_DRAFT_NOT_FINAL'
        or prior_report['codec_streams_replayed_byte_exact']!=665
        or prior_report['valid_slots']!=95
        or prior_report['final_preregistration_frozen'] is not False):
        raise RuntimeError('P2AA historical stage drift')
    p2rreport=json.loads((folders['P2R']/'P2R_STAGE_SUMMARY.json').read_text('utf-8'))
    qsrc=root/FUTURE/'comparator_p2q'
    qlocks=p2rreport['p2q_source_lock']
    if len(qlocks)!=10:raise RuntimeError('P2Q hash lock incomplete')
    for name,digest in qlocks.items():
        if sha(qsrc/name)!=digest:raise RuntimeError('Frozen P2Q source changed')
    p2taudit=json.loads((folders['P2T']/'P2T_AUDIT.json').read_text('utf-8'))
    import numpy as np
    sys.path.insert(0,str(qsrc))
    from p2q.zstd_backend import implementation as zstd_backend
    if (sys.version.split()[0]!=p2taudit['python_version']
        or np.__version__!=p2taudit['numpy_version']
        or zstd_backend()!=p2taudit['zstd_backend']):
        raise RuntimeError('Frozen Python/NumPy/zstd environment mismatch')
    paths=[HERE, HERE/'tests', folders['P2AA'],folders['P2Z'],folders['P2X'],
        folders['P2R'], folders['P2Y']]
    env={**os.environ,'PYTHONPATH':os.pathsep.join(map(str,paths))}
    tests=subprocess.run([sys.executable,'-B','-m','unittest','discover',
         '-s',str(HERE/'tests'),'-p','test_p2ab.py','-v'],capture_output=True,
         text=True,cwd=HERE,env=env)
    log=tests.stdout+tests.stderr
    if (tests.returncode!=0 or not re.search(r'(?m)^Ran 42 tests in ',log)
        or not re.search(r'(?m)^OK\s*$',log)):
        raise RuntimeError('P2AB synthetic tests failed:\n'+log)
    sys.path[:0]=list(map(str,paths))+[str(base/'p2o_candidate_snapshot'/'frozen_p2m_package')]
    import p2x_ingest as p2x
    import p2z_policy as p2z
    import p2aa_domain as p2aa
    import p2ab_domain as p2ab
    from p2ab_capture import capture_mock,verify_capture
    from p2r_ingest_transform import make_target
    from p2y_core import Archive, evaluate_mock_archives
    from p2y_fixtures import fixture_archives
    from lrsc_p2m.encoder import Encoder
    from lrsc_p2m.decoder import decode as portable_decode
    from p2q.run_p2q import choose
    from p2q.decoder import decode as comparator_decode
    from p2q.experiment import stable_error
    fixture=fixture_archives()
    if tuple(f.source_id for f in fixture)!=SOURCES:raise RuntimeError('Fixture identities drift')
    out.mkdir(parents=True,exist_ok=False)
    capture_root=out/'raw_captures'
    records=[]
    for f in fixture:
        # Synthetic bytes from the frozen P2Y fixture factory; no HEAD/GET.
        blobs=(f.blob[i:i+17] for i in range(0,len(f.blob),17))
        records.append(capture_mock(f.source_id,blobs,capture_root,
            p2x=p2x,p2z=p2z,p2aa=p2aa,p2ab=p2ab))
    archives=[];slots=[]
    for s in SOURCES:
        record,audit,payload=verify_capture(capture_root,s,p2x=p2x,p2z=p2z,p2aa=p2aa,p2ab=p2ab)
        archives.append(Archive(s,payload))
        for slot in audit['slots']:
            slots.append({'source':s,'slot':slot['slot'],'start_row':slot['start_row'],
                'status':slot['status'],'invalid_values':slot['invalid_values'],
                'sentinel_values':slot['sentinel_values'],
                'domain_invalid_values':slot['domain_invalid_values'],
                'p2ab_appliance_fraction_count':slot['p2ab_appliance_fraction_count'],
                'missing_rows':slot['missing_rows']})
    if len(slots)!=96 or sum(s['status']=='VALID' for s in slots)!=95:
        raise RuntimeError('Mock slot population changed')
    result,cases,_,streams=evaluate_mock_archives(archives,
        ingest=lambda blob,sid:p2ab.ingest_domain_v2(blob,sid,p2x=p2x,p2z=p2z,p2aa=p2aa),
        make_target=make_target,Encoder=Encoder,portable_decode=portable_decode,
        choose=choose,comparator_decode=comparator_decode,stable_error=stable_error)
    if (result['valid'],result['excluded'],result['all_method_streams'],result['corruption_rejections'])!=(95,1,665,665):
        raise RuntimeError('P2AB codec coverage mismatch')
    with (folders['P2Y']/'p2y_cases.csv').open('r',encoding='utf-8-sig',newline='') as f:
        old=list(csv.DictReader(f))
    lookup={(r['source'],int(r['slot']),r['method']):r for r in old}
    if len(lookup)!=665 or len(cases)!=665:raise RuntimeError('P2Y reference shape drift')
    for r in cases:
        original=lookup.get((r['source'],r['slot'],r['method']))
        if (original is None or r['stream_sha256']!=original['stream_sha256']
            or r['encoded_bytes']!=int(original['encoded_bytes'])
            or r['relative_l2']!=original['relative_l2'] or r['label']!=original['label']):
            raise RuntimeError('P2AB/P2Y stream mismatch')
    if result['method_bytes']!=yreport['method_bytes'] or result['primary_paired_saved_bytes']!=569:
        raise RuntimeError('P2AB aggregate byte regression mismatch')
    policy=json.loads((HERE/'P2AB_DOMAIN_POLICY_DRAFT_v1.json').read_text('utf-8'))
    if policy['identifier']!='LRSC_V3_P2AB_DOMAIN_POLICY_DRAFT_v1':
        raise RuntimeError('P2AB versioned protocol mismatch')
    for f in PACKAGE_SOURCES:
        src=HERE/'tests'/'test_p2ab.py' if f=='test_p2ab.py' else HERE/f
        shutil.copy2(src,out/f)
    with (out/'p2ab_slots.csv').open('w',encoding='utf-8',newline='') as file:
        w=csv.DictWriter(file,fieldnames=list(slots[0]));w.writeheader();w.writerows(slots)
    (out/'P2AB_CAPTURE_LEDGER.json').write_text(json.dumps(records,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    report={'status':'P2AB_OFFLINE_SOURCE_DOMAIN_AND_WRITE_ONCE_TRANSPORT_DRYRUN_NOT_FINAL',
        'unit_tests':42,'prior_evidence_verified':prior,'p2q_sources_verified':10,
        'pinned_sources_verified':len(pin_paths), 'synthetic_archives_captured':3,
        'raw_archives_readback_verified':3,'mock_fixed_slots':96,'valid_mock_slots':95,
        'excluded_mock_slots':1,'p2ab_new_exclusions_on_existing_fixtures':0,
        'codec_streams_replayed_byte_exact':665,'corruption_rejections':665,
        'synthetic_primary_saved_bytes':569,'network_requests':0,
        'prospective_data_downloaded':False,'historical_holdouts_accessed':False,
        'policy_signed_off':False,'candidate_frozen':False,
        'final_preregistration_frozen':False,
        'official_appliance_type':'integer Wh target',
        'sentinel_attribution_to_original_datasets':'UNSUPPORTED_NOT_FROZEN',
        'limitations':[
            'Injected synthetic ZIP chunks only, no real GET or TLS/HTTP implementation',
            'Single-directory rename is an offline write-once rehearsal, not a durability guarantee',
            'P2M/P2Q codecs and P2Y case rows reused, regression not independent scientific proof',
            'Target variable domains are proposed; scientific signoff outstanding',
            'Selection rule, group uncertainty, timestamps, runtime and source versions not yet frozen'],
        'next_gate':'Independent review and production transport + complete evaluator lock before any prospective GET'}
    (out/'P2AB_REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    (out/'P2AB_TESTS_CONSOLE.txt').write_text(log,encoding='utf-8')
    records_paths=sorted(f for f in out.rglob('*') if f.is_file())
    if len(records_paths)!=20:
        raise RuntimeError(f'Incorrect P2AB evidence record count: {len(records_paths)}')
    evidence=out/'P2AB_EVIDENCE_SHA256.txt'
    evidence.write_text(''.join(f'{sha(p)}  {p.relative_to(out).as_posix()}\n' for p in records_paths),encoding='utf-8')
    manifest(out,'P2AB_EVIDENCE_SHA256.txt',20)
    print(json.dumps({'status':report['status'],'tests':'42/42',
        'prior_evidence_verified':prior,'synthetic_archives':'3/3',
        'synthetic_slots':'96/96','valid_slots':95,'excluded_slots':1,
        'full_codec_streams':'665/665','corruption_rejections':'665/665',
        'new_evidence_sha256':'20/20','GET_attempts':0,
        'final_preregistration_frozen':False},indent=2))
    print('PASS: P2AB OFFLINE TRANSPORT CUSTODY; TESTS 42/42; STREAMS 665/665; EVIDENCE 20/20')
    print('SYNTHETIC ONLY; NO GET/HEAD; NO HOLDOUTS; NOT FINAL PREREGISTRATION')
    print('Results:',out)

if __name__=='__main__':
    main()
