"""P2T: offline, fail-closed evaluation engine rehearsal; never opens prospective data."""
from __future__ import annotations
import argparse,csv,hashlib,json,os,platform,re,shutil,subprocess,sys
from pathlib import Path

BASE=Path('results/lrsc_operator_output_v3')
FUTURE=Path('future_work/lrsc_operator_output_v3')
LOCK={
 'p2o_manifest':'09d455d70458479db67a004d9046dc435f56fa130590a14248b03344db2797f6',
 'p2p_manifest':'34e470523988b05443dbbdeba620838984fa06adfcf78a38f35b6c3ae828cfb2',
 'p2r_manifest':'c28019e240e039fc97adc3051facdda22d8e2ae0f0508228cea8c913942cc351',
 'p2s_source_checks':'89be50b94b9c26e686faebc0b80a6853ab3f791448d9b2b4bae9dc25822bbba5',
 'p2s_cases':'06a71e34cd9fa82107d448296b67b403b5df04178e11701cd3ddad372d473480',
 'p2s_summary':'548954dab8562bf822c03af7355ffd907dc155144b5ac56517fb06fa2295c1f3',
 'p2s_runner':'304ac7714b8785c13fcb697c6aa81199f25187d5aba49818e8a7011d257c52a8',
 'p2r_ingest':'352dd34b0a51a1dc52f0a3aa53136e47947a4b1a643656ea0e6c739c41ebd62e',
 'p2m_encoder':'35d6f038792f2aa0af655c90e5aebd30d48dac1204452d767e602f4861873aff',
}

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def verify_files(base,manifest,count,manifest_hash=None):
    mf=base/manifest
    if not mf.is_file() or manifest_hash and sha(mf)!=manifest_hash:
        raise RuntimeError('Missing/mismatched evidence manifest: '+str(mf))
    lines=mf.read_text(encoding='utf-8-sig').splitlines()
    if len(lines)!=count:raise RuntimeError(f'Wrong manifest count: {mf}: {len(lines)}')
    seen=set();base=base.resolve()
    for line in lines:
        m=re.fullmatch(r'([0-9a-fA-F]{64})  ([^\r\n]+)',line)
        if not m:raise RuntimeError('Malformed evidence manifest record')
        digest,name=m.groups();name=name.replace('\\','/')
        rel=Path(name)
        if rel.is_absolute() or '..' in rel.parts or ':' in name or name in seen:
            raise RuntimeError('Unsafe or duplicate manifest entry: '+name)
        seen.add(name);target=(base/rel).resolve()
        if not target.is_relative_to(base) or not target.is_file() or sha(target)!=digest.lower():
            raise RuntimeError('Missing/changed evidence: '+name)
    return seen

