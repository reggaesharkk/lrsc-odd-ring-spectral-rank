"""P2AA offline domain-policy review; replay *only* artificial P2Y fixtures."""
from __future__ import annotations
import argparse,csv,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE=Path('results/lrsc_operator_output_v3')
FUTURE=Path('future_work/lrsc_operator_output_v3')

def digest(path):
    d=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):d.update(b)
    return d.hexdigest()

def verify_manifest(folder,name,n):
    folder=Path(folder).resolve(strict=True)
    lines=(folder/name).read_text('utf-8-sig').splitlines()
    if len(lines)!=n:raise RuntimeError(f'Wrong manifest line count: {name}')
    seen=set()
    for line in lines:
        m=re.fullmatch(r'([a-fA-F0-9]{64})  ([^\r\n]+)',line)
        if m is None:raise RuntimeError(f'Malformed SHA256 manifest: {name}')
        sha,item=m.groups();rel=Path(item.replace('\\','/'))
        if item in seen or rel.is_absolute() or ':' in item or '..' in rel.parts:
            raise RuntimeError('Manifest has repeated/unsafe filename')
        seen.add(item)
        path=(folder/rel).resolve()
        if not path.is_relative_to(folder) or not path.is_file() or digest(path)!=sha.lower():
            raise RuntimeError(f'Manifest digest mismatch: {item}')
    return n

def require_hash(path,sha):
    if digest(path)!=sha:raise RuntimeError('Frozen source hash mismatch: '+str(path))

