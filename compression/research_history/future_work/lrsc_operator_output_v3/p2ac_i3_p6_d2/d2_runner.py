"""Read-only P6 D2 candidate-level diagnostic on original 96 development vectors.

Uses the exact, source-hash-verified P5 dictionary and P6 codec. No network,
no holdout, no P7 tuning, no silent replacement or modification of frozen code.
"""
from __future__ import annotations
import argparse, collections, csv, hashlib, importlib.util, json, math
from pathlib import Path
import sys
import numpy as np

EXPECTED = {
  'development_outputs.npy': '369f9149e367020fd5b9c8a1022f7fbf7a96586cd9f183b94e2e0bf745587168',
  'development_index.json': '4da31d575e36f975545c6fb5aa1399f1e6fa990e7ee5a804e906b6700ec7ecba',
  'P6_CASES.csv': 'ce5cbc7348bf058dfe7d77aedd961de00cc3906e346c3e79d04a7fca1511c35e',
  'lrsc_p5_model.py': '804a387770f4cefac34f4a9b2e40483da450534bc162e097f9c0c7553a36401e',
  'p6_codec.py': 'ffea57a86c6fbf13b7c6890136137911a4b29b43ef1f1c45426433d570d31b65',
}
BUDGETS=(1,2,4,8,12,16,20)
MODES={1:'lrsc_masked',2:'orbit_shift_control',3:'fourier_control'}


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as fd:
        for x in iter(lambda:fd.read(65536),b''):h.update(x)
    return h.hexdigest()

def verify(path,key):
    path=Path(path)
    if not path.is_file() or path.is_symlink() or digest(path)!=EXPECTED[key]:
        raise RuntimeError(f'SOURCE PIN MISMATCH: {key} at {path}')

def load_module(name, path):
    spec=importlib.util.spec_from_file_location(name,path)
    assert spec is not None and spec.loader is not None
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod

