"""P2Z offline semantic resolution rehearsal: NEVER reads prospective archives."""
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


def sha(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for piece in iter(lambda:stream.read(1048576), b''):
            digest.update(piece)
    return digest.hexdigest()


def verified_manifest(folder, manifest_name, count):
    folder=Path(folder).resolve()
    lines=(folder/manifest_name).read_text('utf-8-sig').splitlines()
    if len(lines)!=count:raise RuntimeError(f'Evidence count mismatch: {manifest_name}')
    seen=set()
    for line in lines:
        item=re.fullmatch(r'([0-9a-fA-F]{64})  ([^\r\n]+)',line)
        if item is None:raise RuntimeError(f'Malformed manifest: {manifest_name}')
        digest, name=item.groups()
        rel=Path(name.replace('\\','/'))
        if name in seen or rel.is_absolute() or ':' in name or '..' in rel.parts:
            raise RuntimeError('Duplicate or unsafe manifest path')
        seen.add(name)
        resolved=(folder/rel).resolve()
        if not resolved.is_relative_to(folder) or not resolved.is_file() or sha(resolved)!=digest.lower():
            raise RuntimeError(f'Historical evidence mismatch: {resolved}')
    return count


def check(path,digest):
    if sha(path)!=digest:raise RuntimeError(f'Frozen source changed: {path}')


def write_csv(path, rows):
    if not rows:raise RuntimeError('No records')
    with Path(path).open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=tuple(rows[0]));writer.writeheader();writer.writerows(rows)