def read_csv(path):
    with path.open('r',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def write_csv(path,rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    ap=argparse.ArgumentParser(description='P2T OFFLINE evaluation runner rehearsal, NOT preregistration')
    ap.add_argument('--root',type=Path,required=True)
    a=ap.parse_args();root=a.root.resolve();here=Path(__file__).resolve().parent
    if not (root/'project'/'.venv').is_dir():raise RuntimeError('Unexpected project root')
    verify_files(here,'SHA256SUMS.txt',7)
    base=root/BASE
    folder={k:base/v for k,v in {
        'p2o':'p2o_candidate_snapshot', 'p2p':'p2p_protocol_design',
        'p2q':'p2q_comparator_development','p2r':'p2r_preacquisition',
        'p2s':'p2s_synthetic_preflight'}.items()}
    out=base/'p2t_evaluator_dryrun'
    if out.exists():raise RuntimeError('Refusing overwrite: '+str(out))
    for tag,count,manifest,expected in (
        ('p2o',170,'P2O_SNAPSHOT_SHA256.txt',LOCK['p2o_manifest']),
        ('p2p',5,'P2P_EVIDENCE_SHA256.txt',LOCK['p2p_manifest']),
        ('p2q',675,'P2Q_EVIDENCE_SHA256.txt',None),
        ('p2r',8,'P2R_EVIDENCE_SHA256.txt',LOCK['p2r_manifest']),
        ('p2s',676,'P2S_EVIDENCE_SHA256.txt',None)):
        verify_files(folder[tag],manifest,count,expected)
    for path,key in ((folder['p2s']/'P2S_SOURCE_CHECKS.json','p2s_source_checks'),
                     (folder['p2s']/'p2s_synthetic_cases.csv','p2s_cases'),
                     (folder['p2s']/'p2s_synthetic_summary.json','p2s_summary'),
                     (folder['p2r']/'p2r_ingest_transform.py','p2r_ingest')):
        if sha(path)!=LOCK[key]:raise RuntimeError('Source/report SHA lock mismatch: '+str(path))
    frozen=folder['p2o']/'frozen_p2m_package'
    if sha(frozen/'lrsc_p2m'/'encoder.py')!=LOCK['p2m_encoder']:
        raise RuntimeError('Frozen encoder was modified')
    qsource=root/FUTURE/'comparator_p2q'
    verify_files(qsource,'SHA256SUMS.txt',10)
    p2s_work=root/FUTURE/'synthetic_p2s'
    if sha(p2s_work/'p2s_synthetic_runner.py')!=LOCK['p2s_runner']:
        raise RuntimeError('P2S fixture generator modified')
    p2s_summary=json.loads((folder['p2s']/'p2s_synthetic_summary.json').read_text('utf-8'))
    if (p2s_summary['status']!='P2S_SYNTHETIC_RUNNER_PREFLIGHT_NOT_FINAL_PREREGISTRATION'
        or p2s_summary['prospective_data_downloaded'] is not False
        or p2s_summary['reserved_final_holdouts_accessed'] is not False
        or p2s_summary['streams_saved']!=672):
        raise RuntimeError('P2S not an eligible synthetic-only reference')
    p2r_summary=json.loads((folder['p2r']/'P2R_STAGE_SUMMARY.json').read_text('utf-8'))
    if any(sha(qsource/n)!=d for n,d in p2r_summary['p2q_source_lock'].items()):
        raise RuntimeError('P2Q comparator source modified')
    # Check environment before any encode; same versions needed for byte-exact replay.
    import numpy as np
    sys.path.insert(0,str(qsource))
    from p2q.zstd_backend import implementation as zstd_impl
    if (sys.version.split()[0]!=p2s_summary['python_version'] or
        np.__version__!=p2s_summary['numpy_version'] or
        zstd_impl()!=p2s_summary['zstd_backend']):
        raise RuntimeError('Interpreter/NumPy/Zstd version drift; preserve and investigate')
    tests=subprocess.run([sys.executable,'-B','-m','unittest','discover',
            '-s',str(here/'tests'),'-p','test_p2t.py','-v'],
            cwd=str(here),capture_output=True,text=True,
            env={**os.environ,'PYTHONPATH':str(here)})
    testlog=tests.stdout+tests.stderr
    if tests.returncode or not re.search(r'(?m)^Ran 10 tests? in',testlog) or not re.search(r'(?m)^OK\s*$',testlog):
        raise RuntimeError('P2T synthetic unit tests failed:\n'+testlog)
    # Historical inputs are not opened. Imports are restricted to already-frozen
    # source code plus the deterministic P2S fixture generator.
    sys.path.insert(0,str(frozen));sys.path.insert(0,str(folder['p2r']));sys.path.insert(0,str(p2s_work))
    from lrsc_p2m.encoder import Encoder
    from lrsc_p2m.decoder import decode as portable_decode
    from p2q.run_p2q import choose
    from p2q.decoder import decode as comparator_decode
    from p2q.experiment import stable_error
    from p2r_ingest_transform import extract_csv_bytes,read_column,fixed_slots,make_target
    from p2s_synthetic_runner import fixture_archives
    from p2t_eval_core import Source,evaluate_archives
    fixtures=fixture_archives()
    sources=tuple(Source(fx.source_id,fx.member,fx.column,'synthetic_fixture.zip',fx.archive) for fx in fixtures)
    for fx in fixtures:
        if hashlib.sha256(fx.archive).hexdigest()!=p2s_summary['synthetic_archive_sha256'][fx.source_id]:
            raise RuntimeError('Synthetic fixture drift')
    summary,rows,slots,streams=evaluate_archives(sources,Encoder=Encoder,
        portable_decode=portable_decode,choose=choose,
        comparator_decode=comparator_decode,stable_error=stable_error,
        extract_csv_bytes=extract_csv_bytes,read_column=read_column,
        fixed_slots=fixed_slots,make_target=make_target)
    reference=read_csv(folder['p2s']/'p2s_synthetic_cases.csv')
    if len(reference)!=672 or len(rows)!=672 or len(slots)!=96 or summary['excluded_slots']!=0:
        raise RuntimeError('P2S synthetic replay coverage mismatch')
    for i,(new,old) in enumerate(zip(rows,reference)):
        if set(new)!=set(old) or any(str(new[k])!=old[k] for k in new):
            raise RuntimeError(f'P2T/P2S case mismatch at row {i}')
    if (summary['method_byte_totals']!=p2s_summary['method_byte_totals'] or
        summary['corruption_rejections']!=672 or summary['zero_target_slots']!=3):
        raise RuntimeError('P2T/P2S derived statistics mismatch')
    # Independently rehash each *newly* reproduced stream against historical P2S.
    archived_lines=(folder['p2s']/'P2S_EVIDENCE_SHA256.txt').read_text('utf-8-sig').splitlines()
    reference_hash=dict(line.split('  ',1)[::-1] for line in archived_lines)
    for rel,blob in streams.items():
        name='synthetic_streams/'+rel
        if reference_hash.get(name)!=hashlib.sha256(blob).hexdigest():
            raise RuntimeError('Re-encoded stream mismatch: '+name)
    # No 672 duplicate streams saved: the original P2S archive already retains them.
    out.mkdir(parents=True,exist_ok=False)
    for name in ['README.md','P2T_RUNNER_CONTRACT.json','P2T_PROTOCOL.md','p2t_eval_core.py','p2t_stage.py']:
        shutil.copy2(here/name,out/name)
    write_csv(out/'p2t_replay_cases.csv',rows)
    write_csv(out/'p2t_slot_status.csv',slots)
    summary.update({'p2s_streams_reproduced_byte_exact':672,'p2s_report_sha256':LOCK['p2s_summary'],
                    'prior_hashes_verified':{'P2O':170,'P2P':5,'P2Q':675,'P2R':8,'P2S':676},
                    'tests_passed':10,'python_version':sys.version.split()[0],
                    'numpy_version':np.__version__,'zstd_backend':zstd_impl(),
                    'candidate_modified':False,'prospective_data_downloaded':False,
                    'final_preregistration_frozen':False,'production_approved':False,
                    'next_gate':'P2U immutable UCI source-acquisition and finalized evaluation protocol review; no new observations accessed in P2T'})
    (out/'P2T_AUDIT.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    (out/'P2T_TESTS_CONSOLE.txt').write_text(testlog,encoding='utf-8')
    evidence=sorted(p for p in out.iterdir() if p.is_file())
    if len(evidence)!=9:raise RuntimeError('Incorrect new evidence count')
    (out/'P2T_EVIDENCE_SHA256.txt').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in evidence),encoding='utf-8')
    verify_files(out,'P2T_EVIDENCE_SHA256.txt',9)
    print(json.dumps({'status':summary['status'], 'tests':'10/10',
        'synthetic_targets':summary['source_slots'],
        'streams_reencoded_vs_P2S':'672/672',
        'corruption_rejections':summary['corruption_rejections'],
        'evidence_hashes':'9/9',
        'original_observations_accessed':False,
        'reserved_holdouts_accessed':False,
        'final_preregistration_frozen':False},indent=2))
    print('PASS: P2T OFFLINE EVALUATOR REPLAY 672/672; EVIDENCE 9/9')
    print('Prospective observations: NOT DOWNLOADED; final holdouts: UNTOUCHED')
    print('Results:',out)

if __name__=='__main__':main()
