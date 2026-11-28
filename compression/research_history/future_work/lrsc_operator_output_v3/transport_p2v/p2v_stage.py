"""P2V offline acquisition transport gate. NO network calls.

Local verification of P2U evidence and mock-only P2V safety tests; never touches
new prospective observations or either historical reserved holdout.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,shutil,subprocess,sys,platform
from pathlib import Path

P2U_FILE_SHA={
 'p2u_acquisition_contract.py':'b74b554ba80a4785194cff302efb72d5c43374f29d1d89b8357d5a23dcadbf81',
 'P2U_PROTOCOL.md':'8b9a6576deec9913dbaeea4d691a7beca8faff6134efacc1e65f1af301f77f52',
 'P2U_REVIEW_SUMMARY.json':'8985bb9b8aa4def8b90543756f225792f2b56dd8b1eca5622caefb748735bdf2',
 'P2U_RUNTIME_LOCK.json':'a4ed7385c1e81bb99ad573d2ee1463c57eb12c1fd377a764de13b71c260117bc',
 'P2U_SOURCE_PLAN.json':'86a10465e6c5964faa43053f1395afcd8eaec79e1b0a70fd765b70a2ff767425',
 'p2u_stage.py':'688a3f46fd8a108d30a73db1a999ba5b2c91cd5ca2bc8d85109d2cc42c49e7aa',
 'P2U_TESTS_CONSOLE.txt':'582802e541f38aa9ea949c9933a3ec45f1a042a41d9537116688643ef5ef9c9b',
 'README.md':'eb87b315d687659094e824a8969e3c6f1cec35973cfeca68408a202acb22db0e'
}
PREV_COUNTS={'P2O':170,'P2P':5,'P2Q':675,'P2R':8,'P2S':676,'P2T':9}

def digest(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()

def check_manifest(base,filename,expect):
    mf=base/filename
    lines=mf.read_text(encoding='utf-8-sig').splitlines()
    if len(lines)!=expect:raise RuntimeError('Manifest row count changed')
    found=set()
    for row in lines:
        match=re.fullmatch(r'([0-9a-fA-F]{64})  ([^\r\n]+)',row)
        if not match:raise RuntimeError('Malformed digest manifest')
        h,name=match.groups()
        if name in found or name.startswith(('/', '\\')) or '..' in Path(name).parts or ':' in name:
            raise RuntimeError('Unsafe or duplicate evidence path')
        found.add(name)
        p=(base/name).resolve()
        if not p.is_relative_to(base.resolve()) or not p.is_file() or digest(p)!=h.lower():
            raise RuntimeError('Evidence mismatch '+str(p))
    return found

def write_json(p,obj):p.write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n',encoding='utf-8')

def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('--root',type=Path,required=True)
    a=arg.parse_args()
    here=Path(__file__).resolve().parent
    root=a.root.resolve()
    home=root/'results'/'lrsc_operator_output_v3'
    source=home/'p2u_acquisition_review'
    out=home/'p2v_transport_review'
    if out.exists():raise RuntimeError('Refusing overwrite of previous P2V output')
    check_manifest(here,'SHA256SUMS.txt',8)
    if check_manifest(source,'P2U_EVIDENCE_SHA256.txt',8)!=set(P2U_FILE_SHA):
        raise RuntimeError('P2U manifest file set drift')
    for name,h in P2U_FILE_SHA.items():
        if digest(source/name)!=h:raise RuntimeError('P2U file identity drift: '+name)
    summary=json.loads((source/'P2U_REVIEW_SUMMARY.json').read_text(encoding='utf-8'))
    runtime=json.loads((source/'P2U_RUNTIME_LOCK.json').read_text(encoding='utf-8'))
    plan=json.loads((source/'P2U_SOURCE_PLAN.json').read_text(encoding='utf-8'))
    sys.path.insert(0,str(source))
    from p2u_acquisition_contract import validate_plan
    validate_plan(plan)
    required={'status':'P2U_OFFLINE_ACQUISITION_REVIEW_COMPLETED_NOT_FINAL',
       'verified_prior_evidence':PREV_COUNTS,'offline_contract_tests_passed':25,
       'p2t_replay_records':672,'p2t_slots':96,'planned_slots':96,
       'archive_endpoint_http_verified':False,'source_archive_sha256_known':False,
       'acquisition_transport_frozen':False,'final_preregistration_frozen':False,
       'prospective_observations_accessed':False,'historical_holdouts_accessed':False,
       'production_approved':False}
    if any(summary.get(k)!=v for k,v in required.items()):
        raise RuntimeError('P2U status not eligible for offline P2V')
    if (runtime.get('status')!='VERSION_PINNED_LOCALLY_PRE_ACQUISITION'
        or runtime.get('source_plan_sha256')!=P2U_FILE_SHA['P2U_SOURCE_PLAN.json']
        or runtime.get('data_archives_sha256') is not None
        or runtime.get('data_downloaded') is not False
        or runtime.get('transport_source_finalized') is not False
        or runtime.get('prospective_evaluation_authorized') is not False):
        raise RuntimeError('P2U runtime is not a preacquisition source lock')
    import numpy, zstandard
    version=runtime['software_versions']
    if (sys.version.split()[0]!=version['python'] or numpy.__version__!=version['numpy']
        or zstandard.__version__!=version['zstandard']['version']
        or version['zstandard']['backend']!='python-zstandard'):
        raise RuntimeError('Exact P2U runtime version mismatch')
    tests=subprocess.run([sys.executable,'-B','-m','unittest','discover',
            '-s',str(here/'tests'),'-p','test_p2v.py','-v'],
            cwd=str(here),capture_output=True,text=True,env={**os.environ,'PYTHONPATH':str(here)})
    output=tests.stdout+tests.stderr
    if tests.returncode or 'Ran 26 tests' not in output or not re.search(r'(?m)^OK\s*$',output):
        raise RuntimeError('P2V transport unit tests failed:\n'+output)
    # No HEAD/GET, no archive access, no new observations. We copy review sources only.
    out.mkdir(parents=True,exist_ok=False)
    tocopy=['P2V_PROTOCOL.md','P2V_METADATA_ONLY_RUNBOOK.md','p2v_transport.py',
            'p2v_head_probe.py','p2v_stage.py','RUN_P2V.ps1']
    for name in tocopy:shutil.copy2(here/name,out/name)
    (out/'P2V_TESTS_CONSOLE.txt').write_text(output,encoding='utf-8')
    info={'status':'P2V_OFFLINE_TRANSPORT_PREFLIGHT_NOT_FINAL',
          'p2u_evidence_sha256_verified':8,
          'p2u_source_plan_sha256':P2U_FILE_SHA['P2U_SOURCE_PLAN.json'],
          'p2u_runtime_lock_sha256':P2U_FILE_SHA['P2U_RUNTIME_LOCK.json'],
          'frozen_p2m_encoder_sha256':runtime['frozen_encoder_sha256'],
          'frozen_p2r_ingestion_sha256':runtime['p2r_ingestion_sha256'],
          'frozen_p2t_evaluator_sha256':runtime['p2t_eval_core_sha256'],
          'reference_p2t_replay_records':672,
          'reference_p2t_method_totals':summary['p2t_method_totals'],
          'offline_unit_tests':26,'planned_sources':3,'planned_slots':96,
          'software_versions':version,
          'metadata_head_requests_made':0,
          'archive_http_verified':False,
          'archive_hashes_known':False,
          'prospective_observations_downloaded':False,
          'historical_holdouts_touched':False,
          'production_approved':False,
          'full_ingestion_transport_frozen':False,
          'full_preregistration_frozen':False,
          'next_gate':'Optional authorized metadata-only HEAD and independent review; then complete and freeze bounded GET/ZIP/GZIP/CSV+evaluator before any prospective acquisition'}
    write_json(out/'P2V_STATUS.json',info)
    write_json(out/'P2V_RUNTIME_REVIEW.json',{'status':'RUNTIME_MATCHED_P2U_PREACQUISITION',
          'python':sys.version.split()[0], 'numpy':numpy.__version__,
          'zstandard':zstandard.__version__, 'platform':platform.platform(),
          'source_plan_sha256':P2U_FILE_SHA['P2U_SOURCE_PLAN.json']})
    evidence=sorted(p for p in out.iterdir() if p.is_file())
    if len(evidence)!=9:raise RuntimeError('Unexpected number of P2V evidence files')
    (out/'P2V_EVIDENCE_SHA256.txt').write_text(''.join(digest(p)+'  '+p.name+'\n' for p in evidence),encoding='utf-8')
    check_manifest(out,'P2V_EVIDENCE_SHA256.txt',9)
    print(json.dumps(info,indent=2,sort_keys=True))
    print('PASS: P2V OFFLINE TRANSPORT PREFLIGHT; TESTS 26/26; EVIDENCE 9/9')
    print('NETWORK HEAD/GET: 0 | PROSPECTIVE DATA: NOT DOWNLOADED')
    print('FINAL PREREGISTRATION: NOT FROZEN | RESERVED HOLDOUTS: UNTOUCHED')
    print('Results:',out)

if __name__=='__main__':main()
