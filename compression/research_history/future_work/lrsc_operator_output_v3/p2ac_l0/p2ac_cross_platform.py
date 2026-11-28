"""P2AC-L0: Offline Linux reproduction of archived Windows P2Y synthetic fixture streams.

No network calls, no real prospective data access, no holdout access, no source modification.
Compares complete binary SHA256; does not claim independent codec implementation.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from collections import Counter

EXPECTED_VERSION = ('3.12.10', '2.5.5', '0.25.0')
METHODS = ('p2m_frozen', 'raw_fp64', 'raw_fp32', 'dense_fp16_zlib',
           'dense_fp16_zstd', 'generic_identity_sparse', 'generic_support_matched')
EXPECTED_SOURCE_SHA = {
    'p2x_ingest.py':'028f04658a99882d2e739597910d46bc6fa41ca0831161eaa1979e8795a7ca5f',
    'p2r_ingest_transform.py':'352dd34b0a51a1dc52f0a3aa53136e47947a4b1a643656ea0e6c739c41ebd62e',
    'p2t_eval_core.py':'189f779e2eac4bce8330b11c307729667a8412accc90a7599cbffa9563ba2e48',
    'encoder.py':'35d6f038792f2aa0af655c90e5aebd30d48dac1204452d767e602f4861873aff',
}


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(folder, name, expected):
    folder=Path(folder).resolve(strict=True)
    mf=folder/name
    lines=mf.read_text(encoding='utf-8-sig').splitlines()
    if len(lines)!=expected:raise ValueError(f'Manifest count invalid {name}: {len(lines)}')
    seen=set()
    for line in lines:
        match=re.fullmatch(r'([0-9a-fA-F]{64})  ([^\r\n]+)', line)
        if not match:raise ValueError('Malformed manifest entry')
        sha,rel=match.groups()
        # P2AB contains nested artificial raw_captures; all paths must be safe.
        if (not re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*',rel)
            or '..' in Path(rel).parts or Path(rel).is_absolute()):
            raise ValueError('Unsafe manifest filename')
        if rel in seen:raise ValueError('Duplicate manifest entry')
        seen.add(rel)
        target=(folder/rel).resolve(strict=True)
        if not target.is_relative_to(folder) or not target.is_file() or digest(target)!=sha.lower():
            raise ValueError(f'Manifest content mismatch: {rel}')
    return len(seen)


def compare_records(expected_rows,actual_rows):
    def key(r):return (r['source'],int(r['slot']),r['method'])
    expected={}
    for r in expected_rows:
        k=key(r)
        if k in expected:raise ValueError('Duplicate Windows reference key')
        expected[k]=r
    actual={}
    for r in actual_rows:
        k=key(r)
        if k in actual:raise ValueError('Duplicate Linux generated key')
        actual[k]=r
    if len(expected)!=665 or len(actual)!=665 or set(expected)!=set(actual):
        raise ValueError('Case population mismatch or missing seven-mode coverage')
    differences=[]
    for k,r in actual.items():
        ref=expected[k]
        for field in ('start_row','encoded_bytes','stream_sha256','label','support_k'):
            if str(r[field])!=str(ref[field]):
                differences.append({'source':k[0],'slot':k[1],'method':k[2],
                                    'field':field,'windows':ref[field],'linux':r[field]})
        for field in ('fallback','direct_valid'):
            if str(r[field]).lower()!=str(ref[field]).lower():
                differences.append({'source':k[0],'slot':k[1],'method':k[2],
                                    'field':field,'windows':ref[field],'linux':r[field]})
        err=float(r['relative_l2']);e2=float(ref['relative_l2'])
        if not math.isfinite(err) or not math.isfinite(e2) or not 0<=err<=0.001 or abs(err-e2)>1e-12:
            differences.append({'source':k[0],'slot':k[1],'method':k[2],
                                'field':'relative_l2','windows':ref['relative_l2'],'linux':r['relative_l2']})
    return differences


def slots_agree(windows,linux):
    def index(rows):
        out={}
        for r in rows:
            k=(r['source'],int(r['slot']))
            if k in out:raise ValueError('Duplicate slot key')
            out[k]=r
        return out
    w=index(windows);l=index(linux)
    if len(w)!=96 or len(l)!=96 or set(w)!=set(l):return False
    for key,ref in w.items():
        r=l[key]
        for field in ('start_row','status','invalid_values','missing_rows','p2m_bytes','dense_zlib_bytes','saved_bytes','zero_target'):
            if str(ref[field]).lower()!=str(r[field]).lower():return False
    return True


def to_csv(path,rows):
    if not rows:raise ValueError('No rows to serialize')
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def run(root,out):
    root=Path(root).resolve(strict=True)
    out=Path(out).expanduser()
    if out.exists():raise ValueError('Output exists; refusing overwrite: '+str(out))
    base=root/'results/lrsc_operator_output_v3'
    future=root/'future_work/lrsc_operator_output_v3'
    p2y=base/'p2y_integrated_mock';p2x=base/'p2x_ingestion_preflight'
    p2r=base/'p2r_preacquisition';p2t=base/'p2t_evaluator_dryrun'
    p2ab=base/'p2ab_transport_dryrun';p2o=base/'p2o_candidate_snapshot'
    qsource=future/'comparator_p2q'
    for folder,name,num in ((p2y,'P2Y_EVIDENCE_SHA256.txt',12),
                            (p2x,'P2X_EVIDENCE_SHA256.txt',9),
                            (p2r,'P2R_EVIDENCE_SHA256.txt',8),
                            (p2t,'P2T_EVIDENCE_SHA256.txt',9),
                            (p2ab,'P2AB_EVIDENCE_SHA256.txt',20)):
        verify_manifest(folder,name,num)
    srcs={
      'p2x_ingest.py':p2x/'p2x_ingest.py',
      'p2r_ingest_transform.py':p2r/'p2r_ingest_transform.py',
      'p2t_eval_core.py':p2t/'p2t_eval_core.py',
      'encoder.py':p2o/'frozen_p2m_package/lrsc_p2m/encoder.py'}
    for name,file in srcs.items():
        if digest(file)!=EXPECTED_SOURCE_SHA[name]:raise ValueError('Pinned source drift: '+name)
    p2r_report=json.loads((p2r/'P2R_STAGE_SUMMARY.json').read_text(encoding='utf-8'))
    p2q_locks=p2r_report['p2q_source_lock']
    if len(p2q_locks)!=10:raise ValueError('P2Q source lock count drift')
    for name,expected in p2q_locks.items():
        if digest(qsource/name)!=expected:raise ValueError('P2Q source drift '+name)
    import numpy as np
    import zstandard
    if (sys.version.split()[0],np.__version__,zstandard.__version__)!=EXPECTED_VERSION:
        raise ValueError('Ubuntu venv versions differ from archived Windows')
    # Import only checked/frozen Python modules; generated source data is 100% synthetic.
    for path in (str(p2y),str(p2x),str(p2r),str(p2t),str(qsource),
                 str(p2o/'frozen_p2m_package')):
        if path not in sys.path:sys.path.insert(0,path)
    from p2y_fixtures import fixture_archives
    from p2y_core import evaluate_mock_archives
    from p2x_ingest import ingest_injected_archive
    from p2r_ingest_transform import make_target
    from lrsc_p2m.encoder import Encoder
    from lrsc_p2m.decoder import decode as p2m_decode
    from p2q.run_p2q import choose
    from p2q.decoder import decode as comparator_decode
    from p2q.experiment import stable_error
    report,rows,slots,streams=evaluate_mock_archives(
        fixture_archives(),ingest=ingest_injected_archive,make_target=make_target,
        Encoder=Encoder,portable_decode=p2m_decode,choose=choose,
        comparator_decode=comparator_decode,stable_error=stable_error)
    if len(streams)!=665 or len(rows)!=665 or len(slots)!=96 or \
       report['valid']!=95 or report['excluded']!=1 or report['corruption_rejections']!=665:
        raise ValueError('Synthetic replay coverage drift')
    with (p2y/'p2y_cases.csv').open(newline='',encoding='utf-8-sig') as f:old_rows=list(csv.DictReader(f))
    with (p2y/'p2y_slots.csv').open(newline='',encoding='utf-8-sig') as f:old_slots=list(csv.DictReader(f))
    mismatches=compare_records(old_rows,rows)
    if not slots_agree(old_slots,slots):mismatches.append({'field':'slots','windows':'96 canonical','linux':'DRIFT'})
    original=json.loads((p2y/'P2Y_REPORT.json').read_text(encoding='utf-8'))
    if original['method_bytes']!=report['method_bytes']:
        mismatches.append({'field':'method_bytes','windows':original['method_bytes'],'linux':report['method_bytes']})
    if any(d['field']=='stream_sha256' for d in mismatches):
        status='CROSS_PLATFORM_STREAM_HASH_DIFFERENCES'
    elif mismatches:status='CROSS_PLATFORM_METADATA_DIFFERENCES'
    else:status='CROSS_PLATFORM_665_STREAMS_MATCH'
    out.mkdir(parents=True,exist_ok=False)
    to_csv(out/'p2ac_linux_cases.csv',rows)
    to_csv(out/'p2ac_linux_slots.csv',slots)
    (out/'p2ac_differences.json').write_text(json.dumps(mismatches,indent=2)+'\n',encoding='utf-8')
    summary={
      'status':status,'reference':'P2Y Windows archival synthetic fixtures only',
      'windows_665_rows_verified':len(old_rows),'linux_streams_encoded_decoded':len(streams),
      'linux_corruption_rejections':report['corruption_rejections'],
      'linux_slots':len(slots),'linux_valid':report['valid'],'linux_excluded':report['excluded'],
      'windows_linux_record_differences':len(mismatches),
      'linux_method_bytes':report['method_bytes'],
      'windows_method_bytes':original['method_bytes'],
      'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,
                 'zstandard':zstandard.__version__},
      'p2q_pinned_source_files_verified':10,
      'p2ab_manifest_verified':20,'p2y_manifest_verified':12,
      'prospective_network_requests':0,'historical_holdouts_read':False,
      'preregistration_frozen':False,'production_ready':False,
      'limits':['Linux uses frozen shared encoder/decoder algorithms, not independent reimplementation',
                'P2Y fixture data are artificial, not fresh real-world measurements',
                'Matching package versions do not establish matching native library builds',
                'This does not implement real bounded HTTPS acquisition or final preregistration']}
    (out/'P2AC_L0_SUMMARY.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    paths=sorted(p for p in out.iterdir() if p.is_file())
    (out/'P2AC_L0_EVIDENCE_SHA256.txt').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in paths),encoding='utf-8')
    verify_manifest(out,'P2AC_L0_EVIDENCE_SHA256.txt',len(paths))
    print(json.dumps(summary,indent=2))
    print('RESULT:',status,'EVIDENCE',str(len(paths))+'/'+str(len(paths)))
    print('Output:',out)
    return not mismatches


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True,help='Mounted D drive workspace, e.g. /mnt/d/2111')
    parser.add_argument('--out',required=True,help='New writable Linux HOME output directory')
    args=parser.parse_args()
    try:match=run(args.root,args.out)
    except Exception as e:
        print('FAIL:',type(e).__name__,str(e),file=sys.stderr)
        raise SystemExit(1)
    if not match:raise SystemExit(2)

if __name__=='__main__':main()
