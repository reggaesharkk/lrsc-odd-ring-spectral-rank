"""Offline P2W amendment/review gate. No URL fetching or prospective archive parsing."""
from __future__ import annotations
import argparse, csv, hashlib, io, json, os, re, shutil, subprocess, sys
from pathlib import Path

from p2w_guard import SOURCES, parse_head

P2V_MANIFEST_SHA = '4a4d73fb6364bb41b653289e69364be38864b8f15b4f042750a56a79af505148'
P2V_STATUS_SHA = '5262d9a4a8447fdf3d130018ef66066fbda8aad85dcf6441a99344b1037c393e'
P2U_MANIFEST_SHA = 'ba20922a2d2393c72c061e4353a8a525245a52cc070acf5d26d31d35f2952a6d'
P2U_PLAN_SHA = '86a10465e6c5964faa43053f1395afcd8eaec79e1b0a70fd765b70a2ff767425'
EXPECTED = ('appliance_energy_374','bike_hourly_275','metro_traffic_492')


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):
            h.update(block)
    return h.hexdigest()


def verify_manifest(base, file_name, count, expected_sha=None):
    base=Path(base).resolve();manifest=base/file_name
    if not manifest.is_file() or expected_sha and sha(manifest)!=expected_sha:
        raise RuntimeError('Missing/changed evidence manifest: '+str(manifest))
    lines=manifest.read_text(encoding='utf-8-sig').splitlines()
    if len(lines)!=count:raise RuntimeError('Wrong evidence count: '+str(manifest))
    seen=set()
    for line in lines:
        m=re.fullmatch(r'([a-fA-F0-9]{64})  ([^\r\n]+)',line)
        if not m:raise RuntimeError('Malformed evidence manifest row')
        digest,name=m.groups()
        rel=Path(name.replace('\\','/'))
        if rel.is_absolute() or ':' in name or '..' in rel.parts or name in seen or name in ('.','..'):
            raise RuntimeError('Unsafe/duplicate manifest path: '+name)
        seen.add(name)
        target=(base/rel).resolve()
        if not target.is_relative_to(base) or not target.is_file() or sha(target)!=digest.lower():
            raise RuntimeError('Evidence mismatch: '+str(target))
    return count


def verify_head_diagnostics(diag):
    diag=Path(diag)
    manifest=diag/'P2V_HEAD_DIAGNOSTIC_SHA256.csv'
    if not manifest.is_file():raise RuntimeError('Missing sealed HEAD diagnostic manifest')
    with manifest.open(newline='',encoding='utf-8-sig') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=['Source','HTTPStatus','ContentType','ContentLength','SHA256']:
            raise RuntimeError('Unexpected diagnostic manifest CSV schema')
        rows=list(reader)
    if len(rows)!=3 or tuple(r['Source'] for r in rows)!=EXPECTED:
        raise RuntimeError('HEAD source order/count changed')
    output=[]
    for r in rows:
        name=r['Source'];path=diag/(name+'.head.txt')
        if not path.is_file():raise RuntimeError('Missing HEAD evidence: '+str(path))
        digest=sha(path)
        if not re.fullmatch('[0-9a-fA-F]{64}',r['SHA256']) or digest!=r['SHA256'].lower():
            raise RuntimeError('HEAD SHA256 mismatch: '+name)
        info=parse_head(path.read_bytes())
        if (r['HTTPStatus']!='200' or r['ContentType']!='MISSING'
            or r['ContentLength']!='MISSING'
            or info['content_type'] is not None or info['content_length'] is not None):
            raise RuntimeError('HEAD diagnostic differs from frozen finding: '+name)
        output.append({'source':name,'url':SOURCES[name][0],
                       'http_status':200,'content_type':None,'content_length':None,
                       'decision':'INDETERMINATE_METADATA_MISSING',
                       'head_raw_sha256':digest, 'body_received':False})
    return {'recorded_head_manifest_sha256':sha(manifest),'sources':output}


