"""P2U offline evidence and source-plan review; NO NETWORK ACTIONS."""
from __future__ import annotations
import argparse,csv,hashlib,json,os,platform,re,shutil,subprocess,sys
from collections import Counter
from pathlib import Path

BASE=Path('results/lrsc_operator_output_v3')
FUTURE=Path('future_work/lrsc_operator_output_v3')
LOCK={
'p2o_manifest':'09d455d70458479db67a004d9046dc435f56fa130590a14248b03344db2797f6',
'p2p_manifest':'34e470523988b05443dbbdeba620838984fa06adfcf78a38f35b6c3ae828cfb2',
'p2r_manifest':'c28019e240e039fc97adc3051facdda22d8e2ae0f0508228cea8c913942cc351',
'p2s_cases':'06a71e34cd9fa82107d448296b67b403b5df04178e11701cd3ddad372d473480',
'p2s_summary':'548954dab8562bf822c03af7355ffd907dc155144b5ac56517fb06fa2295c1f3',
'p2t_core':'189f779e2eac4bce8330b11c307729667a8412accc90a7599cbffa9563ba2e48',
'p2t_stage':'7abb75c4f6301126c46ab646bf818be27b10c3ea26834e939498272e7629fe4f',
'p2t_audit':'c615be329f7f4effeef144de32f81daebbf9ff59d57ed2e2453f49c1db20d47b',
'p2m_encoder':'35d6f038792f2aa0af655c90e5aebd30d48dac1204452d767e602f4861873aff',
'p2r_ingest':'352dd34b0a51a1dc52f0a3aa53136e47947a4b1a643656ea0e6c739c41ebd62e',
'p2r_acq_spec':'3b4dec6c00bdc563f304305c671c7cec992e8b7cfab493732bc156743cfb7a22'
}

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()

def verify_manifest(base,name,count,expected_hash=None):
    base=Path(base).resolve();mf=base/name
    if not mf.is_file() or expected_hash and sha(mf)!=expected_hash:
        raise RuntimeError('Missing or changed manifest: '+str(mf))
    records=mf.read_text(encoding='utf-8-sig').splitlines()
    if len(records)!=count:raise RuntimeError('Manifest count mismatch: '+str(mf))
    seen=set()
    for row in records:
        m=re.fullmatch(r'([0-9a-fA-F]{64})  ([^\r\n]+)',row)
        if not m:raise RuntimeError('Malformed manifest row: '+str(mf))
        digest,name=m.groups();name=name.replace('\\','/')
        rel=Path(name)
        if rel.is_absolute() or '..' in rel.parts or ':' in name or name in seen:
            raise RuntimeError('Unsafe/duplicate manifest path: '+name)
        seen.add(name)
        target=(base/rel).resolve()
        if not target.is_relative_to(base) or not target.is_file() or sha(target)!=digest.lower():
            raise RuntimeError('Evidence mismatch: '+str(target))
    return count