def analyze(development,index_file,p6_cases,p5_source,p6_source):
    for path,key in [(development,'development_outputs.npy'),(index_file,'development_index.json'),
                     (p6_cases,'P6_CASES.csv'),(p5_source,'lrsc_p5_model.py'),(p6_source,'p6_codec.py')]:
        verify(path,key)
    p5=load_module('d2_p5_frozen',p5_source)
    p6=load_module('d2_p6_frozen',p6_source)
    data=np.load(development,allow_pickle=False)
    meta=json.loads(Path(index_file).read_text(encoding='utf-8-sig'))
    with Path(p6_cases).open(encoding='utf-8-sig',newline='') as f:cases=list(csv.DictReader(f))
    if (data.shape!=(96,99) or data.dtype!=np.float64 or not np.isfinite(data).all()
        or meta.get('dataset_sha256')!=EXPECTED['development_outputs.npy']
        or len(meta.get('rows',[]))!=96 or len(cases)!=96):
        raise RuntimeError('Development population/index mismatch')
    for i,(record,c) in enumerate(zip(meta['rows'],cases)):
        if int(c['index'])!=i or record.get('index')!=i or record['family']!=c['family']:
            raise RuntimeError('Historical row order changed')
    models={i:p5.dictionary(i) for i in MODES}
    rows=[]
    for i,y in enumerate(data):
        dense=p6.encode_dense(y)
        dense_decoded=p6.decode(dense)
        dense_err=p6.relerr(y,dense_decoded)
        if dense_err>0.001 or len(dense)!=int(cases[i]['shared_best_bytes']):
            raise RuntimeError('Frozen P6 baseline bytes/error differ')
        if p6.stream_sha(dense)!=cases[i]['lrsc_masked_stream_sha256']:
            raise RuntimeError('Frozen P6 dense stream hash differs')
        split=p6.encode_split(y)
        split_err=p6.relerr(y,p6.decode(split))
        if not math.isfinite(split_err):raise RuntimeError('Split error nonfinite')
        e,o=p6.split(y)
        baseline={'index':i,'family':cases[i]['family'],'candidate':'split_only','k':0,
                  'dense_bytes':len(dense),'candidate_bytes':len(split),
                  'extra_bytes_over_dense':len(split)-len(dense),
                  'frame_bytes':p6.HEADER.size,'coeff_index_bytes':0,
                  'even_payload_bytes':p6.HEADER.unpack_from(split)[5],
                  'odd_payload_bytes':p6.HEADER.unpack_from(split)[6],
                  'relative_l2':split_err,'meets_tolerance':split_err<=0.001,
                  'baseline_error':dense_err,'candidate_sha256':p6.stream_sha(split),
                  'source_odd_energy_fraction':float(np.linalg.norm(o)*2**.5/np.linalg.norm(y)),
                  'source_even_energy_fraction':float(np.linalg.norm(np.r_[e[0],2**.5*e[1:]])/np.linalg.norm(y))}
        rows.append(baseline)
        for mid,label in MODES.items():
            for k in BUDGETS:
                s=p6.encode_channels(y,models[mid],mid,k)
                got=p6.decode(s,models)
                err=p6.relerr(y,got)
                h=p6.HEADER.unpack_from(s)
                rec={**baseline,'candidate':label,'k':k,
                    'candidate_bytes':len(s),'extra_bytes_over_dense':len(s)-len(dense),
                    'coeff_index_bytes':k*3,'even_payload_bytes':h[5],
                    'odd_payload_bytes':h[6], 'relative_l2':err,
                    'meets_tolerance':err<=0.001,'candidate_sha256':p6.stream_sha(s)}
                if (len(s)!=16+3*k+h[5]+h[6] or h[1]!=1 or h[2]!=p6.MODE_CHANNEL or h[3]!=mid or h[4]!=k):
                    raise RuntimeError('Incorrect frame accounting')
                if not math.isfinite(err):raise RuntimeError('Candidate error nonfinite')
                rows.append(rec)
        if (i+1)%32==0:print(f'D2 actual development diagnostic: {i+1}/96',flush=True)
    by_model={}; families={}
    for model in ('split_only',*MODES.values()):
        group=[r for r in rows if r['candidate']==model]
        if model=='split_only':
            percase=group
        else:
            percase=[min((r for r in group if r['index']==i),key=lambda z:(z['candidate_bytes'],z['k'])) for i in range(96)]
        by_model[model]={
            'tried_streams':len(group),'passing_streams':sum(r['meets_tolerance'] for r in group),
            'minimum_candidate_per_window_total_bytes':sum(r['candidate_bytes'] for r in percase),
            'minimum_candidate_per_window_total_over_dense_bytes':sum(r['extra_bytes_over_dense'] for r in percase),
            'windows_with_candidate_smaller_than_dense':sum(r['candidate_bytes']<r['dense_bytes'] for r in percase),
            'median_candidate_minus_dense_bytes':float(np.median([r['extra_bytes_over_dense'] for r in percase])),
            'minimum_candidate_minus_dense_bytes':min(r['extra_bytes_over_dense'] for r in percase),
            'minimum_candidate_per_window_total_odd_payload_bytes':sum(r['odd_payload_bytes'] for r in percase),
            'minimum_candidate_per_window_total_even_payload_bytes':sum(r['even_payload_bytes'] for r in percase),
            'chosen_budget_distribution':dict(sorted(collections.Counter(str(r['k']) for r in percase).items())),
        }
        families[model]={}
        for fam in sorted({z['family'] for z in cases}):
            rr=[r for r in percase if r['family']==fam]
            families[model][fam]={'windows':len(rr),'total_candidate_bytes':sum(r['candidate_bytes'] for r in rr),
                 'total_dense_bytes':sum(r['dense_bytes'] for r in rr),
                 'windows_better_than_dense':sum(r['candidate_bytes']<r['dense_bytes'] for r in rr)}
    summary={
        'status':'P6_D2_DEVELOPMENT_CANDIDATE_DIAGNOSTIC_NOT_NEW_CODEC_OR_FINAL',
        'samples':96,'rows':len(rows),'candidate_trials_per_vector':22,
        'fully_framed_dense_baseline_bytes':sum(int(z['shared_best_bytes']) for z in cases),
        'candidate_dictionaries_actual_original_P5':True,
        'tolerance':.001,'source_sha256':{k:EXPECTED[k] for k in EXPECTED},
        'models':by_model,'by_family':families,
        'all_candidates_roundtrip_decoded_using_frozen_p6_decoder':True,
        'independent_decoder_implementation_used':False,
        'does_not_charge_shared_dictionary_distribution_cost':True,
        'new_prospective_requests':0,'final_holdouts_evaluated':0,
        'preregistration_frozen':False,
        'interpretation':'Development-only diagnostics. Do not claim superiority if complete channel streams exceed dense fallback. Fixed real P5 dictionaries, P6 format and exact documented search budgets; no new tuning.'}
    return summary,rows

def main():
    p=argparse.ArgumentParser()
    for key in ('development','index','p6-cases','p5-source','p6-source','out'):
        p.add_argument('--'+key,required=True)
    a=p.parse_args();out=Path(a.out).absolute()
    if out.exists():raise RuntimeError('Output folder exists; refusing overwrite')
    summary,rows=analyze(Path(a.development),Path(a.index),Path(a.p6_cases),Path(a.p5_source),Path(a.p6_source))
    out.mkdir(parents=True)
    with (out/'P6_D2_ALL_CANDIDATES.csv').open('x',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
    (out/'P6_D2_DIAGNOSTIC_SUMMARY.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    (out/'P6_D2_EVIDENCE_SHA256.txt').write_text(''.join(f'{digest(out/n)}  {n}\n' for n in ('P6_D2_ALL_CANDIDATES.csv','P6_D2_DIAGNOSTIC_SUMMARY.json')),encoding='utf-8')
    print(json.dumps(summary,indent=2,sort_keys=True))
    print('P6-D2 COMPLETE - DEVELOPMENT ONLY, ZERO PROSPECTIVE DATA')
if __name__=='__main__':main()