def write_csv(path,rows):
    if not rows:raise RuntimeError('Cannot write empty CSV')
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    ap=argparse.ArgumentParser(description='P2AA domain preflight: no acquisition')
    ap.add_argument('--root',type=Path,required=True)
    args=ap.parse_args();root=args.root.resolve()
    if not (root/'project'/'.venv').is_dir():raise RuntimeError('Wrong root / missing Python venv')
    out=root/BASE/'p2aa_domain_review'
    if out.exists():raise RuntimeError('Evidence exists; refusing overwrite')
    verify_manifest(HERE,'SHA256SUMS.txt',8)
    base=root/BASE
    paths={key:base/dirname for key,dirname in {
        'P2R':'p2r_preacquisition','P2T':'p2t_evaluator_dryrun',
        'P2X':'p2x_ingestion_preflight','P2Y':'p2y_integrated_mock',
        'P2Z':'p2z_policy_reconciliation'}.items()}
    counts={key:verify_manifest(paths[key],f'{key}_EVIDENCE_SHA256.txt',n)
            for key,n in [('P2R',8),('P2T',9),('P2X',9),('P2Y',12),('P2Z',12)]}
    z_report=json.loads((paths['P2Z']/'P2Z_REPORT.json').read_text('utf-8'))
    y_report=json.loads((paths['P2Y']/'P2Y_REPORT.json').read_text('utf-8'))
    if (z_report['status']!='P2Z_OFFLINE_SEMANTIC_RECONCILIATION_DRAFT_NOT_FINAL'
        or z_report['seven_method_streams']!=665 or z_report['valid_mock_slots']!=95
        or z_report['excluded_mock_slots']!=1 or z_report['final_preregistration_frozen'] is not False):
        raise RuntimeError('Previous P2Z report contract drift')
    lock=json.loads((paths['P2Z']/'P2Z_SOURCE_LOCK.json').read_text('utf-8'))
    for key,path in [
      ('source_p2x_ingest_sha256',paths['P2X']/'p2x_ingest.py'),
      ('source_p2r_ingest_transform_sha256',paths['P2R']/'p2r_ingest_transform.py'),
      ('source_p2y_core_sha256',paths['P2Y']/'p2y_core.py'),
      ('source_p2y_fixtures_sha256',paths['P2Y']/'p2y_fixtures.py'),
      ('source_p2y_report_sha256',paths['P2Y']/'P2Y_REPORT.json'),
      ('source_p2y_cases_sha256',paths['P2Y']/'p2y_cases.csv'),
      ('source_p2y_slots_sha256',paths['P2Y']/'p2y_slots.csv'),
      ('source_p2m_encoder_sha256',base/'p2o_candidate_snapshot'/'frozen_p2m_package'/'lrsc_p2m'/'encoder.py')]:
        require_hash(path,lock[key])
    qsrc=root/FUTURE/'comparator_p2q'
    qlocks=json.loads((paths['P2R']/'P2R_STAGE_SUMMARY.json').read_text('utf-8'))['p2q_source_lock']
    if len(qlocks)!=10:raise RuntimeError('P2Q source manifest must have ten entries')
    for name,sha in qlocks.items():require_hash(qsrc/name,sha)
    audit=json.loads((paths['P2T']/'P2T_AUDIT.json').read_text('utf-8'))
    import numpy as np
    sys.path.insert(0,str(qsrc))
    from p2q.zstd_backend import implementation as zstd_impl
    if (sys.version.split()[0]!=audit['python_version'] or np.__version__!=audit['numpy_version']
        or zstd_impl()!=audit['zstd_backend']):
        raise RuntimeError('Python/Numpy/zstd runtime drift')
    searchpaths=[str(HERE),str(HERE/'tests'),str(paths['P2Z']),str(paths['P2X']),
                 str(paths['P2R']),str(paths['P2Y'])]
    env={**os.environ,'PYTHONPATH':os.pathsep.join(searchpaths)}
    proc=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(HERE/'tests'),
                         '-p','test_p2aa.py','-v'],capture_output=True,text=True,cwd=HERE,env=env)
    log=proc.stdout+proc.stderr
    if proc.returncode!=0 or not re.search(r'(?m)^Ran 24 tests in ',log) or not re.search(r'(?m)^OK\s*$',log):
        raise RuntimeError('P2AA 24 unit tests failed:\n'+log)
    sys.path[:0]=searchpaths+[str(base/'p2o_candidate_snapshot'/'frozen_p2m_package')]
    import p2x_ingest as p2x
    import p2z_policy as p2z
    from p2aa_domain import ingest_domain
    from p2r_ingest_transform import make_target
    from p2y_core import evaluate_mock_archives
    from p2y_fixtures import fixture_archives
    from lrsc_p2m.encoder import Encoder
    from lrsc_p2m.decoder import decode as portable_decode
    from p2q.run_p2q import choose
    from p2q.decoder import decode as comparator_decode
    from p2q.experiment import stable_error
    fixtures=fixture_archives()
    audits=[ingest_domain(f.blob,f.source_id,p2x=p2x,p2z=p2z) for f in fixtures]
    slots=[]
    for audit_item in audits:
        for slot in audit_item['slots']:
            slots.append({'source':audit_item['source'],'slot':slot['slot'],
              'start_row':slot['start_row'],'status':slot['status'],
              'invalid_values':slot['invalid_values'],'sentinel_values':slot['sentinel_values'],
              'domain_invalid_values':slot['domain_invalid_values'],
              'missing_rows':slot['missing_rows']})
    if len(slots)!=96 or sum(x['status']=='VALID' for x in slots)!=95 or sum(x['status']=='EXCLUDED' for x in slots)!=1:
        raise RuntimeError('Artificial slot eligibility changed')
    replay,rows,unused_slots,streams=evaluate_mock_archives(fixtures,
       ingest=lambda blob,sid:ingest_domain(blob,sid,p2x=p2x,p2z=p2z),
       make_target=make_target,Encoder=Encoder,portable_decode=portable_decode,
       choose=choose,comparator_decode=comparator_decode,stable_error=stable_error)
    if (replay['valid'],replay['excluded'],replay['all_method_streams'],replay['corruption_rejections'])!=(95,1,665,665):
        raise RuntimeError('Seven-codec regression coverage differs')
    with (paths['P2Y']/'p2y_cases.csv').open('r',encoding='utf-8-sig',newline='') as f:
        old_rows=list(csv.DictReader(f))
    old={(r['source'],int(r['slot']),r['method']):r for r in old_rows}
    if len(old)!=665 or len(rows)!=665:raise RuntimeError('P2Y reference 665 streams missing')
    for row in rows:
        ref=old.get((row['source'],row['slot'],row['method']))
        if (ref is None or row['stream_sha256']!=ref['stream_sha256'] or
            row['encoded_bytes']!=int(ref['encoded_bytes']) or row['relative_l2']!=ref['relative_l2']
            or row['label']!=ref['label']):
            raise RuntimeError('Frozen P2Y stream regression mismatch')
    if replay['method_bytes']!=y_report['method_bytes'] or replay['primary_paired_saved_bytes']!=569:
        raise RuntimeError('Artificial byte accounting drift')
    examples=[]
    from test_p2z import archive_for
    for name,source,change,status in [
        ('appliance_negative','appliance_energy_374','-2','EXCLUDED'),
        ('appliance_fraction','appliance_energy_374','2.5','VALID'),
        ('bike_negative','bike_hourly_275','-2','EXCLUDED'),
        ('bike_fraction','bike_hourly_275','2.5','EXCLUDED'),
        ('metro_negative','metro_traffic_492','-2','EXCLUDED'),
        ('metro_fraction','metro_traffic_492','2.5','EXCLUDED')]:
        check=ingest_domain(archive_for(source,changes={140:change}),source,p2x=p2x,p2z=p2z)
        observed=check['slots'][1]['status']
        if observed!=status:raise RuntimeError('Domain differential mismatch')
        examples.append({'scenario':name,'source':source,'probe_value':change,
                         'expected_status':status,'observed_status':observed})
    report={'status':'P2AA_OFFLINE_DOMAIN_POLICY_DRAFT_NOT_FINAL',
        'prior_evidence_verified':counts,'p2q_source_files_verified':10,
        'unit_tests':24,'synthetic_slots':96,'valid_slots':95,'excluded_slots':1,
        'domain_additional_exclusions_on_existing_fixture':0,
        'source_specific_domain_differences_verified':len(examples),
        'codec_streams_replayed_byte_exact':665,'corruption_rejections':665,
        'synthetic_primary_saved_bytes':569,
        'GET_attempts':0,'prospective_data_downloaded':False,'historical_holdouts_accessed':False,
        'candidate_frozen':False,'final_preregistration_frozen':False,
        'remaining_blocks':['Independent signoff on per-source value domains and sentinel conventions',
        'Bounded write-once archive transport and provenance with independent code audit',
        'Complete evaluator protocol, metrics, missingness/overlap policy, immutable source/versions',
        'Final scientific preregistration lock BEFORE first prospective GET'],
        'interpretation':'Synthetic engineering regression, not prospective performance or LRSC-specific evidence'}
    out.mkdir(parents=True,exist_ok=False)
    package_files=['README.md','P2AA_PROTOCOL.md','P2AA_DOMAIN_POLICY_DRAFT_v1.json',
        'P2AA_DATASET_METADATA_REVIEW.md','p2aa_domain.py','p2aa_stage.py','RUN_P2AA.ps1','test_p2aa.py']
    for fn in package_files:
        src=HERE/'tests'/'test_p2aa.py' if fn=='test_p2aa.py' else HERE/fn
        shutil.copy2(src,out/fn)
    write_csv(out/'p2aa_slots.csv',slots)
    (out/'P2AA_DOMAIN_EXAMPLES.json').write_text(json.dumps(examples,indent=2,sort_keys=True)+'\n')
    (out/'P2AA_REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    (out/'P2AA_TESTS_CONSOLE.txt').write_text(log)
    evidence=sorted(p for p in out.iterdir() if p.is_file())
    if len(evidence)!=12:raise RuntimeError('Unexpected P2AA evidence count')
    (out/'P2AA_EVIDENCE_SHA256.txt').write_text(''.join(f'{digest(f)}  {f.name}\n' for f in evidence))
    verify_manifest(out,'P2AA_EVIDENCE_SHA256.txt',12)
    print(json.dumps(report,indent=2))
    print('PASS: P2AA OFFLINE DOMAIN REVIEW; TESTS 24/24; STREAMS 665/665; EVIDENCE 12/12')
    print('NOT FINAL: Domain policy and prospective acquisition require independent approval')
    print('NO GET; NO PROSPECTIVE DATA; HISTORICAL HOLDOUTS UNTOUCHED')
    print('Results:',out)

if __name__=='__main__':main()
