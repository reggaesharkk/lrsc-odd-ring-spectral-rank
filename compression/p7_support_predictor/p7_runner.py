"""P7 development-only support-predictor falsification gate.

Reads only the originally generated 96 y outputs. Frozen P2C/P5 research
source is loaded read-only from the installed package after SHA checks.
No external networks, prospective source data, or final holdouts.
"""
from __future__ import annotations
import argparse,csv,hashlib,importlib,json,math,os,platform,sys
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from p7_encoder import encode
from p7_decoder import decode,mask

ROOT_HASHES={
 'development_outputs.npy':'369f9149e367020fd5b9c8a1022f7fbf7a96586cd9f183b94e2e0bf745587168',
 'development_index.json':'4da31d575e36f975545c6fb5aa1399f1e6fa990e7ee5a804e906b6700ec7ecba',
}
FROZEN={
 'p2c_benchmark.py':'094ab7147f567e672b1f2b6134d80f609c605105f2dd31b2e8892f482ca97ea7',
 'p2c_decoder.py':'e4daf073bdd4c3b849cf4005645e7c66f5b17a6e9eadcae925c54ec7708fdff9',
 'lrsc_p5_model.py':'804a387770f4cefac34f4a9b2e40483da450534bc162e097f9c0c7553a36401e',
}
METHODS={0:'generic_enumerative',1:'lrsc_mask_enumerative',2:'matched_rotated_mask_enumerative'}


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verify_package(package):
    expected={}
    for line in (package/'SHA256SUMS.txt').read_text(encoding='ascii').splitlines():
        digest,sep,name=line.partition('  ')
        if not sep or '/' in name or '..' in name or name in expected:raise RuntimeError('invalid P7 manifest')
        expected[name]=digest
    for name,digest in expected.items():
        path=package/name
        if path.is_symlink() or not path.is_file() or sha(path)!=digest:
            raise RuntimeError('P7 source hash mismatch: '+name)
    for name,digest in FROZEN.items():
        path=package/'frozen_sources'/name
        if not path.is_file() or path.is_symlink() or sha(path)!=digest:
            raise RuntimeError('Frozen P2C/P5 source checksum mismatch: '+name)
    return len(expected)


