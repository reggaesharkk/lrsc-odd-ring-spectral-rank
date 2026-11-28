"""P2X offline ZIP/GZIP/CSV preflight; no network and no source measurement files."""
from __future__ import annotations
import argparse,csv,gzip,hashlib,io,json,os,re,shutil,subprocess,sys,zipfile
from pathlib import Path
from p2x_ingest import SOURCES,ingest_injected_archive

LOCK={
    'P2W_manifest': '97c33205a6f1fbfa47a9e0a2df67163a4c34608ba5c875f3edbb6a3e5251cf95',
    'P2W_review': '745d21aaa433553a6155d005debf4a7e309366d103b3ed4dfeb62d445a3122d9',
    'P2U_manifest': 'ba20922a2d2393c72c061e4353a8a525245a52cc070acf5d26d31d35f2952a6d',
    'P2U_plan': '86a10465e6c5964faa43053f1395afcd8eaec79e1b0a70fd765b70a2ff767425',
    'P2V_manifest': '4a4d73fb6364bb41b653289e69364be38864b8f15b4f042750a56a79af505148',
    'P2V_status': '5262d9a4a8447fdf3d130018ef66066fbda8aad85dcf6441a99344b1037c393e'
}

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def verify_manifest(base, name, count, digest=None):
    base=Path(base).resolve();manifest=base/name
    if not manifest.is_file() or digest is not None and sha(manifest)!=digest:
        raise RuntimeError('evidence manifest missing/changed: '+str(manifest))
    lines=manifest.read_text(encoding='utf-8-sig').splitlines()
    if len(lines)!=count:raise RuntimeError('manifest record count mismatch: '+str(manifest))
    seen=set()
    for line in lines:
        m=re.fullmatch(r'([0-9a-fA-F]{64})  ([^\r\n]+)',line)
        if not m:raise RuntimeError('malformed SHA256 record: '+line)
        expected,name=m.groups();name=name.replace('\\','/')
        rel=Path(name)
        if rel.is_absolute() or '..' in rel.parts or ':' in name or name in seen:
            raise RuntimeError('unsafe or duplicate evidence file: '+name)
        seen.add(name)
        file=(base/rel).resolve()
        if not file.is_relative_to(base) or not file.is_file() or sha(file)!=expected.lower():
            raise RuntimeError('evidence hash mismatch: '+str(file))
    return count


def make_mock_csv(column, invalid=False):
    stream=io.StringIO(newline='')
    w=csv.writer(stream)
    w.writerow(['index',column,'synthetic_control'])
    for i in range(32*99):
        number='' if invalid and i==140 else float(i%19)
        w.writerow([i,number,'fixture'])
    return stream.getvalue().encode('utf-8')


def make_mock_zip(member, content):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as f:
        f.writestr(member,content)
    return buf.getvalue()