def main():
    p=argparse.ArgumentParser(description='Offline P2W versioned amendment, NO DATA ACQUISITION')
    p.add_argument('--root',required=True)
    a=p.parse_args();root=Path(a.root).resolve();here=Path(__file__).resolve().parent
    prior=root/'results'/'lrsc_operator_output_v3'
    p2v=prior/'p2v_transport_review'
    p2u=prior/'p2u_acquisition_review'
    diag=prior/'p2v_head_diagnostics'
    out=prior/'p2w_head_amendment'
    if out.exists():raise RuntimeError('P2W evidence directory already exists: refusing overwrite')
    verify_manifest(here,'SHA256SUMS.txt',6)
    verify_manifest(p2v,'P2V_EVIDENCE_SHA256.txt',9,P2V_MANIFEST_SHA)
    verify_manifest(p2u,'P2U_EVIDENCE_SHA256.txt',8,P2U_MANIFEST_SHA)
    if sha(p2v/'P2V_STATUS.json')!=P2V_STATUS_SHA or sha(p2u/'P2U_SOURCE_PLAN.json')!=P2U_PLAN_SHA:
        raise RuntimeError('Prior protocol/status modified')
    status=json.loads((p2v/'P2V_STATUS.json').read_text(encoding='utf-8'))
    if (status['status']!='P2V_OFFLINE_TRANSPORT_PREFLIGHT_NOT_FINAL'
        or status['archive_http_verified'] is not False
        or status['archive_hashes_known'] is not False
        or status['full_preregistration_frozen'] is not False
        or status['prospective_observations_downloaded'] is not False):
        raise RuntimeError('Upstream status incompatible')
    plan=json.loads((p2u/'P2U_SOURCE_PLAN.json').read_text(encoding='utf-8'))
    if tuple(s['id'] for s in plan['sources'])!=EXPECTED or any(
        s['proposed_archive_url']!=SOURCES[s['id']][0] for s in plan['sources']):
        raise RuntimeError('Source plan drift')
    observed=verify_head_diagnostics(diag)
    cmd=[sys.executable,'-B','-m','unittest','discover','-s',str(here/'tests'),'-p','test_p2w.py','-v']
    proc=subprocess.run(cmd,cwd=str(here),capture_output=True,text=True,
                        env={**os.environ,'PYTHONPATH':str(here)})
    log=proc.stdout+proc.stderr
    if proc.returncode!=0 or not re.search(r'(?m)^Ran 26 tests in',log) or not re.search(r'(?m)^OK\s*$',log):
        raise RuntimeError('P2W synthetic tests failed:\n'+log)
    report={'status':'P2W_OFFLINE_HEAD_AMENDMENT_DRAFT_NOT_FINAL',
            'previous_P2V_hashes_verified':9,'previous_P2U_hashes_verified':8,
            'head_evidence_cases_verified':3,'recorded_head_diagnostic_sha256':observed['recorded_head_manifest_sha256'],
            'head_findings':observed['sources'], 'synthetic_transport_tests_passed':26,
            'head_gate':'INDETERMINATE_NOT_CERTIFIED',
            'GET_authorized':False,'GET_attempted_by_P2W':False,
            'prospective_data_read_by_P2W':False,
            'holdouts_read_by_P2W':False,
            'source_archives_sha256_known':False,
            'acquisition_implementation_frozen':False,'final_preregistration_frozen':False,
            'production_approved':False,
            'next_gate':'Independent review of versioned HTTP/ZIP/GZIP/CSV acquisition and evaluator; freeze prior to separately authorized prospective GET'}
    out.mkdir(parents=True,exist_ok=False)
    tocopy=('README.md','P2W_PROTOCOL_AMENDMENT.md','p2w_guard.py','p2w_stage.py','RUN_P2W.ps1')
    for n in tocopy:shutil.copy2(here/n,out/n)
    (out/'P2W_TESTS_CONSOLE.txt').write_text(log,encoding='utf-8')
    (out/'P2W_HEAD_REVIEW.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    (out/'P2W_DIAGNOSTIC_SOURCE_SHA256.csv').write_text(
        'Source,SHA256\n'+''.join(f'{v["source"]},{v["head_raw_sha256"]}\n' for v in observed['sources']),
        encoding='utf-8')
    files=sorted([p for p in out.iterdir() if p.is_file()])
    if len(files)!=8:raise RuntimeError('Unexpected P2W evidence-file count')
    (out/'P2W_EVIDENCE_SHA256.txt').write_text(''.join(sha(f)+'  '+f.name+'\n' for f in files),encoding='utf-8')
    verify_manifest(out,'P2W_EVIDENCE_SHA256.txt',8)
    print(json.dumps({'status':report['status'],'verified_head_responses':3,
        'HEAD_metadata_gate':'INDETERMINATE','unit_tests':'26/26',
        'previous_P2V_evidence':'9/9','P2W_evidence':'8/8',
        'GET_attempts':0,'final_preregistration_frozen':False},indent=2))
    print('PASS: P2W OFFLINE HEAD AMENDMENT; TESTS 26/26; EVIDENCE 8/8')
    print('HEAD METADATA STILL INDETERMINATE | NO GET | NO HOLDOUT')
    print('Results:',out)

if __name__=='__main__':main()
