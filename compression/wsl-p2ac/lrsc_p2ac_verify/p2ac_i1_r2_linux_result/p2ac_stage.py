"""P2AC-I1-R2 Windows symlink-test correction; P2Q lock offline synthetic transport->parse->transform->seven-codec runner.

NO network, NO acquisition permission, NO historical reserved holdout access.
All preceding frozen research sources and evidence are read-only.
"""
from __future__ import annotations
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
BASE=Path('results/lrsc_operator_output_v3')
FUTURE=Path('future_work/lrsc_operator_output_v3')
PYTHON='3.12.10'
NUMPY='2.5.5'
ZSTANDARD='0.25.0'


def digest(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for part in iter(lambda:f.read(1024*1024),b''):h.update(part)
    return h.hexdigest()


def check_manifest(folder,name,count):
    folder=Path(folder).resolve(strict=True)
    lines=(folder/name).read_text(encoding='utf-8-sig').splitlines()
    if len(lines)!=count:raise ValueError(f'Expected {count} entries in {name}; got {len(lines)}')
    seen=set()
    for line in lines:
        m=re.fullmatch(r'([0-9a-fA-F]{64})  ([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)',line)
        if m is None:raise ValueError('Invalid manifest syntax')
        hexd,rel=m.groups()
        if rel in seen or '..' in Path(rel).parts or rel.startswith('.'):
            raise ValueError('Unsafe or duplicated manifest entry')
        seen.add(rel)
        path=(folder/rel).resolve(strict=True)
        if not path.is_relative_to(folder) or not path.is_file() or digest(path)!=hexd.lower():
            raise ValueError('Manifest file changed: '+rel)
    return len(seen)


def check(path,hexdigest):
    if digest(path)!=hexdigest.lower():raise ValueError('Frozen source drift: '+str(path))


def write_csv(path,records):
    if not records:raise ValueError('Cannot write empty CSV')
    with Path(path).open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)



def validate_p2q_source_lock(qlock, qsrc):
    """Verify exactly ten pinned P2Q sources with safe relative POSIX paths.

    P2R's authentic lock includes e.g. p2q/decoder.py and tests/test_p2q.py.
    No path substitution, symlink escapes, hashes or source rewrites are allowed.
    """
    if not isinstance(qlock,dict) or len(qlock)!=10:
        raise ValueError('P2Q source lock format invalid')
    base=Path(qsrc).resolve(strict=True)
    for rel, hexdigest in qlock.items():
        if (not isinstance(rel,str)
                or re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*',rel) is None
                or any(part in ('.','..') or part.startswith('.') for part in rel.split('/'))
                or not isinstance(hexdigest,str)
                or re.fullmatch(r'[0-9a-fA-F]{64}',hexdigest) is None):
            raise ValueError('P2Q source lock format invalid')
        target=(base.joinpath(*rel.split('/'))).resolve(strict=True)
        if not target.is_relative_to(base) or not target.is_file():
            raise ValueError('P2Q source escaped verified root: '+rel)
        check(target,hexdigest)
    return len(qlock)


