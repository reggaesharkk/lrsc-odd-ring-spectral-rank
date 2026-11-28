"""P2Q local development-only comparator benchmark. No network. No test holdouts.

Requires exactly the historical P2O (170 hashes) + P2P (5 hashes) source
snapshots and the original 96 development operator-output samples. Produces
one self-contained bitstream for each method/case and SHA256 evidence.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import platform
import re
import subprocess
import sys
import time
from pathlib import Path
import numpy as np
from p2q.decoder import decode as compare_decode
from p2q.encoder import dense, sparse_index
from p2q.experiment import baseline, generic_search, trial, stable_error, Tested, TOL
from p2q.zstd_backend import implementation as zstd_impl

ROOT = Path(__file__).resolve().parent.parent
DATA_HASH = '369f9149e367020fd5b9c8a1022f7fbf7a96586cd9f183b94e2e0bf745587168'
P2O_MANIFEST_HASH = '09d455d70458479db67a004d9046dc435f56fa130590a14248b03344db2797f6'
P2P_MANIFEST_HASH = '34e470523988b05443dbbdeba620838984fa06adfcf78a38f35b6c3ae828cfb2'
P2O_LOCK_HASH = '90c1245c9b2f392ecc2a1fc828ec67c08aa55804696af5d67140b4a90e5ee2dd'
P2O_SUMMARY_HASH = 'd56434c8334397a54b3f6c38318547cb337a7e46a3621568380d529025eb4c57'
P2P_SUMMARY_HASH = '0b2ffe23a0209e906edaa5fae232893d1c55005f23df510cace9353b4ee8bf0a'
SOURCE_ENCODER_HASH = '35d6f038792f2aa0af655c90e5aebd30d48dac1204452d767e602f4861873aff'
METHODS=('p2m_frozen','raw_fp64','raw_fp32','dense_fp16_zlib','dense_fp16_zstd','generic_identity_sparse','generic_support_matched')


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_manifest(folder: Path, name: str, n: int) -> int:
    m=folder/name
    if not m.is_file(): raise RuntimeError('Manifest missing: '+str(m))
    lines=m.read_text(encoding='utf-8-sig').splitlines()
    if len(lines)!=n: raise RuntimeError(f'Manifest {name} has {len(lines)} entries not {n}')
    seen=set(); base=folder.resolve()
    for line in lines:
        t=re.fullmatch(r'([a-fA-F0-9]{64})  ([^\r\n]+)',line)
        if not t: raise RuntimeError('Bad manifest entry '+line)
        digest,relative=t.groups()
        part=Path(relative.replace('\\','/'))
        if part.is_absolute() or '..' in part.parts or relative in seen:
            raise RuntimeError('Unsafe/duplicate path '+relative)
        seen.add(relative)
        path=(folder/part).resolve()
        if not path.is_relative_to(base) or not path.is_file() or sha(path).lower()!=digest.lower():
            raise RuntimeError('Missing/mismatched evidence '+relative)
    return len(seen)


def maybe_trial(y, name, create):
    try:
        return trial(y,name,create())
    except (OverflowError, ValueError):
        return None


def choose(y,portable):
    # Each standalone method has an explicit, guaranteed FP64 fallback.
    c64=maybe_trial(y,'raw_fp64',lambda: dense(y,0))
    if c64 is None or not c64.direct_pass:
        raise RuntimeError('Exact FP64 raw fallback is invalid')
    c32=maybe_trial(y,'raw_fp32',lambda: dense(y,1))
    c_zlib=maybe_trial(y,'dense_fp16_zlib',lambda: dense(y,2))
    c_zstd=maybe_trial(y,'dense_fp16_zstd',lambda: dense(y,3))
    c_identity=generic_search(y)

    # Generic matched-K control is granted the PREIMAGE codec's candidate K.
    # K alone is not free in its stream; its own 1-byte count is serialized.
    # Absent P2C index candidates are recorded explicitly, not treated as K=0.
    from lrsc_p2m.encoder import _p2c_index
    p2c_blob=_p2c_index(np.asarray(y,dtype=np.float64))
    k=None if p2c_blob is None else int(p2c_blob[8])
    c_matched=(maybe_trial(y,f'generic_identity_matched_K{k}',lambda: sparse_index(y,k))
               if k is not None else None)
    groups={
        'raw_fp64':baseline(y,'raw_fp64',c64,c32,c64),
        'raw_fp32':baseline(y,'raw_fp32',c32,c32,c64),
        'dense_fp16_zlib':baseline(y,'dense_fp16_zlib',c_zlib,c32,c64),
        'dense_fp16_zstd':baseline(y,'dense_fp16_zstd',c_zstd,c32,c64),
        'generic_identity_sparse':baseline(y,'generic_identity_sparse',c_identity,c32,c64),
        'generic_support_matched':baseline(y,'generic_support_matched',c_matched,c32,c64),
    }
    p=portable.encode(y)
    yhat=portable.decoder(p.blob)
    e=stable_error(y,yhat)
    if not math.isfinite(e) or e>TOL or abs(e-p.error)>1e-12:
        raise RuntimeError('Frozen P2M does not independently pass stable L2')
    groups['p2m_frozen']=Tested(p.mode,p.blob,e,True,False)
    for name,c in groups.items():
        if c.error>TOL or not math.isfinite(c.error) or not c.direct_pass and name=='p2m_frozen':
            raise RuntimeError('Method failed tolerance: '+name)
        decoded=portable.decoder(c.blob) if name=='p2m_frozen' else compare_decode(c.blob)
        check=stable_error(y,decoded)
        if not math.isfinite(check) or check>TOL or abs(check-c.error)>1e-12:
            raise RuntimeError('Independent decode/metric mismatch: '+name)
    direct={
        'p2m_frozen': True, 'raw_fp64': True,
        'raw_fp32': bool(c32 and c32.direct_pass),
        'dense_fp16_zlib': bool(c_zlib and c_zlib.direct_pass),
        'dense_fp16_zstd': bool(c_zstd and c_zstd.direct_pass),
        'generic_identity_sparse': bool(c_identity and c_identity.direct_pass),
        'generic_support_matched': bool(c_matched and c_matched.direct_pass),
    }
    return groups,direct,k


def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('--root',type=Path,required=True)
    a=arg.parse_args()
    root=a.root.resolve()
    basedir=root/'results'/'lrsc_operator_output_v3'
    p2o=basedir/'p2o_candidate_snapshot'
    p2p=basedir/'p2p_protocol_design'
    out=basedir/'p2q_comparator_development'
    dev=basedir/'p2_development'/'development_outputs.npy'
    if out.exists():raise RuntimeError('P2Q output exists; refusing overwrite')
    # Source gates before running any comparison or producing evidence.
    check_manifest(ROOT,'SHA256SUMS.txt',10)
    if sha(p2o/'P2O_SNAPSHOT_SHA256.txt')!=P2O_MANIFEST_HASH or sha(p2p/'P2P_EVIDENCE_SHA256.txt')!=P2P_MANIFEST_HASH:
        raise RuntimeError('Original P2O/P2P manifest digest mismatch')
    if check_manifest(p2o,'P2O_SNAPSHOT_SHA256.txt',170)!=170 or check_manifest(p2p,'P2P_EVIDENCE_SHA256.txt',5)!=5:
        raise RuntimeError('Prior evidence failed')
    if sha(p2o/'P2O_CANDIDATE_SOURCE_LOCK.json')!=P2O_LOCK_HASH or sha(p2o/'P2O_SUMMARY.json')!=P2O_SUMMARY_HASH:
        raise RuntimeError('P2O source-lock/summary mismatch')
    if sha(p2p/'P2P_STAGE_SUMMARY.json')!=P2P_SUMMARY_HASH:
        raise RuntimeError('P2P stage mismatch')
    lock=json.loads((p2o/'P2O_CANDIDATE_SOURCE_LOCK.json').read_text(encoding='utf-8-sig'))
    ps=json.loads((p2p/'P2P_STAGE_SUMMARY.json').read_text(encoding='utf-8-sig'))
    if (lock['status']!='P2O_CANDIDATE_SOURCE_SNAPSHOT_FROZEN_NOT_PRODUCTION'
        or lock['candidate_approved_for_production'] is not False
        or lock['frozen_source_sha256']['encoder']!=SOURCE_ENCODER_HASH
        or ps['final_preregistration_frozen'] is not False
        or ps['prospective_observations_downloaded_or_accessed_by_p2p'] is not False):
        raise RuntimeError('Frozen scientific contract mismatch')
    frozen=p2o/'frozen_p2m_package'
    if sha(frozen/'lrsc_p2m'/'encoder.py')!=SOURCE_ENCODER_HASH:
        raise RuntimeError('Frozen encoder hash mismatch')
    if not dev.is_file() or sha(dev)!=DATA_HASH:
        raise RuntimeError('Historical development data not found or SHA256 changed')
    vectors=np.load(dev,allow_pickle=False)
    if vectors.shape!=(96,99) or vectors.dtype!=np.float64 or not np.isfinite(vectors).all():
        raise RuntimeError('Unexpected development-only vector shape/type')
    # Mandatory zstd backend; cannot silently omit it.
    zstd_metadata=zstd_impl()
    sys.path.insert(0,str(frozen))
    from lrsc_p2m.encoder import Encoder
    from lrsc_p2m.decoder import decode as p2m_decode
    portable=Encoder()
    portable.decoder=p2m_decode
    # Tests are launched BEFORE making any output folder; independent Python process.
    test=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(ROOT/'tests'),'-p','test_p2q.py','-v'],
                        cwd=str(ROOT),capture_output=True,text=True)
    log=test.stdout+test.stderr
    print(log,flush=True)
    if test.returncode!=0 or not re.search(r'(?m)^Ran (\d+) tests? in ',log) or not re.search(r'(?m)^OK\s*$',log):
        raise RuntimeError('P2Q independent tests failed; no outputs created')
    tests=int(re.search(r'(?m)^Ran (\d+) tests? in ',log).group(1))
    out.mkdir(parents=True,exist_ok=False)
    (out/'unit_tests_console.txt').write_text(log,encoding='utf-8')
    (out/'winner_streams').mkdir()
    for method in METHODS:
        (out/'winner_streams'/method).mkdir()
    results=[]
    corruptions_rejected=0
    for i,y in enumerate(vectors):
        groups,direct,k=choose(y,portable)
        for method in METHODS:
            selected=groups[method]
            blob=selected.blob
            sfile=out/'winner_streams'/method/f'{i:03d}.bin'
            sfile.write_bytes(blob)
            # Each saved stream must reject one deliberate CRC mutation.
            bad=bytearray(blob); bad[-1] ^= 1
            try:
                if method=='p2m_frozen':
                    portable.decoder(bad)
                else:
                    compare_decode(bad)
            except (ValueError,TypeError,OverflowError):
                corruptions_rejected+=1
            else:
                raise RuntimeError(f'Corruption accepted: {method} window {i}')
            results.append({'index':i,'method':method,'mode':selected.label,
                            'encoded_bytes':len(blob),'relative_l2':format(selected.error,'.17g'),
                            'selected_from_direct_candidate':direct[method] and not selected.fallback,
                            'used_fallback':selected.fallback,
                            'source_matched_support_K':k if k is not None else '',
                            'sha256':hashlib.sha256(blob).hexdigest()})
        if (i+1)%24==0:print(f'P2Q development {i+1}/96 windows',flush=True)
    with (out/'p2q_cases.csv').open('w',newline='',encoding='utf-8') as fp:
        fields=list(results[0].keys()); w=csv.DictWriter(fp,fieldnames=fields);w.writeheader();w.writerows(results)
    totals={}
    for method in METHODS:
        sub=[r for r in results if r['method']==method]
        totals[method]={
            'cases':len(sub),
            'encoded_bytes':sum(int(r['encoded_bytes']) for r in sub),
            'selected_modes':{name:sum(1 for r in sub if r['mode']==name) for name in sorted({r['mode'] for r in sub})},
            'direct_candidate_valid':sum(r['selected_from_direct_candidate'] for r in sub),
            'fallback_cases':sum(r['used_fallback'] for r in sub),
            'maximum_relative_l2':max(float(r['relative_l2']) for r in sub),
        }
    summary={
        'status':'P2Q_COMPARATORS_DEVELOPMENT_ONLY_NOT_FINAL_PREREGISTRATION',
        'historical_development_cases':96,
        'source_data_sha256':DATA_HASH,
        'p2o_manifest_verified':170,
        'p2p_manifest_verified':5,
        'frozen_p2m_encoder_sha256':SOURCE_ENCODER_HASH,
        'zstd_backend':zstd_metadata,
        'python_version':sys.version.split()[0],
        'numpy_version':np.__version__,
        'platform':platform.platform(),
        'unit_tests_passed':tests,
        'binary_streams_saved':len(results),
        'corruption_rejections':corruptions_rejected,
        'target_tolerance':TOL,
        'methods':totals,
        'matched_sparse_control_limitation':'Generic identity-basis support K is borrowed from P2C inverse-Laplacian preimage candidate, where present. This is a control, not proof of LRSC-specific superiority. Different synthesis dictionary.',
        'prospective_source_observations_read':False,
        'final_holdouts_evaluated':0,
        'candidate_source_modified':False,
        'final_preregistration_frozen':False,
        'limits':['Reuses previously explored 96 development windows',
                  'No prospective data, no blind measurements, no timing claims',
                  'All baseline fallbacks serialized and counted',
                  'Zstd implementation/version recorded; reproducing exact zstd bytes across versions is not assumed'],
    }
    (out/'p2q_summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    files=[p for p in out.rglob('*') if p.is_file()]
    records=[(p.relative_to(out).as_posix(),sha(p)) for p in sorted(files)]
    (out/'P2Q_EVIDENCE_SHA256.txt').write_text(''.join(f'{h}  {name}\n' for name,h in records),encoding='utf-8')
    check_manifest(out,'P2Q_EVIDENCE_SHA256.txt',len(records))
    print(json.dumps({'status':summary['status'],'cases':96,'methods':len(METHODS),'saved_streams':len(results),
                      'tests':tests,'corruptions_rejected':corruptions_rejected,'evidence_hashes':len(records),'totals':{k:v['encoded_bytes'] for k,v in totals.items()},
                      'final_holdout_evaluated':0},indent=2),flush=True)
    print(f'PASS: P2Q development-only comparators; evidence {len(records)}/{len(records)}; results {out}',flush=True)

if __name__=='__main__':
    main()
