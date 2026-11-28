"""P2Y P2X/P2R/P2M/P2Q/P2T end-to-end MOCK evaluator: NO network/acquisition."""
from __future__ import annotations
import argparse,csv,hashlib,json,math,os,platform,re,shutil,subprocess,sys
from pathlib import Path

from p2y_core import SOURCE_IDS, METHODS, evaluate_mock_archives
from p2y_fixtures import fixture_archives

BASE=Path('results/lrsc_operator_output_v3')
FUTURE=Path('future_work/lrsc_operator_output_v3')
EXPECTED={
 'p2x_parser':'028f04658a99882d2e739597910d46bc6fa41ca0831161eaa1979e8795a7ca5f',
 'p2x_lock':'e035986fde0a89e0730688c148e3939e2d33380825b5fea0c11c3959f82858ef',
 'p2x_stage':'72767ae395b5b564de68bb1eb85d0a4a5bc9767af0737368bbb817126fab29ae',
 'p2t_core':'189f779e2eac4bce8330b11c307729667a8412accc90a7599cbffa9563ba2e48',
 'p2t_audit':'c615be329f7f4effeef144de32f81daebbf9ff59d57ed2e2453f49c1db20d47b',
 'p2t_manifest':'d042cfecf70b7c21b27dbbf3b04cf361bd9934890f623cd4cc46613fefcb18b4',
 'p2r_ingest':'352dd34b0a51a1dc52f0a3aa53136e47947a4b1a643656ea0e6c739c41ebd62e',
 'p2r_manifest':'c28019e240e039fc97adc3051facdda22d8e2ae0f0508228cea8c913942cc351',
 'p2m_encoder':'35d6f038792f2aa0af655c90e5aebd30d48dac1204452d767e602f4861873aff',
}

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()

def verify_manifest(base, name, count, digest=None):
    base=Path(base).resolve(); manifest=base/name
    if not manifest.is_file() or digest and sha(manifest)!=digest:
        raise RuntimeError('Prior manifest not verified: '+str(manifest))
    lines=manifest.read_text(encoding='utf-8-sig').splitlines()
    if len(lines)!=count:raise RuntimeError('Incorrect prior evidence count: '+str(manifest))
    seen=set()
    for line in lines:
        m=re.fullmatch(r'([a-fA-F0-9]{64})  ([^\r\n]+)',line)
        if not m:raise RuntimeError('Malformed manifest: '+str(manifest))
        digest,name=m.groups()
        rel=Path(name.replace('\\','/'))
        if name in seen or rel.is_absolute() or ':' in name or '..' in rel.parts:
            raise RuntimeError('Unsafe/duplicate manifest entry')
        seen.add(name)
        path=(base/rel).resolve()
        if not path.is_relative_to(base) or not path.is_file() or sha(path)!=digest.lower():
            raise RuntimeError('Evidence has changed: '+str(path))
    return count

def csv_save(path, records):
    if not records:raise RuntimeError('Missing case records')
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)

