"""Offline synthetic per-series selector: archived candidates, new affine-only control.
Not a block hybrid, throughput benchmark, new dataset or prospective experiment.
"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import csv,hashlib,io,json,math,struct,sys,tempfile,zipfile,zlib,argparse
from pathlib import Path
import numpy as np
sha=lambda b:hashlib.sha256(b).hexdigest()
PINS={'LRSC_P10_M2A_Raw_Signal_Development.zip':'10a5042fe07d2e7eec83ac7e7d126257bcb50dd4efd40f28a0de2fcebfe04380','LRSC_P10_M2B1_Spectral_And_Shuffle_Comparison.zip':'3dd9b3b27c420c4b27d3a20e50cf6c2aa67404695520a5b09b7865b96b31b32b'}
MODES=['affine','affine_outer','dst','dst_outer','curvature','curvature_outer','dense','lossless']
# Each output is one complete standalone stream. Common 13-byte envelope.
def wrap(mode,payload):
    head=b'P10M3A01'+bytes([MODES.index(mode)])+payload
    return head+struct.pack('<I',zlib.crc32(head))
def parse(blob):
    if len(blob)<14 or blob[:8]!=b'P10M3A01' or blob[8]>=len(MODES) or zlib.crc32(blob[:-4])!=struct.unpack('<I',blob[-4:])[0]:raise ValueError('selector envelope')
    return MODES[blob[8]],blob[9:-4]
def main(archives,out):
    for name,digest in PINS.items():
        if sha((archives/name).read_bytes())!=digest:raise ValueError('archive mismatch '+name)
    out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); a=p/'a'; b=p/'b'
        with zipfile.ZipFile(archives/next(iter(PINS))) as z:z.extractall(a)
        with zipfile.ZipFile(archives/list(PINS)[1]) as z:z.extractall(b)
        for line in (a/'SHA256SUMS.txt').read_text().splitlines():
            h,n=line.split(maxsplit=1)
            if sha((a/n).read_bytes())!=h:raise ValueError(n)
        sys.path[:0]=[str(a),str(b)]
        from m2_codec import prepare,select
        from wire_decoder import decode
        from run_m2b1 import decode_spec,decode_dense,compress,decompress,err,passes,bytes64
        import scipy,blosc2
        idx=json.loads((a/'fixtures/index.json').read_text())
        records=list(csv.DictReader((b/'local_evidence/P10_M2B1_CASES.csv').open()))
        primary={(r['series'],r['method']):r for r in records if r['criterion']=='joint' and float(r['tau'])==.001}
        aliases={'dst':'dst','dst_outer':'dst_outer_zstd','curvature':'curvature','curvature_outer':'curvature_outer_zstd','dense':'dense_shuffle_zstd','lossless':'lossless_zstd'}
        arms={'dst_only':('dst','dst_outer'),'dst_affine':('dst','dst_outer','affine','affine_outer'),'dst_affine_curvature':tuple(MODES[:6]),'strong_generic':('dst','dst_outer','affine','affine_outer','dense','lossless'),'strong_generic_curvature':tuple(MODES)}
        rows=[]; candidates=[]; outstreams=out/'streams';outstreams.mkdir()
        def decode_wrapped(blob):
            m,payload=parse(blob)
            if m.endswith('_outer'):payload=decompress(payload)
            if m in ('affine','affine_outer','curvature','curvature_outer'):return decode(payload)
            if m in ('dst','dst_outer'):return decode_spec(payload)
            return decode_dense(payload)
        for name,info in sorted(idx.items()):
            raw=(a/'fixtures'/f'{name}.f64').read_bytes()
            assert sha(raw)==info['sha256']; x=np.frombuffer(raw,dtype='<f8').tolist()
            af,stats=select(x,256,prepare(x,256),.001,True,True)
            blobs={'affine':af,'affine_outer':compress(af)}
            for m,old in aliases.items():
                blob=(b/'local_evidence/primary_streams'/f'{name}_{old}.bin').read_bytes();r=primary[name,old]
                assert sha(blob)==r['stream_sha256'] and len(blob)==int(r['bytes']) and sha(raw)==r['input_sha256'];blobs[m]=blob
            envelopes={m:wrap(m,v) for m,v in blobs.items()}
            for m,blob in envelopes.items():
                y=decode_wrapped(blob);assert passes(x,y,.001,True), (name,m)
                if m in aliases:
                    # Spectral decoder math may vary by environment, so record rather than require historic bits.
                    same=sha(bytes64(y))==primary[name,aliases[m]]['decoded_sha256']
                else:same=None
                r,h,_,mae=err(x,y)
                candidates.append(dict(series=name,mode=m,bytes=len(blob),payload_bytes=len(blobs[m]),relL2=r,normalizedLinf=h,MAE=mae,archived_decoded_hash_matches=same,input_sha256=sha(raw),decoded_sha256=sha(bytes64(y))))
            for arm,allowed in arms.items():
                m=min(allowed,key=lambda m:(len(envelopes[m]),MODES.index(m)))
                blob=envelopes[m];y=decode_wrapped(blob); assert passes(x,y,.001,True)
                # Corrupt checksum must be rejected.
                bad=blob[:-1]+bytes([blob[-1]^1]);
                try:parse(bad)
                except ValueError:pass
                else:raise AssertionError('bad CRC accepted')
                (outstreams/f'{name}_{arm}.bin').write_bytes(blob)
                rows.append(dict(series=name,arm=arm,mode=m,bytes=len(blob),envelope_bytes=13,input_sha256=sha(raw),stream_sha256=sha(blob),decoded_sha256=sha(bytes64(y))))
        for fn,rr in [('P10_M3A_CASES.csv',rows),('P10_M3A_CANDIDATES.csv',candidates)]:
            with (out/fn).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rr[0]),lineterminator='\n');w.writeheader();w.writerows(rr)
        totals={arm:sum(r['bytes'] for r in rows if r['arm']==arm) for arm in arms}
        summary=dict(scope='synthetic previously explored data; per-series selection; not a block-level new codec',series=len(idx),candidate_decodes=len(candidates),selected_streams=len(rows),all_pass=True,totals=totals,decoder_distribution_charged=False,envelope_bytes_per_series=13,archive_hashes=PINS,versions={'numpy':np.__version__,'scipy':scipy.__version__,'blosc2':blosc2.__version__},archived_decode_hash_matches=sum(r['archived_decoded_hash_matches']==True for r in candidates),archived_decode_hash_checks=sum(r['archived_decoded_hash_matches'] is not None for r in candidates),prospective_data_access=False,holdout_access=False)
        (out/'P10_M3A_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
        (out/'SHA256SUMS.txt').write_text(''.join(f'{sha(f.read_bytes())}  {f.relative_to(out).as_posix()}\n' for f in sorted(out.rglob('*')) if f.is_file()))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--archives',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args();main(args.archives,args.output)