def main():
    ap=argparse.ArgumentParser(description='P2Z OFFLINE no-network semantic-reconciliation rehearsal')
    ap.add_argument('--root', type=Path,required=True)
    args=ap.parse_args();root=args.root.resolve()
    if not (root/'project'/'.venv').is_dir():raise RuntimeError('Wrong D: workspace')
    dest=root/BASE/'p2z_policy_reconciliation'
    if dest.exists():raise RuntimeError('P2Z result directory already exists; refusing overwrite')
    verified_manifest(HERE,'SHA256SUMS.txt',8)  # eight immutable package source files
    lock=json.loads((HERE/'P2Z_SOURCE_LOCK.json').read_text('utf-8'))
    policy=json.loads((HERE/'P2Z_POLICY_DRAFT_v1.json').read_text('utf-8'))
    if policy['identifier']!='LRSC_V3_P2Z_POLICY_DRAFT_v1':raise RuntimeError('Wrong P2Z protocol')
    report_root=root/BASE
    p2x=report_root/'p2x_ingestion_preflight'
    p2r=report_root/'p2r_preacquisition'
    p2y=report_root/'p2y_integrated_mock'
    p2t=report_root/'p2t_evaluator_dryrun'
    qsrc=root/FUTURE/'comparator_p2q'
    p2o=report_root/'p2o_candidate_snapshot'
    manifest_counts={
        'P2X':verified_manifest(p2x,'P2X_EVIDENCE_SHA256.txt',9),
        'P2R':verified_manifest(p2r,'P2R_EVIDENCE_SHA256.txt',8),
        'P2Y':verified_manifest(p2y,'P2Y_EVIDENCE_SHA256.txt',12),
        'P2T':verified_manifest(p2t,'P2T_EVIDENCE_SHA256.txt',9),
    }
    for path,key in [
        (p2x/'p2x_ingest.py','source_p2x_ingest_sha256'),
        (p2r/'p2r_ingest_transform.py','source_p2r_ingest_transform_sha256'),
        (p2y/'p2y_core.py','source_p2y_core_sha256'),
        (p2y/'p2y_fixtures.py','source_p2y_fixtures_sha256'),
        (p2y/'P2Y_REPORT.json','source_p2y_report_sha256'),
        (p2y/'p2y_cases.csv','source_p2y_cases_sha256'),
        (p2y/'p2y_slots.csv','source_p2y_slots_sha256'),
        (p2o/'frozen_p2m_package'/'lrsc_p2m'/'encoder.py','source_p2m_encoder_sha256'),
    ]:
        check(path,lock[key])
    p2y_report=json.loads((p2y/'P2Y_REPORT.json').read_text('utf-8'))
    if (p2y_report['status']!='P2Y_OFFLINE_INTEGRATED_95_VALID_1_EXCLUDED_NOT_FINAL'
        or p2y_report['valid']!=95 or p2y_report['excluded']!=1
        or p2y_report['all_method_streams']!=665
        or p2y_report['final_preregistration_frozen'] is not False):
        raise RuntimeError('P2Y state drift')
    p2r_report=json.loads((p2r/'P2R_STAGE_SUMMARY.json').read_text('utf-8'))
    qlock=p2r_report['p2q_source_lock']
    if len(qlock)!=10:raise RuntimeError('P2Q source lock incomplete')
    for name,digest in qlock.items():check(qsrc/name,digest)
    p2t_audit=json.loads((p2t/'P2T_AUDIT.json').read_text('utf-8'))
    import numpy as np
    sys.path.insert(0,str(qsrc))
    from p2q.zstd_backend import implementation as zstd_impl
    if (sys.version.split()[0]!=p2t_audit['python_version']
        or np.__version__!=p2t_audit['numpy_version']
        or zstd_impl()!=p2t_audit['zstd_backend']):
        raise RuntimeError('Frozen Python / NumPy / Zstandard environment changed')
    # The unit test subprocess imports ONLY hash-checked P2X/P2R code, never data sources.
    env={**os.environ,'PYTHONPATH':os.pathsep.join([str(HERE),str(p2x),str(p2r)])}
    tests=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(HERE/'tests'),
                          '-p','test_p2z.py','-v'],capture_output=True,text=True,cwd=str(HERE),env=env)
    log=tests.stdout+tests.stderr
    if tests.returncode!=0 or not re.search(r'(?m)^Ran 45 tests in ',log) or not re.search(r'(?m)^OK\s*$',log):
        raise RuntimeError('P2Z unit tests failed:\n'+log)
    # Frozen prior components are imported unmodified; the new P2Z policy wraps P2X.
    sys.path[:0]=[str(HERE),str(p2x),str(p2r),str(p2y),str(p2o/'frozen_p2m_package')]
    import p2x_ingest as p2x_module
    from p2r_ingest_transform import make_target
    from p2y_core import SOURCE_IDS, evaluate_mock_archives
    from p2y_fixtures import fixture_archives
    from p2z_policy import ingest_policy
    from lrsc_p2m.encoder import Encoder
    from lrsc_p2m.decoder import decode as portable_decode
    from p2q.run_p2q import choose
    from p2q.decoder import decode as comparator_decode
    from p2q.experiment import stable_error

    fixtures=fixture_archives()
    policy_audits={f.source_id:ingest_policy(f.blob,f.source_id,p2x=p2x_module) for f in fixtures}
    slots=[]
    for item in fixtures:
        audit=policy_audits[item.source_id]
        for s in audit['slots']:
            digest=''
            if s['status']=='VALID':
                y=np.asarray(make_target(s['values']),dtype=np.float64)
                if y.shape!=(99,) or not np.isfinite(y).all():
                    raise RuntimeError('Frozen P2R derived target invalid')
                digest=hashlib.sha256(y.tobytes()).hexdigest()
            slots.append({'source':item.source_id,'slot':s['slot'],'start_row':s['start_row'],
                'status':s['status'],'invalid_values':s['invalid_values'],
                'missing_rows':s['missing_rows'],'sentinel_values':s['sentinel_values'],
                'target_sha256':digest})
    if len(slots)!=96:raise RuntimeError('Expected exactly 96 fixed mock slots')
    # Full 665-stream regression, with actual unchanged P2M/P2Q/P2R/P2X/P2Y sources.
    new,rows,rawslots,streams=evaluate_mock_archives(fixtures,
        ingest=lambda blob,sid:ingest_policy(blob,sid,p2x=p2x_module),
        make_target=make_target,Encoder=Encoder,portable_decode=portable_decode,
        choose=choose,comparator_decode=comparator_decode,stable_error=stable_error)
    if (new['valid'],new['excluded'],new['all_method_streams'],new['corruption_rejections'])!=(95,1,665,665):
        raise RuntimeError('P2Z full codec coverage failed')
    existing=list(csv.DictReader((p2y/'p2y_cases.csv').open('r',newline='',encoding='utf-8-sig')))
    old={(r['source'],int(r['slot']),r['method']):r for r in existing}
    if len(old)!=665 or len(rows)!=665:raise RuntimeError('P2Y reference missing streams')
    for row in rows:
        key=(row['source'],row['slot'],row['method'])
        ref=old.get(key)
        if ref is None or (ref['stream_sha256']!=row['stream_sha256']
           or int(ref['encoded_bytes'])!=row['encoded_bytes']
           or ref['relative_l2']!=row['relative_l2']
           or ref['label']!=row['label']):
            raise RuntimeError(f'P2Y/P2Z byte exact regression mismatch: {key}')
    if new['method_bytes']!=p2y_report['method_bytes'] or new['primary_paired_saved_bytes']!=569:
        raise RuntimeError('P2Y/P2Z aggregate bytes disagree')
    existing_slots=list(csv.DictReader((p2y/'p2y_slots.csv').open('r',newline='',encoding='utf-8-sig')))
    prior={(r['source'],int(r['slot'])):r for r in existing_slots}
    if len(prior)!=96:raise RuntimeError('P2Y existing fixed slots missing')
    for slot in slots:
        oldslot=prior.get((slot['source'],slot['slot']))
        if oldslot is None or oldslot['status']!=slot['status'] or int(oldslot['start_row'])!=slot['start_row']:
            raise RuntimeError('P2Z changed eligible P2Y fixture population')
    # Differential examples: source-local mock data ONLY. Never read a real CSV.
    sys.path.insert(0,str(HERE / 'tests'))
    from test_p2z import archive_for
    source=SOURCE_IDS[0]
    diffs=[]
    for label,kwargs,expected in [
       ('sentinel_minus_999',{'changes':{140:'-999'}},'P2Z_EXCLUDES_SLOT_1'),
       ('sentinel_minus_99_99',{'changes':{140:'-99.99'}},'P2Z_EXCLUDES_SLOT_1'),
       ('short_3167',{'rows':3167},'P2Z_REJECTS_SOURCE'),
       ('ragged_row',{'ragged_at':140},'P2X_REJECTS_CSV')]:
        blob=archive_for(source,**kwargs)
        try:
            audit=ingest_policy(blob,source,p2x=p2x_module)
            outcome='P2Z_EXCLUDES_SLOT_1' if audit['slots'][1]['status']=='EXCLUDED' else 'P2Z_ACCEPTS_SOURCE'
        except ValueError as e:
            outcome='P2X_REJECTS_CSV' if 'column count' in str(e) else 'P2Z_REJECTS_SOURCE'
        if outcome!=expected:raise RuntimeError('Differential example disagrees: '+label)
        diffs.append({'scenario':label,'expected':expected,'observed':outcome})
    report={'status':'P2Z_OFFLINE_SEMANTIC_RECONCILIATION_DRAFT_NOT_FINAL',
        'unit_tests':45,'mock_sources':3,'mock_fixed_slots':96,
        'valid_mock_slots':95,'excluded_mock_slots':1,'seven_method_streams':665,
        'p2y_byte_identical_streams':665,'corruption_rejections':665,
        'p2y_primary_paired_synthetic_saved_bytes':569,
        'prior_evidence_verified':manifest_counts,
        'p2q_source_files_sha256_verified':10,'source_lock_sha256_verified':8,
        'policy':'P2Z_POLICY_DRAFT_v1',
        'known_prior_parser_differences_reconciled_in_adapter':5,
        'sentinel_count_scope':'P2X-valid slots only; otherwise excluded P2X slots remain excluded without raw values',
        'zip_effective_limit_bytes':50_000_000,'csv_effective_limit_bytes':100_000_000,
        'short_source_rejected':True,'uses_only_p2x_parser':True,'uses_frozen_p2r_transform':True,
        'GET_attempts':0,'prospective_data_downloaded':False,
        'historical_final_holdouts_touched':False,
        'candidate_frozen':False,'final_preregistration_frozen':False,
        'remaining_gates':[
            'Independent review of P2Z policy and five behavioral decisions',
            'Complete bounded HTTP transport + write-once raw acquisition/provenance; no production GET yet',
            'Complete evaluators and all dependency hashes + independent decoder audit',
            'Fully frozen source acquisition, sample selection, model/metric policy and final preregistration before first prospective GET',
            'Historical final holdouts remain off limits'],
        'interpretation':'100% deterministic mock input; no real-world LRSC compression superiority established'}
    dest.mkdir(parents=True,exist_ok=False)
    copies=['README.md','P2Z_PROTOCOL.md','P2Z_POLICY_DRAFT_v1.json','P2Z_SOURCE_LOCK.json',
            'p2z_policy.py','p2z_stage.py','RUN_P2Z.ps1']
    for name in copies:shutil.copy2(HERE/name,dest/name)
    shutil.copy2(HERE/'tests'/'test_p2z.py',dest/'test_p2z.py')
    write_csv(dest/'p2z_slots.csv',slots)
    (dest/'P2Z_DIFFERENTIAL_EXAMPLES.json').write_text(json.dumps(diffs,indent=2)+'\n',encoding='utf-8')
    (dest/'P2Z_REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    (dest/'P2Z_TESTS_CONSOLE.txt').write_text(log,encoding='utf-8')
    files=sorted(f for f in dest.iterdir() if f.is_file())
    if len(files)!=12:raise RuntimeError('Incorrect new evidence count')
    (dest/'P2Z_EVIDENCE_SHA256.txt').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in files),encoding='utf-8')
    verified_manifest(dest,'P2Z_EVIDENCE_SHA256.txt',12)
    print(json.dumps({'status':report['status'],'unit_tests':'45/45',
        'P2X_P2R_P2T_P2Y_original_manifest_counts':manifest_counts,
        'mock_slots':'96/96','valid_slots':95,'excluded_slots':1,
        'p2y_byte_exact_streams':'665/665','corruption_rejections':'665/665',
        'new_evidence':'12/12','real_data_GET_attempts':0,
        'final_preregistration_frozen':False},indent=2))
    print('PASS: P2Z OFFLINE UNIFIED POLICY; TESTS 45/45; STREAMS 665/665; EVIDENCE 12/12')
    print('FINAL PREREGISTRATION: NOT FROZEN | PROSPECTIVE DATA: NOT DOWNLOADED | HISTORICAL HOLDOUTS: UNTOUCHED')
    print('Results:',dest)

if __name__=='__main__':main()