def main():
    p=argparse.ArgumentParser(description='LRSC P2X OFFLINE mock ingestion preflight')
    p.add_argument('--root',required=True,type=Path)
    args=p.parse_args();root=args.root.resolve();here=Path(__file__).resolve().parent
    verify_manifest(here,'SHA256SUMS.txt',7)
    base=root/'results'/'lrsc_operator_output_v3'
    p2w=base/'p2w_head_amendment';p2v=base/'p2v_transport_review';p2u=base/'p2u_acquisition_review'
    dest=base/'p2x_ingestion_preflight'
    if dest.exists():raise RuntimeError('P2X results exist: refusing overwrite')
    verify_manifest(p2w,'P2W_EVIDENCE_SHA256.txt',8,LOCK['P2W_manifest'])
    verify_manifest(p2v,'P2V_EVIDENCE_SHA256.txt',9,LOCK['P2V_manifest'])
    verify_manifest(p2u,'P2U_EVIDENCE_SHA256.txt',8,LOCK['P2U_manifest'])
    for file,expected in ((p2w/'P2W_HEAD_REVIEW.json',LOCK['P2W_review']),
                          (p2v/'P2V_STATUS.json',LOCK['P2V_status']),
                          (p2u/'P2U_SOURCE_PLAN.json',LOCK['P2U_plan'])):
        if sha(file)!=expected:raise RuntimeError('prior status or source plan drift: '+str(file))
    w=json.loads((p2w/'P2W_HEAD_REVIEW.json').read_text(encoding='utf-8'))
    v=json.loads((p2v/'P2V_STATUS.json').read_text(encoding='utf-8'))
    u=json.loads((p2u/'P2U_SOURCE_PLAN.json').read_text(encoding='utf-8'))
    if (w['status']!='P2W_OFFLINE_HEAD_AMENDMENT_DRAFT_NOT_FINAL'
        or w['head_gate']!='INDETERMINATE_NOT_CERTIFIED' or w['GET_authorized'] is not False
        or w['GET_attempted_by_P2W'] is not False or w['prospective_data_read_by_P2W'] is not False
        or w['final_preregistration_frozen'] is not False or w['head_evidence_cases_verified']!=3):
        raise RuntimeError('P2W acquisition boundary not eligible')
    if (v['full_preregistration_frozen'] is not False
        or v['prospective_observations_downloaded'] is not False
        or v['archive_http_verified'] is not False):
        raise RuntimeError('P2V status not eligible')
    ids=tuple(SOURCES)
    if len(u['sources'])!=3 or tuple(s['id'] for s in u['sources'])!=ids:
        raise RuntimeError('P2U planned source identity changed')
    for source in u['sources']:
        a,b,c=SOURCES[source['id']]
        if (source['zip_member'],source['numeric_column'],source['nested_gzip'])!=(a,b,c):
            raise RuntimeError('P2U declared member or numeric column changed')
    lock=json.loads((here/'P2X_SOURCE_LOCK.json').read_text(encoding='utf-8'))
    if (lock['window_size'],lock['windows_per_source'],lock['window_stride'])!=(99,32,99):
        raise RuntimeError('changed allocation')
    if lock['start_row_indices']!=[99*i for i in range(32)]:raise RuntimeError('changed starting indices')
    if lock['real_source_acquisition_approved'] is not False or lock['frozen_final_preregistration'] is not False:
        raise RuntimeError('invalid pre-acquisition lock')
    tests=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(here/'tests'),'-p','test_p2x.py','-v'],
         cwd=str(here),capture_output=True,text=True,env={**os.environ,'PYTHONPATH':str(here)})
    log=tests.stdout+tests.stderr
    if tests.returncode!=0 or not re.search(r'(?m)^Ran 40 tests in ',log) or not re.search(r'(?m)^OK\s*$',log):
        raise RuntimeError('P2X synthetic tests failed:\n'+log)
    # Independent synthetic mock archives only; no real source file reads.
    reports=[]
    for sid,(name,column,nested) in SOURCES.items():
        csv_bytes=make_mock_csv(column,invalid=(sid=='bike_hourly_275'))
        archive=make_mock_zip(name,gzip.compress(csv_bytes,mtime=0) if nested else csv_bytes)
        report=ingest_injected_archive(archive,sid)
        if report['source_total_rows']!=3168 or len(report['slots'])!=32:
            raise RuntimeError('mock synthetic coverage invalid')
        if sid=='bike_hourly_275':
            if report['valid_slots']!=31 or report['slots'][1]['invalid_values']!=1:
                raise RuntimeError('synthetic exclusion policy not followed')
        elif report['valid_slots']!=32:raise RuntimeError('unexpected mock exclusion')
        reports.append({'source':sid,'mock_archive_sha256':report['archive_sha256'],
                        'mock_rows':report['source_total_rows'], 'valid_slots':report['valid_slots'],
                        'excluded_slots':report['excluded_slots'],
                        'slot_starts': [entry['start_row'] for entry in report['slots']],
                        'synthetic_fixture_only':True})
    result={'status':'P2X_OFFLINE_ZIP_GZIP_CSV_PREFLIGHT_NOT_FINAL',
            'prior_evidence_verified':{'P2U':8,'P2V':9,'P2W':8},
            'synthetic_tests_passed':40,
            'synthetic_sources':reports,
            'prospective_archive_GET_attempted':False,
            'prospective_observations_accessed':False,
            'historical_reserved_holdouts_accessed':False,
            'integrated_codec_evaluator_completed':False,
            'acquisition_transport_frozen':False,
            'preregistration_frozen':False,
            'candidate_production_approved':False,
            'next_gate':'complete independent integrated mock transport+P2R+seven-codec evaluator review and freeze before first authorized GET'}
    dest.mkdir(parents=True,exist_ok=False)
    names=('README.md','P2X_PROTOCOL.md','P2X_SOURCE_LOCK.json','p2x_ingest.py','p2x_stage.py','RUN_P2X.ps1')
    for name in names:shutil.copy2(here/name,dest/name)
    shutil.copy2(here/'tests'/'test_p2x.py',dest/'test_p2x.py')
    (dest/'P2X_TESTS_CONSOLE.txt').write_text(log,encoding='utf-8')
    (dest/'P2X_SYNTHETIC_REPORT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    files=sorted(p for p in dest.iterdir() if p.is_file())
    if len(files)!=9:raise RuntimeError('unexpected new evidence count')
    (dest/'P2X_EVIDENCE_SHA256.txt').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in files),encoding='utf-8')
    verify_manifest(dest,'P2X_EVIDENCE_SHA256.txt',9)
    print(json.dumps({'status':result['status'],'P2W_evidence':'8/8',
         'P2U_evidence':'8/8','P2V_evidence':'9/9',
         'synthetic_ingestion_tests':'40/40',
         'mock_sources':'3/3','mock_slots':'96/96',
         'new_evidence':'9/9','GET_requests':0,
         'preregistration_frozen':False},indent=2))
    print('PASS: P2X OFFLINE INGESTION PREFLIGHT; TESTS 40/40; EVIDENCE 9/9')
    print('REAL DATA: NOT DOWNLOADED | FINAL HOLDOUTS: UNTOUCHED')
    print('Results:',dest)

if __name__=='__main__':main()