def verify_previous(root):
    base=root/BASE;future=root/FUTURE
    folders={
        'P2X':(base/'p2x_ingestion_preflight','P2X_EVIDENCE_SHA256.txt',9),
        'P2R':(base/'p2r_preacquisition','P2R_EVIDENCE_SHA256.txt',8),
        'P2T':(base/'p2t_evaluator_dryrun','P2T_EVIDENCE_SHA256.txt',9),
        'P2Y':(base/'p2y_integrated_mock','P2Y_EVIDENCE_SHA256.txt',12),
        'P2AB':(base/'p2ab_transport_dryrun','P2AB_EVIDENCE_SHA256.txt',20),
    }
    verified={name:check_manifest(*args) for name,args in folders.items()}
    pins=json.loads((HERE/'PINNED_COMPONENT_SHA256.json').read_text('utf-8'))
    p2x=folders['P2X'][0];p2r=folders['P2R'][0];p2t=folders['P2T'][0];p2y=folders['P2Y'][0]
    p2o=base/'p2o_candidate_snapshot'
    qsrc=future/'comparator_p2q'
    targets={
        'p2x_ingest.py':p2x/'p2x_ingest.py',
        'p2r_ingest_transform.py':p2r/'p2r_ingest_transform.py',
        'p2t_eval_core.py':p2t/'p2t_eval_core.py',
        'p2y_core.py':p2y/'p2y_core.py',
        'p2y_fixtures.py':p2y/'p2y_fixtures.py',
        'p2m_encoder.py':p2o/'frozen_p2m_package/lrsc_p2m/encoder.py',
        'p2y_cases.csv':p2y/'p2y_cases.csv',
        'p2y_slots.csv':p2y/'p2y_slots.csv',
        'P2Y_REPORT.json':p2y/'P2Y_REPORT.json',
    }
    if set(pins)!=set(targets):raise RuntimeError('Source pin identities drifted')
    for name,path in targets.items():check(path,pins[name])
    qlock=json.loads((p2r/'P2R_STAGE_SUMMARY.json').read_text('utf-8'))['p2q_source_lock']
    validate_p2q_source_lock(qlock,qsrc)
    return {n:d[0] for n,d in folders.items()},qsrc,p2o,verified


def check_runtime(root):
    import numpy as np
    import zstandard as zstd
    if (sys.version.split()[0],np.__version__,zstd.__version__)!=(PYTHON,NUMPY,ZSTANDARD):
        raise ValueError(f'Wrong runtime: {sys.version.split()[0]}, {np.__version__}, {zstd.__version__}')


def run_tests(p2x):
    env={**os.environ,'PYTHONPATH':os.pathsep.join([str(HERE),str(p2x)])}
    p=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(HERE/'tests'),
        '-p','test_*.py','-v'],cwd=str(HERE),env=env,capture_output=True,text=True)
    log=p.stdout+p.stderr
    if p.returncode or 'Ran 71 tests' not in log or not re.search(r'(?m)^OK\s*$',log):
        raise RuntimeError('P2AC unit tests failed:\n'+log[-2000:])
    return log


class SyntheticResponse:
    """Injected complete artificial body: NEVER issues HEAD or GET."""
    def __init__(self,body,source):
        self.body=body;self.pos=0;self.status=200
        from p2ac_transport import SOURCE_URLS
        self.url=SOURCE_URLS[source]
    def getheaders(self):return [('Content-Length',str(len(self.body)))]
    def read(self,n):
        if self.pos>=len(self.body):return b''
        k=min(n,3072,len(self.body)-self.pos)
        data=self.body[self.pos:self.pos+k];self.pos+=k;return data