def metric(x,y):
    den=np.linalg.norm(x)
    if not np.isfinite(den) or den==0:return 0.0 if np.array_equal(x,y) else math.inf
    return float(np.linalg.norm(x-y)/den)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True,help='Existing D:\\2111 or /mnt/d/2111 root')
    p.add_argument('--package',required=True)
    p.add_argument('--out',required=True)
    a=p.parse_args();root=Path(a.root).resolve(strict=True);package=Path(a.package).resolve(strict=True)
    dest=Path(a.out).expanduser().absolute()
    if dest.exists() or dest.is_symlink():raise RuntimeError('P7 output already exists; refusing overwrite')
    manifest_ct=verify_package(package)
    src=package/'frozen_sources'
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(src))
    import p2c_benchmark as p2c
    import p2c_decoder as p2cdec
    import lrsc_p5_model as p5
    if not np.array_equal(mask(1),p5.setup()[0]):
        raise RuntimeError('P5 mask differs from independently implemented predictor')
    inp=root/'results/lrsc_operator_output_v3/p2_development'
    vecs=inp/'development_outputs.npy';index_file=inp/'development_index.json'
    for f in (vecs,index_file):
        if f.is_symlink() or not f.is_file() or sha(f)!=ROOT_HASHES[f.name]:
            raise RuntimeError('Missing or altered development-only source: '+f.name)
    x=np.load(vecs,allow_pickle=False)
    idx=json.loads(index_file.read_text(encoding='utf-8-sig'))
    if x.shape!=(96,99) or x.dtype!=np.float64 or not np.isfinite(x).all() or len(idx.get('rows',[]))!=96:
        raise RuntimeError('Unexpected development array or index')
    rows=[];scores=defaultdict(lambda:Counter());support_counts=Counter();family_counts=Counter();source_membership=defaultdict(lambda:Counter())
    lrsc_m=mask(1);shift_m=mask(2)
    for i,y in enumerate(x):
        info=idx['rows'][i]
        if info['index']!=i or info['family'] not in ('lrsc_sparse','generic_sparse','lrsc_rough'):
            raise RuntimeError('Unexpected row order or family')
        family=info['family'];family_counts[family]+=1
        z=p2c.recover(y)
        positions=np.flatnonzero(z!=0)
        k=int(len(positions))
        fam=source_membership[family]
        fam['support_size_total']+=k
        fam['lrsc_mask_support']+=int(lrsc_m[positions].sum())
        fam['rotated_mask_support']+=int(shift_m[positions].sum())
        family_saved=Counter()
        ref=p2c.encode(y,0)
        if ref is not None and metric(y,p2cdec.decode(ref))<=0.001:
            family_saved['p2c_index']=len(ref)
        method_blobs={}
        if k<49:
            for mode,name in METHODS.items():
                blob=encode(z,mode)
                if blob is not None:
                    decoded=decode(blob)
                    error=metric(y,decoded)
                    if math.isfinite(error) and error<=.001:
                        method_blobs[name]=blob
                        family_saved[name]=len(blob)
                        scores[family][name+'_passing']+=1
        ref_size=len(ref) if ref is not None else None
        valid_sizes={m:len(b) for m,b in method_blobs.items()}
        best=min(valid_sizes,key=lambda m:(valid_sizes[m],m)) if valid_sizes else None
        baseline=valid_sizes.get('generic_enumerative')
        lrsc=valid_sizes.get('lrsc_mask_enumerative')
        rotate=valid_sizes.get('matched_rotated_mask_enumerative')
        if best:scores[family][best+'_best']+=1
        if baseline is not None:
            scores[family]['generic_bytes']+=baseline
            scores[family]['lrsc_bytes']+=lrsc
            scores[family]['rotated_bytes']+=rotate
            scores[family]['p2c_index_bytes']+=ref_size if ref_size is not None else 0
            scores[family]['lrsc_less_than_generic']+=int(lrsc<baseline)
            scores[family]['lrsc_less_than_rotated']+=int(lrsc<rotate)
        support_counts[str(k)]+=1
        rows.append({'index':i,'family':family,'support_count':k,'inside_lrsc':int(lrsc_m[positions].sum()),
                     'inside_rotated':int(shift_m[positions].sum()),'original_p2c_index_bytes':ref_size,
                     'generic_bytes':baseline,'lrsc_mask_bytes':lrsc,'matched_rotated_mask_bytes':rotate,
                     'lrsc_minus_generic_bytes':lrsc-baseline if baseline is not None else None,
                     'rotated_minus_generic_bytes':rotate-baseline if baseline is not None else None,
                     'best_new_mode':best,'eligible':bool(best)})
    # Every case has been calculated before any output location is touched.
    report={
     'id':'LRSC_P7_SOURCE_PINNED_DEVELOPMENT_SUPPORT_CODING_2026_11_23',
     'status':'OFFLINE_HYPOTHESIS_FALSIFICATION_NOT_PREREGISTERED',
     'source_hashes':ROOT_HASHES,'frozen_code_hashes':FROZEN,'package_hashes_verified':manifest_ct,
     'mode_definitions':METHODS,'output_vectors':96,'tolerance':0.001,'eligible_sparse_cases':sum(bool(r['eligible']) for r in rows),
     'source_family_counts':dict(family_counts), 'support_sizes':dict(support_counts),
     'mask_nodes':int(lrsc_m.sum()),'rotated_control_mask_nodes':int(shift_m.sum()),
     'support_membership':{f:dict(z) for f,z in source_membership.items()},
     'source_family_byte_totals_and_wins':{f:dict(z) for f,z in scores.items()},
     'global_valid_sparse_method_bytes':{m:sum(int(r[field]) for r in rows if r[field] is not None)
        for m,field in [('generic','generic_bytes'),('lrsc_mask','lrsc_mask_bytes'),('rotated_mask','matched_rotated_mask_bytes'),('original_p2c_index','original_p2c_index_bytes')]},
     'notes':[
       'Only 64 generated development vectors are support-sparse (<49). Rough family does not satisfy P2C sparse eligibility.',
       'LRSC mask has 81/99 active positions; a same-cardinality cyclic rotation is the matched support predictor control.',
       'New modes use self-delimiting framed combinadic ranks and sorted FP16 values, CRC32, and independent decoding. No free support hints.',
       'The original P2C mode 0 uses one-byte support indexes; new generic enumerative mode removes that overhead without using LRSC.',
       'No entropy claim follows from the 96 already-explored development vectors; no prospective observations or final holdouts accessed.',
       'Predictor mask is fixed public code; shared model code distribution bytes are not charged; wins on this short stream benchmark still would not show product superiority.'
     ],
     'prospective_get_authorized':False,'final_holdouts_accessed':False,'preregistration_frozen':False,
    }
    dest.mkdir(parents=True,exist_ok=False)
    with (dest/'P7_CASES.csv').open('x',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys()));w.writeheader();w.writerows(rows)
    (dest/'P7_SUMMARY.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    with (dest/'P7_EVIDENCE_SHA256.txt').open('x',encoding='utf-8') as f:
        for path in sorted(dest.glob('P7_*')):
            if path.name!='P7_EVIDENCE_SHA256.txt':
                f.write(sha(path)+'  '+path.name+'\n')
    print(json.dumps(report,indent=2,sort_keys=True))
    print('P7 DEVELOPMENT SUPPORT-CODING GATE PASSED; NO PUBLIC DATA OR HOLDOUT ACCESS')
    print('Evidence:',dest)

if __name__=='__main__':main()
