"""Read-only original P5 model + pinned original development array only.

Usage: python -B p6_stage.py --root D:\\2111 --package <P6 package> --out <new directory>
No network or final holdouts; refusing any output overwrite.
"""
from __future__ import annotations
import argparse,csv,hashlib,importlib.util,json,os,platform,sys,tempfile
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from p6_codec import TOLERANCE,vector,split,relerr,winner,basis50,MODE_CHANNEL,HEADER

ROOT_REL='results/lrsc_operator_output_v3/p2_development'
EXPECTED={'development_outputs.npy':'369f9149e367020fd5b9c8a1022f7fbf7a96586cd9f183b94e2e0bf745587168',
          'development_index.json':'4da31d575e36f975545c6fb5aa1399f1e6fa990e7ee5a804e906b6700ec7ecba'}
MODELS={1:'lrsc_masked',2:'orbit_shift_control',3:'fourier_control'}

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for buf in iter(lambda:f.read(2**20),b''):h.update(buf)
    return h.hexdigest()

def check_manifest(folder):
    lines=(folder/'SHA256SUMS.txt').read_text(encoding='utf-8-sig').splitlines()
    signed={}
    for line in lines:
        if not line.strip():continue
        digest,rel=line.split('  ',1)
        if rel in signed or '/' in rel or '\\' in rel or '..' in rel or not (len(digest)==64 and all(c in '0123456789abcdef' for c in digest.lower())):
            raise ValueError('noncanonical or unsafe P5 manifest')
        signed[rel]=digest.lower()
    if 'lrsc_p5_model.py' not in signed:
        raise ValueError('P5 model is not pinned in its historical manifest')
    for rel,digest in signed.items():
        path=folder/rel
        if not path.is_file() or sha(path)!=digest:
            raise ValueError(f'P5 historical manifest entry differs: {rel}')
    return signed['lrsc_p5_model.py']

def verify_inputs(root):
    p=root/ROOT_REL
    for name,digest in EXPECTED.items():
        if not (p/name).is_file() or sha(p/name)!=digest:
            raise ValueError(f'original development input checksum failed: {name}')
    idx=json.loads((p/'development_index.json').read_text(encoding='utf-8-sig'))
    rows=idx['rows']
    y=np.load(p/'development_outputs.npy',allow_pickle=False)
    if y.shape!=(96,99) or y.dtype!=np.dtype('float64') or len(rows)!=96 or idx.get('dataset_sha256')!=EXPECTED['development_outputs.npy']:
        raise ValueError('development input shape or metadata mismatch')
    for i,(row,vec) in enumerate(zip(rows,y)):
        if row['index']!=i or hashlib.sha256(vec.tobytes()).hexdigest()!=row['output_sha256']:
            raise ValueError('source vector row hash mismatch')
        vector(vec)
    return y,rows

def read_p5(folder):
    digest=check_manifest(folder)
    spec=importlib.util.spec_from_file_location('lrsc_p5_model',folder/'lrsc_p5_model.py')
    if spec is None or spec.loader is None:raise ValueError('model import unavailable')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod,'dictionary'):raise ValueError('original P5 dictionary() not present')
    models={}
    for mid in MODELS:
        a=mod.dictionary(mid)
        basis50(a)
        models[mid]=np.asarray(a,dtype=np.float64)
    return digest,models

def verify_p6_package(package):
    manifest=package/'SHA256SUMS.txt'
    if not manifest.is_file():raise ValueError('P6 package manifest missing')
    checked={}
    for line in manifest.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():continue
        digest,name=line.split('  ',1)
        if name in checked or '/' in name or "\\" in name or '..' in name:
            raise ValueError('unsafe/duplicate P6 manifest entry')
        target=package/name
        if not target.is_file() or sha(target)!=digest.lower():
            raise ValueError(f'P6 package source hash mismatch: {name}')
        checked[name]=digest
    essential={'p6_codec.py','p6_stage.py','test_p6_codec.py','RUN_P6_WINDOWS.ps1','RUN_P6_UBUNTU.sh'}
    if not essential.issubset(checked):raise ValueError('P6 required files missing from manifest')
    actual={p.name for p in package.iterdir() if p.is_file() and p.name!='SHA256SUMS.txt'}
    if actual != set(checked):raise ValueError('P6 unpinned added files in package')
    return len(checked)