def run(root,out):
    root=Path(root).resolve(strict=True)
    out=Path(out).expanduser()
    if out.exists() or out.is_symlink():raise FileExistsError('P2AC output exists; refusing overwrite')
    check_manifest(HERE,'SHA256SUMS.txt',13)
    dirs,qsrc,p2o,prior=verify_previous(root)
    check_runtime(root)
    tests=run_tests(dirs['P2X'])
    for path in (HERE,dirs['P2X'],dirs['P2R'],dirs['P2Y'],qsrc,
                 p2o/'frozen_p2m_package'):
        if str(path) not in sys.path:sys.path.insert(0,str(path))
    import numpy as np
    import p2x_ingest as x
    import p2ac_policy as policy
    import p2ac_scoring as scoring
    import p2ac_transport as custody
    from p2r_ingest_transform import make_target
    from p2y_fixtures import fixture_archives
    from p2y_core import Archive, evaluate_mock_archives
    from lrsc_p2m.encoder import Encoder
    from lrsc_p2m.decoder import decode as portable_decode
    from p2q.run_p2q import choose
    from p2q.decoder import decode as comparator_decode
    from p2q.experiment import stable_error

    fixtures=fixture_archives()
    if len(fixtures)!=3 or tuple(f.source_id for f in fixtures)!=policy.SOURCES:
        raise ValueError('P2Y fixture source order invalid')
    # Every record is synthetic. Prepare work under a NEW temporary directory.
    out.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(dir=out.parent,prefix='.p2ac-pending-'))
    try:
        capture_root=temp/'synthetic_captures'
        receipts=[];archives=[];target_hashes=[]
        for item in fixtures:
            receipt=custody.capture_injected(item.source_id,SyntheticResponse(item.blob,item.source_id),
                capture_root,validate_archive=lambda blob,source:policy.ingest_exact(blob,source,p2x=x))
            if receipt['sha256']!=sha256(item.blob).hexdigest():raise ValueError('Fixture receipt hash mismatch')
            receipts.append(receipt)
            captured=(capture_root/item.source_id/'archive.zip').read_bytes()
            archives.append(Archive(item.source_id,captured))
            audit=policy.ingest_exact(captured,item.source_id,p2x=x)
            for slot in audit['slots']:
                if slot['status']=='VALID':
                    y=np.asarray(make_target(slot['values']),dtype=np.float64)
                    if y.shape!=(99,) or not np.isfinite(y).all():raise ValueError('Malformed derived output')
                    h=sha256(y.tobytes()).hexdigest()
                else:h=''
                target_hashes.append({'source':item.source_id,'slot':slot['slot'],
                    'start_row':slot['start_row'],'status':slot['status'],
                    'invalid_values':slot['invalid_values'],'target_sha256':h})
        report,rows,slots,streams=evaluate_mock_archives(tuple(archives),
            ingest=lambda blob,sid:policy.ingest_exact(blob,sid,p2x=x),
            make_target=make_target,Encoder=Encoder,portable_decode=portable_decode,
            choose=choose,comparator_decode=comparator_decode,stable_error=stable_error)
        if report['valid']!=95 or report['excluded']!=1 or len(rows)!=665 or report['corruption_rejections']!=665:
            raise ValueError('Unexpected regression count')
        reference=list(csv.DictReader((dirs['P2Y']/'p2y_cases.csv').open('r',newline='',encoding='utf-8-sig')))
        if len(reference)!=665:raise ValueError('Old P2Y population incomplete')
        expected={(r['source'],int(r['slot']),r['method']):r for r in reference}
        if len(expected)!=665:raise ValueError('Old P2Y keys duplicate')
        for r in rows:
            old=expected.get((r['source'],r['slot'],r['method']))
            if old is None or any(str(old[k])!=str(r[k]) for k in
                    ('stream_sha256','encoded_bytes','relative_l2','label','support_k')):
                raise ValueError('New parser changes P2Y fixture stream output')
        old_slots=list(csv.DictReader((dirs['P2Y']/'p2y_slots.csv').open('r',newline='',encoding='utf-8-sig')))
        if len(old_slots)!=96 or any(str(a[k]).lower()!=str(b[k]).lower() for a,b in zip(old_slots,slots)
                                     for k in ('source','slot','start_row','status','invalid_values','missing_rows')):
            raise ValueError('Original slot population changed')
        metrics=scoring.summarize(rows,slots)
        if metrics['primary_saved_bytes']!=569 or metrics['serialized_bytes_by_method']!=report['method_bytes']:
            raise ValueError('Scoring disagreement')
        write_csv(temp/'p2ac_cases.csv',rows)
        write_csv(temp/'p2ac_slots.csv',slots)
        write_csv(temp/'p2ac_target_sha256.csv',target_hashes)
        (temp/'P2AC_SUMMARY.json').write_text(json.dumps({
            'status':'P2AC_I1_R2_COMPLETE_SYNTHETIC_INTEGRATION_NOT_FINAL',
            'tests':'71/71','prior_evidence_manifest_verified':prior,
            'source_hashes_verified':9,'p2q_source_files_verified':10,
            'synthetic_captures':'3/3','fixed_slots':'96/96',
            'valid_slots':95,'excluded_slots':1,'codec_streams':'665/665',
            'p2y_sha256_replayed':'665/665','corruption_rejections':'665/665',
            'source_domains':'exact decimal nonnegative integer, max 2^53 - 1',
            'sentinel_policy':'-999 and -99.99 excluded, not independently approved',
            'python':PYTHON,'numpy':NUMPY,'zstandard':ZSTANDARD,
            'GET_requests':0,'HEAD_requests':0,'historical_holdouts_accessed':False,
            'preregistration_frozen':False,'production_approved':False,
            'windows_symlink_test':'native when permitted; WinError 1314 uses simulated is_symlink predicate',
            'remaining_blockers':[
              'Independent scientific signoff on sentinels, units and exact-decimal source domains',
              'Complete live HTTPS acquisition implementation and security review; disabled in this package',
              'Independent implementation-level decoder audit and native-library fingerprints',
              'Fully version-locked prospective protocol and selection/overhead/inference rules',
              'Explicit authorized first acquisition AFTER protocol freeze'],
        },sort_keys=True,indent=2)+'\n',encoding='utf-8')
        (temp/'P2AC_METRICS.json').write_text(json.dumps(metrics,sort_keys=True,indent=2)+'\n',encoding='utf-8')
        (temp/'P2AC_CAPTURE_LEDGER.json').write_text(json.dumps(receipts,sort_keys=True,indent=2)+'\n',encoding='utf-8')
        (temp/'P2AC_TESTS_CONSOLE.txt').write_text(tests,encoding='utf-8')
        source_files=['README.md','P2AC_PROTOCOL_DRAFT.md','P2AC_CONTRACT_DRAFT.json',
              'PINNED_COMPONENT_SHA256.json','p2ac_policy.py','p2ac_transport.py',
              'p2ac_scoring.py','p2ac_stage.py','RUN_P2AC.ps1','RUN_P2AC_UBUNTU.sh']
        for name in source_files:shutil.copy2(HERE/name,temp/name)
        (temp/'test_p2ac.py').write_bytes((HERE/'tests/test_p2ac.py').read_bytes())
        (temp/'test_scoring.py').write_bytes((HERE/'tests/test_scoring.py').read_bytes())
        (temp/'test_source_lock.py').write_bytes((HERE/'tests/test_source_lock.py').read_bytes())
        evidence=sorted(f for f in temp.rglob('*') if f.is_file() and f.name!='P2AC_EVIDENCE_SHA256.txt')
        (temp/'P2AC_EVIDENCE_SHA256.txt').write_text(''.join(f'{digest(f)}  {f.relative_to(temp).as_posix()}\n'
             for f in evidence),encoding='utf-8')
        verified=check_manifest(temp,'P2AC_EVIDENCE_SHA256.txt',len(evidence))
        if out.exists():raise FileExistsError('Output appeared during run')
        os.rename(temp,out);temp=None
        print(json.dumps({'status':'P2AC-I1-R2 OFFLINE SYNTHETIC INTEGRATION PASSED',
            'tests':'71/71','streams':'665/665','slots':'96/96','evidence':f'{verified}/{verified}',
            'historical_holdouts':'UNTOUCHED','real_GET_requests':0,
            'preregistration_frozen':False},indent=2))
        print(f'PASS: P2AC-I1-R2 OFFLINE FULL PIPELINE; TESTS 71/71; STREAMS 665/665; EVIDENCE {verified}/{verified}')
        print('NOT FINAL: LIVE ACQUISITION DISABLED | NO NEW OBSERVATIONS | NO HOLDOUTS')
        print('Results:',out)
    finally:
        if temp is not None and temp.exists():shutil.rmtree(temp)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',required=True)
    ap.add_argument('--out',default=None)
    args=ap.parse_args()
    root=Path(args.root)
    output=Path(args.out) if args.out else root/BASE/'p2ac_i1_r2_integrated_offline'
    run(root,output)

if __name__=='__main__':main()