def csv_rows(path):
    with Path(path).open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def write_json(p,obj):
    p.write_text(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

def main():
    ap=argparse.ArgumentParser(description='P2U OFFLINE read-once acquisition protocol review (no network)')
    ap.add_argument('--root',type=Path,required=True)
    a=ap.parse_args();root=a.root.resolve();here=Path(__file__).resolve().parent
    if not (root/'project'/'.venv').is_dir():raise RuntimeError('Unexpected D drive project structure')
    verify_manifest(here,'SHA256SUMS.txt',7)
    from p2u_acquisition_contract import validate_plan
    plan=json.loads((here/'P2U_SOURCE_PLAN.json').read_text(encoding='utf-8'))
    validate_plan(plan)
    base=root/BASE
    dirs={
       'P2O':base/'p2o_candidate_snapshot',
       'P2P':base/'p2p_protocol_design',
       'P2Q':base/'p2q_comparator_development',
       'P2R':base/'p2r_preacquisition',
       'P2S':base/'p2s_synthetic_preflight',
       'P2T':base/'p2t_evaluator_dryrun'
    }
    out=base/'p2u_acquisition_review'
    if out.exists():raise RuntimeError('Output directory exists; refusing overwrite: '+str(out))
    counts={'P2O':170,'P2P':5,'P2Q':675,'P2R':8,'P2S':676,'P2T':9}
    names={'P2O':'P2O_SNAPSHOT_SHA256.txt','P2P':'P2P_EVIDENCE_SHA256.txt',
           'P2Q':'P2Q_EVIDENCE_SHA256.txt','P2R':'P2R_EVIDENCE_SHA256.txt',
           'P2S':'P2S_EVIDENCE_SHA256.txt','P2T':'P2T_EVIDENCE_SHA256.txt'}
    for tag,num in counts.items():
        verify_manifest(dirs[tag],names[tag],num,LOCK.get(tag.lower()+'_manifest'))
    checked={
        'P2T evaluator':(dirs['P2T']/'p2t_eval_core.py',LOCK['p2t_core']),
        'P2T stage':(dirs['P2T']/'p2t_stage.py',LOCK['p2t_stage']),
        'P2T audit':(dirs['P2T']/'P2T_AUDIT.json',LOCK['p2t_audit']),
        'P2S summary':(dirs['P2S']/'p2s_synthetic_summary.json',LOCK['p2s_summary']),
        'P2S cases':(dirs['P2S']/'p2s_synthetic_cases.csv',LOCK['p2s_cases']),
        'P2M encoder':(dirs['P2O']/'frozen_p2m_package'/'lrsc_p2m'/'encoder.py',LOCK['p2m_encoder']),
        'P2R ingest':(dirs['P2R']/'p2r_ingest_transform.py',LOCK['p2r_ingest']),
        'P2R acquisition specification':(dirs['P2R']/'P2R_ACQUISITION_SPEC.json',LOCK['p2r_acq_spec'])
    }
    for label,(path,h) in checked.items():
        if sha(path)!=h:raise RuntimeError('Source/reference changed: '+label)
    p2r_plan=json.loads(checked['P2R acquisition specification'][0].read_text(encoding='utf-8'))
    for old,new in zip(p2r_plan['source_candidates'],plan['sources']):
        for oldkey,newkey in (('id','id'),('uci_dataset_id','uci_id'),
                               ('proposed_official_archive_url','proposed_archive_url'),
                               ('member_exact','zip_member'),('column','numeric_column')):
            if old[oldkey]!=new[newkey]:raise RuntimeError('P2R source changed: '+new['id'])
    audit=json.loads(checked['P2T audit'][0].read_text(encoding='utf-8'))
    if (audit['status']!='P2T_SYNTHETIC_PROSPECTIVE_EVALUATOR_REHEARSAL_NOT_FINAL'
        or audit['candidate_modified'] is not False or audit['final_preregistration_frozen'] is not False
        or audit['prospective_data_downloaded'] is not False
        or audit['final_holdouts_evaluated']!=0 or audit['streams']!=672
        or audit['tests_passed']!=10 or audit['p2s_streams_reproduced_byte_exact']!=672
        or audit['source_slots']!=96 or audit['valid_slots']!=96):
        raise RuntimeError('P2T contract not eligible')
    cases=csv_rows(dirs['P2T']/'p2t_replay_cases.csv')
    slots=csv_rows(dirs['P2T']/'p2t_slot_status.csv')
    if len(cases)!=672 or len(slots)!=96 or set(r['status'] for r in slots)!={'VALID'}:
        raise RuntimeError('P2T case coverage drift')
    source_ids={src['id'] for src in plan['sources']}
    slot_keys={(r['source'],int(r['index'])) for r in slots}
    if slot_keys!={(sid,i) for sid in source_ids for i in range(32)}:
        raise RuntimeError('P2T fixed-slot allocation drift')
    if any(int(r['start_row'])!=99*int(r['index']) or int(r['invalid_count'])!=0 for r in slots):
        raise RuntimeError('P2T slot row order drift')
    totals=Counter();permethod=Counter();seen=set()
    for row in cases:
        key=(row['source'],row['index'],row['method'])
        if key in seen:raise RuntimeError('Duplicate P2T case')
        seen.add(key)
        totals[row['method']]+=int(row['encoded_bytes']);permethod[row['method']]+=1
        if float(row['relative_l2'])>0.001:raise RuntimeError('P2T fidelity failure')
    if (dict(totals)!=audit['method_byte_totals'] or set(permethod.values())!={96}
        or len(permethod)!=7 or set(r['method'] for r in cases)!=set(audit['methods'])):
        raise RuntimeError('P2T totals mismatch')
    if {(r['source'],int(r['index']),r['method']) for r in cases} != {
            (sid,i,method) for sid in source_ids for i in range(32) for method in audit['methods']}:
        raise RuntimeError('P2T incomplete crossed coverage')
    import numpy as np
    qsource=root/FUTURE/'comparator_p2q'
    sys.path.insert(0,str(qsource))
    from p2q.zstd_backend import implementation as zstd_impl
    p2r_summary=json.loads((dirs['P2R']/'P2R_STAGE_SUMMARY.json').read_text(encoding='utf-8'))
    qlocks=p2r_summary.get('p2q_source_lock',{})
    if len(qlocks)!=10 or any(sha(qsource/name)!=digest for name,digest in qlocks.items()):
        raise RuntimeError('P2Q source hash drift since P2R')
    versions={'python':sys.version.split()[0],'numpy':np.__version__,
              'zstandard':zstd_impl(),'platform':platform.platform()}
    if (versions['python']!=audit['python_version'] or versions['numpy']!=audit['numpy_version']
        or versions['zstandard']!=audit['zstd_backend']):
        raise RuntimeError('Python/Numpy/Zstd changed since P2T; do not proceed')
    tests=subprocess.run([sys.executable,'-B','-m','unittest','discover',
        '-s',str(here/'tests'),'-p','test_p2u.py','-v'],cwd=str(here),
        capture_output=True,text=True,env={**os.environ,'PYTHONPATH':str(here)})
    log=tests.stdout+tests.stderr
    if tests.returncode!=0 or 'Ran 25 tests' not in log or not re.search(r'(?m)^OK\s*$',log):
        raise RuntimeError('P2U unit tests failed:\n'+log)
    # No network module in this runner; sources from local JSON only.
    out.mkdir(parents=True,exist_ok=False)
    for n in ('README.md','P2U_PROTOCOL.md','P2U_SOURCE_PLAN.json',
              'p2u_stage.py','p2u_acquisition_contract.py'):
        shutil.copy2(here/n,out/n)
    (out/'P2U_TESTS_CONSOLE.txt').write_text(log,encoding='utf-8')
    runtime={'status':'VERSION_PINNED_LOCALLY_PRE_ACQUISITION',
             'software_versions':versions,
             'frozen_encoder_sha256':LOCK['p2m_encoder'],
             'p2t_eval_core_sha256':LOCK['p2t_core'],
             'p2r_ingestion_sha256':LOCK['p2r_ingest'],
             'source_plan_sha256':sha(here/'P2U_SOURCE_PLAN.json'),
             'data_archives_sha256':None,
             'data_downloaded':False,
             'transport_source_finalized':False,
             'prospective_evaluation_authorized':False}
    write_json(out/'P2U_RUNTIME_LOCK.json',runtime)
    summary={'status':'P2U_OFFLINE_ACQUISITION_REVIEW_COMPLETED_NOT_FINAL',
       'verified_prior_evidence':counts,'p2t_replay_records':len(cases),
       'p2t_method_totals':dict(totals),'p2t_slots':len(slots),
       'offline_contract_tests_passed':25,
       'proposed_source_families':3,'planned_slots':96,
       'archive_endpoint_http_verified':False,
       'source_archive_sha256_known':False,
       'acquisition_transport_frozen':False,
       'final_preregistration_frozen':False,
       'prospective_observations_accessed':False,
       'historical_holdouts_accessed':False,
       'production_approved':False,
       'next_gate':'Independently review and freeze transport, endpoint availability, complete versioned prospective protocol before first data acquisition'}
    write_json(out/'P2U_REVIEW_SUMMARY.json',summary)
    evidence=sorted(p for p in out.iterdir() if p.is_file())
    if len(evidence)!=8:raise RuntimeError('Wrong P2U evidence count')
    (out/'P2U_EVIDENCE_SHA256.txt').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in evidence),encoding='utf-8')
    verify_manifest(out,'P2U_EVIDENCE_SHA256.txt',8)
    print(json.dumps(summary,indent=2,sort_keys=True))
    print('PASS: P2U OFFLINE ACQUISITION CONTRACT REVIEW; TESTS 25/25; EVIDENCE 8/8')
    print('PROSPECTIVE DATA: NOT DOWNLOADED | FINAL HOLDOUTS: NOT ACCESSED')
    print('FINAL PREREGISTRATION: NOT YET FROZEN')
    print('Results:',out)

if __name__=='__main__':main()