def run(root,package,out,p5):
    if not package.is_dir() or out.exists():raise ValueError('package missing or result folder already exists')
    package_count=verify_p6_package(package)
    y,rows=verify_inputs(root)
    modelhash,models=read_p5(p5)
    policy_totals=Counter();wins=defaultdict(Counter);paired=defaultdict(Counter)
    details=[]
    model_stats=defaultdict(Counter)
    for i,vec in enumerate(y):
        common=winner(vec)
        per={}
        for mid,name in MODELS.items():
            r=winner(vec,models,mid)
            per[name]=r
            policy_totals[name]+=r['nbytes']
            wins[name][r['mode']]+=1
            model_stats[name]['attempted_windows']+=1
            if r['mode'].startswith('p5_channel_'):model_stats[name]['channel_selected']+=1
        for name in ('orbit_shift_control','fourier_control'):
            a=per['lrsc_masked']['nbytes'];b=per[name]['nbytes']
            key=('lrsc_smaller' if a<b else 'control_smaller' if b<a else 'equal')
            paired[name][key]+=1
        e,o=split(vec)
        details.append({'index':i,'family':rows[i]['family'],'seed':rows[i]['seed'],
          'odd_energy_fraction':format(float(np.linalg.norm(o)*np.sqrt(2)/np.linalg.norm(vec)),'.17g'),
          'shared_best_mode':common['mode'],'shared_best_bytes':common['nbytes'],
          **{f'{name}_{field}':value for name,r in per.items() for field,value in {
          'mode':r['mode'],'bytes':r['nbytes'],'relerr':format(r['relerr'],'.17g'),'stream_sha256':r['sha256']}.items()}})
    out.mkdir(parents=True,exist_ok=False)
    keys=list(details[0])
    with (out/'P6_CASES.csv').open('w',encoding='utf-8',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=keys,lineterminator='\n');wr.writeheader();wr.writerows(details)
    shared=sum(int(r['shared_best_bytes']) for r in details)
    report={
      'status':'P6_DEVELOPMENT_ONLY_EVEN_ODD_MATCHED_FALLBACK_NOT_PREREGISTERED',
      'development_vectors':96,'sample_size':99,'relative_l2_tolerance':TOLERANCE,
      'source_file_sha256':EXPECTED['development_outputs.npy'],
      'source_index_sha256':EXPECTED['development_index.json'],
      'original_p5_model_sha256':modelhash,
      'p5_source_manifest_verified':True,'p6_package_hashes_verified':package_count,
      'cross_platform_note':'Model is sourced read-only from installed original P5; numerical lstsq and compressed bytes can vary across native builds. Report any variation; do not silently claim byte-identical results.',
      'shared_best_fallback_bytes':shared,
      'policy_total_serialized_bytes':dict(policy_totals),
      'selected_modes':{k:dict(v) for k,v in wins.items()},
      'paired_lrsc_vs_controls':{k:dict(v) for k,v in paired.items()},
      'source_family_counts':dict(Counter(r['family'] for r in rows)),
      'counted_frame_header_bytes':HEADER.size,
      'external_shared_dictionary_code_bytes_amortized':False,
      'dictionary_cost_caution':'Model source and Python/NumPy runtime are shared external dependencies, not counted as embedded payload bytes. Comparisons are per-window stream-size research only, not standalone distribution/package cost.',
      'original_source_observations_accessed':False,'prospective_GET_requests':0,
      'historical_holdouts_accessed':False,'preregistration_frozen':False,
      'new_codec_lossless':False,
      'note':'Only source-verified generated development vectors; loss is bounded at 0.001 relative L2. Compare matched policies. All algorithmic switches are determined by source-dependent development vectors and must be frozen before any prospective test.',
      'platform':platform.platform(), 'python':sys.version.split()[0], 'numpy':np.__version__,
    }
    (out/'P6_SUMMARY.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    filenames=['P6_CASES.csv','P6_SUMMARY.json']
    (out/'P6_EVIDENCE_SHA256.txt').write_text(''.join(f'{sha(out/name)}  {name}\n' for name in filenames),encoding='utf-8')
    print(json.dumps(report,indent=2,sort_keys=True))
    print('PASS: 96 HASH-VERIFIED P6 DEVELOPMENT VECTORS; NO PROSPECTIVE DATA / HOLDOUTS')
    print('Evidence:',out)

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--package',required=True);p.add_argument('--out',required=True);p.add_argument('--p5-model-dir',default=None)
    a=p.parse_args();root=Path(a.root).resolve();package=Path(a.package).resolve();out=Path(a.out).resolve()
    p5=Path(a.p5_model_dir).resolve() if a.p5_model_dir else root/'future_work/lrsc_operator_output_v3/p2ac_i3_p5'
    run(root,package,out,p5)
if __name__=='__main__':main()