def main():
    a=argparse.ArgumentParser(description='P2Y OFFLINE integrated synthetic codec audit, NOT acquisition')
    a.add_argument('--root',required=True,type=Path)
    args=a.parse_args();root=args.root.resolve();here=Path(__file__).resolve().parent
    if not (root/'project'/'.venv').is_dir():raise RuntimeError('Wrong D-drive project root')
    verify_manifest(here,'SHA256SUMS.txt',8)
    result_root=root/BASE
    p2x=result_root/'p2x_ingestion_preflight'
    p2t=result_root/'p2t_evaluator_dryrun'
    p2r=result_root/'p2r_preacquisition'
    p2o=result_root/'p2o_candidate_snapshot'
    qsource=root/FUTURE/'comparator_p2q'
    dest=result_root/'p2y_integrated_mock'
    if dest.exists():raise RuntimeError('P2Y evidence exists: refusing overwrite '+str(dest))
    verify_manifest(p2x,'P2X_EVIDENCE_SHA256.txt',9)
    verify_manifest(p2t,'P2T_EVIDENCE_SHA256.txt',9,EXPECTED['p2t_manifest'])
    verify_manifest(p2r,'P2R_EVIDENCE_SHA256.txt',8,EXPECTED['p2r_manifest'])
    for file,expected in (
       (p2x/'p2x_ingest.py',EXPECTED['p2x_parser']),
       (p2x/'P2X_SOURCE_LOCK.json',EXPECTED['p2x_lock']),
       (p2x/'p2x_stage.py',EXPECTED['p2x_stage']),
       (p2t/'p2t_eval_core.py',EXPECTED['p2t_core']),
       (p2t/'P2T_AUDIT.json',EXPECTED['p2t_audit']),
       (p2r/'p2r_ingest_transform.py',EXPECTED['p2r_ingest']),
       (p2o/'frozen_p2m_package'/'lrsc_p2m'/'encoder.py',EXPECTED['p2m_encoder'])):
        if sha(file)!=expected:raise RuntimeError('Frozen source hash changed: '+str(file))
    p2x_report=json.loads((p2x/'P2X_SYNTHETIC_REPORT.json').read_text('utf-8'))
    if (p2x_report['status']!='P2X_OFFLINE_ZIP_GZIP_CSV_PREFLIGHT_NOT_FINAL'
        or p2x_report['synthetic_tests_passed']!=40
        or p2x_report['prospective_observations_accessed'] is not False
        or p2x_report['preregistration_frozen'] is not False
        or len(p2x_report['synthetic_sources'])!=3):
        raise RuntimeError('P2X stage not eligible')
    p2t_audit=json.loads((p2t/'P2T_AUDIT.json').read_text('utf-8'))
    if (p2t_audit['status']!='P2T_SYNTHETIC_PROSPECTIVE_EVALUATOR_REHEARSAL_NOT_FINAL'
        or p2t_audit['p2s_streams_reproduced_byte_exact']!=672
        or p2t_audit['final_holdouts_evaluated']!=0
        or p2t_audit['final_preregistration_frozen'] is not False):
        raise RuntimeError('P2T reference not eligible')
    p2r_report=json.loads((p2r/'P2R_STAGE_SUMMARY.json').read_text('utf-8'))
    qlock=p2r_report['p2q_source_lock']
    if len(qlock)!=10 or any(sha(qsource/name)!=digest for name,digest in qlock.items()):
        raise RuntimeError('P2Q source code hash mismatch')
    # Verify runtime as pinned by P2T (byte-exact replay is environment sensitive).
    import numpy as np
    sys.path.insert(0,str(qsource))
    from p2q.zstd_backend import implementation as zstd_impl
    if (sys.version.split()[0]!=p2t_audit['python_version'] or
        np.__version__!=p2t_audit['numpy_version'] or
        zstd_impl()!=p2t_audit['zstd_backend']):
        raise RuntimeError('Frozen P2T Python/Numpy/Zstandard versions differ')
    # Test harness uses true frozen P2X parser with mock seven-codec stand-ins.
    env={**os.environ,'PYTHONPATH':os.pathsep.join([str(here),str(p2x)])}
    test=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(here/'tests'),
      '-p','test_p2y.py','-v'],cwd=str(here),capture_output=True,text=True,env=env)
    log=test.stdout+test.stderr
    if test.returncode!=0 or not re.search(r'(?m)^Ran 25 tests in',log) or not re.search(r'(?m)^OK\s*$',log):
        raise RuntimeError('P2Y tests failed:\n'+log)
    # From here all imports are frozen Windows sources (original P2X/P2T/P2R/P2M/P2Q).
    sys.path[:0]=[str(p2x),str(p2r),str(p2t),str(p2o/'frozen_p2m_package')]
    from p2x_ingest import ingest_injected_archive, SOURCES
    from p2r_ingest_transform import extract_csv_bytes, read_column, fixed_slots, make_target
    from p2t_eval_core import Source as OldSource, evaluate_archives
    from lrsc_p2m.encoder import Encoder
    from lrsc_p2m.decoder import decode as portable_decode
    from p2q.run_p2q import choose
    from p2q.decoder import decode as comparator_decode
    from p2q.experiment import stable_error
    if tuple(SOURCES)!=SOURCE_IDS:
        raise RuntimeError('P2X source identity drift')
    mock=fixture_archives()
    report,rows,slots,streams=evaluate_mock_archives(
        mock,ingest=ingest_injected_archive,make_target=make_target,
        Encoder=Encoder,portable_decode=portable_decode,choose=choose,
        comparator_decode=comparator_decode,stable_error=stable_error)
    if (report['mock_slots'],report['valid'],report['excluded'],report['all_method_streams'],
        report['corruption_rejections'])!=(96,95,1,665,665):
        raise RuntimeError('Incorrect synthetic cross-layer coverage')
    # Cross-check corresponding records against the previously frozen P2T evaluator.
    prior_sources=tuple(OldSource(f.source_id,SOURCES[f.source_id][0],
         SOURCES[f.source_id][1],f.source_id+'.zip',f.blob) for f in mock)
    old,old_rows,old_slots,old_streams=evaluate_archives(
        prior_sources,Encoder=Encoder,portable_decode=portable_decode,choose=choose,
        comparator_decode=comparator_decode,stable_error=stable_error,
        extract_csv_bytes=extract_csv_bytes,read_column=read_column,
        fixed_slots=fixed_slots,make_target=make_target)
    if (old['source_slots'],old['valid_slots'],old['excluded_slots'],old['streams'])!=(96,95,1,665):
        raise RuntimeError('P2T independently replayed incompatible cases')
    if old['method_byte_totals']!=report['method_bytes']:
        raise RuntimeError('P2T/P2Y seven codec byte totals disagree')
    old_rows={(r['source'],int(r['index']),r['method']):r for r in old_rows}
    for r in rows:
        ref=old_rows.get((r['source'],r['slot'],r['method']))
        if (not ref or ref['sha256']!=r['stream_sha256'] or
            int(ref['encoded_bytes'])!=r['encoded_bytes'] or
            ref['relative_l2']!=r['relative_l2'] or
            streams[f"{r['source']}/{r['slot']:03d}/{r['method']}.bin"]!=
            old_streams[f"{r['source']}/{r['slot']:03d}/{r['method']}.bin"]):
            raise RuntimeError('P2T/P2Y bitstream replay mismatch')
    for r in slots:
        ref=next((x for x in old_slots if x['source']==r['source'] and x['index']==r['slot']),None)
        if not ref or (r['status']=='VALID')!=(ref['status']=='VALID'):
            raise RuntimeError('P2T/P2Y fixed-slot mismatch')
    # This checks only fixtures. Document genuine parser differences, do not paper over them.
    mismatches=[
       'P2X parses numeric -999 as finite; P2R read_column currently treats -999 as missing',
       'P2X records short/trailing unavailable fixed windows as excluded; P2R fixed_slots raises on insufficient rows',
       'P2X allows ZIP bodies up to 64 MiB, while the old P2R archive extractor caps at 50,000,000 bytes',
       'P2X allows expanded CSV up to 128 MiB; the old P2R extractor caps it at 100,000,000 bytes',
       'P2X independently parses strict CSV; future final runner should consume only P2X decoded slots then call frozen P2R make_target'
    ]
    report.update({
       'status':'P2Y_OFFLINE_INTEGRATED_95_VALID_1_EXCLUDED_NOT_FINAL',
       'p2t_independent_evaluator_byte_identical_streams':'665/665',
       'p2x_manifest_verified':'9/9','p2t_manifest_verified':'9/9',
       'p2r_manifest_verified':'8/8','p2q_locked_source_files':'10/10',
       'unit_tests':'25/25','source_data_type':'100% locally generated deterministic mock CSV archives',
       'runtime_versions':{'python':sys.version.split()[0],'numpy':np.__version__,
                           'zstandard':zstd_impl(),'platform':platform.platform()},
       'parser_semantic_differences_blocking_final_freeze':mismatches,
       'archive_get_attempts':0,'prospective_data_downloaded':False,
       'reserved_final_holdouts_touched':False,'final_preregistration_frozen':False,
       'next_gate':'P2Z unified frozen-slot semantics + complete end-to-end transport/analysis implementation review before separately authorized acquisition'})
    dest.mkdir(parents=True,exist_ok=False)
    for n in ('README.md','P2Y_PROTOCOL.md','P2Y_SOURCE_LOCK.json',
              'p2y_core.py','p2y_fixtures.py','p2y_stage.py','RUN_P2Y.ps1'):
        shutil.copy2(here/n,dest/n)
    shutil.copy2(here/'tests'/'test_p2y.py',dest/'test_p2y.py')
    csv_save(dest/'p2y_cases.csv',rows)
    csv_save(dest/'p2y_slots.csv',slots)
    (dest/'P2Y_REPORT.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    (dest/'P2Y_TESTS_CONSOLE.txt').write_text(log,encoding='utf-8')
    files=sorted(p for p in dest.iterdir() if p.is_file())
    if len(files)!=12:raise RuntimeError('Unexpected evidence-file count')
    (dest/'P2Y_EVIDENCE_SHA256.txt').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in files),encoding='utf-8')
    verify_manifest(dest,'P2Y_EVIDENCE_SHA256.txt',12)
    print(json.dumps({'status':report['status'],'P2X_evidence':'9/9',
        'P2T_evidence':'9/9','P2R_evidence':'8/8','P2Q_source_files':'10/10',
        'unit_tests':'25/25','fixed_mock_slots':96,
        'valid_mock_slots':95,'intentionally_excluded_mock_slots':1,
        'method_streams':'665/665', 'P2T_vs_P2Y_sha256_equal':'665/665',
        'corruption_rejections':'665/665','new_evidence':'12/12',
        'GET_attempts':0,'preregistration_frozen':False},indent=2))
    print('PASS: P2Y OFFLINE INTEGRATED MOCK EVALUATION; 665/665 STREAMS; EVIDENCE 12/12')
    print('BLOCKERS: 5 PARSER/PROTOCOL SEMANTIC DIFFERENCES MUST BE RECONCILED BEFORE FINAL FREEZE')
    print('PROSPECTIVE DATA: NOT DOWNLOADED | FINAL HOLDOUTS: UNTOUCHED')
    print('Results:',dest)

if __name__=='__main__':main()
