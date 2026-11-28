"""P8: fully bounded, historical-only lossless *representation* conversion.

Reads byte-for-byte frozen P2L 142 winner streams and P7 generic combinadic code.
117 P2C sparse frames are rewrapped without re-encoding coefficients;
25 P2B dense winners remain identical. Every replacement must decode bit-for-bit
identically to the old P2C output (IEEE binary64 words, including signed zeros).
No external network; no raw measurements; no new final holdouts; NOT lossless raw data.
"""
from __future__ import annotations
import argparse,csv,hashlib,importlib.util,io,json,math,os,struct,sys,tempfile,zipfile,zlib
from pathlib import Path,PurePosixPath
import numpy as np

P2L_SHA='a64376ab5774ec55437e09adb006577a2fcee94ebcb0bf80a624e5d86de49d1d'
P7_SHA='272a677e9d749e02230f7ebf4b9e23f74cddb2bb02e2d4d9f27eea9ac0c74a82'
EXPECTED_WINDOWS=142
EXPECTED_ORIGINAL_BYTES=12251
EXPECTED_DENSE_BYTES=16524
EXPECTED_SOURCE={'european_stock_indices':72,'seattle_weather':56,'mauna_loa_co2':14}

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def file_sha(p):return sha(Path(p).read_bytes())
def assert_true(check,message):
    if not check:raise ValueError(message)

def check_package(root:Path):
    manifest=root/'SHA256SUMS.txt'
    assert_true(manifest.is_file(),'P8 manifest missing')
    content={}
    for line in manifest.read_text(encoding='ascii').splitlines():
        digest,sep,name=line.partition('  ')
        assert_true(sep and len(digest)==64 and all(x in '0123456789abcdef' for x in digest),'Invalid P8 manifest digest')
        assert_true(name and name not in content and name==PurePosixPath(name).name and name not in ('.','..'),'Invalid P8 manifest file')
        content[name]=digest
    expected={p.name for p in root.iterdir() if p.is_file() and p.name!='SHA256SUMS.txt'}
    assert_true(set(content)==expected,'P8 file set does not match manifest')
    for name,digest in content.items():
        p=root/name
        assert_true(p.is_file() and not p.is_symlink() and file_sha(p)==digest,'P8 file SHA mismatch: '+name)
    return len(content)

def checked_zip(zp,expected,name):
    assert_true(zp.is_file() and not zp.is_symlink() and file_sha(zp)==expected,name+' ZIP SHA256 drift')
    z=zipfile.ZipFile(zp)
    names=z.namelist()
    assert_true(len(names)==len(set(names)),name+' duplicate zip members')
    assert_true(all(n and not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts and '\\' not in n for n in names),name+' invalid archive path')
    assert_true(z.testzip() is None,name+' compressed ZIP member CRC failure')
    if name=='P2L':
        manifest=json.loads(z.read('P2L_MANIFEST.json').decode('utf8'))['files']
        assert_true(set(manifest)==set(names)-{'P2L_MANIFEST.json'},'P2L manifest inventory mismatch')
    else:
        manifest={}
        for ln in z.read('SHA256SUMS.txt').decode('ascii').splitlines():
            d,sep,n=ln.partition('  ')
            assert_true(sep and len(d)==64 and n not in manifest,'invalid P7 source manifest')
            manifest[n]=d
        frozen={'frozen_sources/lrsc_p5_model.py':'804a387770f4cefac34f4a9b2e40483da450534bc162e097f9c0c7553a36401e',
                'frozen_sources/p2c_benchmark.py':'094ab7147f567e672b1f2b6134d80f609c605105f2dd31b2e8892f482ca97ea7',
                'frozen_sources/p2c_decoder.py':'e4daf073bdd4c3b849cf4005645e7c66f5b17a6e9eadcae925c54ec7708fdff9'}
        assert_true(set(manifest)|set(frozen)==set(names)-{'SHA256SUMS.txt'} and not set(manifest)&set(frozen),'P7 manifest and frozen-source inventory mismatch')
        manifest.update(frozen)
    for n,d in manifest.items():
        assert_true(sha(z.read(n))==d,name+' member SHA256 mismatch: '+n)
    return z,len(manifest)

def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,str(path))
    m=importlib.util.module_from_spec(spec)
    sys.modules[name]=m
    spec.loader.exec_module(m)
    return m

def unpack_p2c_index(blob:bytes):
    assert_true(blob[:4]==b'L3C1','not sparse P2C')
    assert_true(len(blob)>=13,'P2C truncated')
    magic,version,mode,n=struct.unpack_from('<4sBBH',blob)
    assert_true((magic,version,mode,n)==(b'L3C1',1,0,99),'not P2C index winner')
    assert_true(zlib.crc32(blob[:-4])&0xffffffff==struct.unpack_from('<I',blob,len(blob)-4)[0],'P2C CRC mismatch')
    k=blob[8]; positions=list(blob[9:9+k]);coeff_bytes=blob[9+k:-4]
    assert_true(k<49 and len(coeff_bytes)==2*k and positions==sorted(set(positions)) and all(0<=i<99 for i in positions),'P2C positions invalid')
    values=struct.unpack('<'+('e'*k),coeff_bytes)
    assert_true(all(math.isfinite(v) for v in values),'nonfinite P2C coefficient')
    z=np.zeros(99,dtype=np.float64)
    z[positions]=values
    return z

def rows_from_p2j(z):
    cases=list(csv.DictReader(io.StringIO(z.read('evidence/p2j/p2j_cases.csv').decode('utf-8-sig'))))
    h=list(csv.DictReader(io.StringIO(z.read('evidence/p2h/p2h_cases.csv').decode('utf-8-sig'))))
    assert_true(len(cases)==len(h)==EXPECTED_WINDOWS,'archived population differs')
    dense=sum(int(r['conventional_bytes']) for r in h)
    assert_true(dense==EXPECTED_DENSE_BYTES,'original dense comparator drift')
    for i,(a,b) in enumerate(zip(cases,h)):
        assert_true(int(a['index'])==int(b['index'])==i,'index or order drift')
        assert_true((a['source'],a['column'],a['start'])==(b['source'],b['column'],b['start']),'source row join mismatch')
        assert_true(a['mode']==b['two_mode_mode'] and int(a['encoded_bytes'])==int(b['two_mode_bytes']),'historical winner mismatch')
        assert_true(float(a['relative_l2'])<=0.001,'historical relative L2 exceeds tolerance')
    return cases,h

def audit(root:Path,emit_blobs:bool=True):
    n=check_package(root)
    P2L,n1=checked_zip(root/'P2L_SOURCE_AND_VECTOR_SNAPSHOT.zip',P2L_SHA,'P2L')
    P7,n2=checked_zip(root/'LRSC_V3_P7_Generic_vs_LRSC_Support_Development.zip',P7_SHA,'P7')
    try:
        records,baseline=rows_from_p2j(P2L)
        with tempfile.TemporaryDirectory(prefix='lrsc_p8_verified_source_') as td:
            t=Path(td)
            (t/'p2c_decoder.py').write_bytes(P2L.read('frozen_p2c/p2c_decoder.py'))
            for x in ('p7_encoder.py','p7_decoder.py'):(t/x).write_bytes(P7.read(x))
            sys.path.insert(0,str(t))
            try:
                old=load_module('p2c_decoder',t/'p2c_decoder.py')
                new_decode=load_module('p7_decoder',t/'p7_decoder.py')
                new_encode=load_module('p7_encoder',t/'p7_encoder.py')
                out=[];new_streams=[];old_b=0;new_b=0;wins=0;ties=0;losses=0;changed=0;source_bytes={}
                for i,r in enumerate(records):
                    s=f'fixtures/winner_streams/{i:04d}.bin'
                    orig=P2L.read(s)
                    assert_true(sha(orig)==r['stream_sha256'] and len(orig)==int(r['encoded_bytes']),'historical stream digest/length mismatch')
                    mode=r['mode'];source=r['source'];previous=len(orig)
                    if mode=='P2C:index':
                        pre=unpack_p2c_index(orig)
                        b=new_encode.encode(pre,0)
                        assert_true(b is not None,'sparse conversion unexpectedly refused')
                        original_bits=np.asarray(old.decode(orig),dtype='<f8').view('<u8')
                        converted_bits=np.asarray(new_decode.decode(b),dtype='<f8').view('<u8')
                        assert_true(np.array_equal(original_bits,converted_bits),'decoded FP64 bits differ on window '+str(i))
                        # Probe new frame CRC rejection deterministically.
                        hostile=bytearray(b);hostile[-1]^=1
                        try:new_decode.decode(hostile)
                        except ValueError:pass
                        else:raise ValueError('corruption was accepted by new decoder')
                        changed+=1
                        new_mode='P7:generic_enumerative'
                    elif mode=='P2B:dense_fp16_zlib':
                        assert_true(orig[:4]==b'P2B1','unknown dense winner header')
                        b=orig
                        new_mode=mode
                    else:raise ValueError('unrecognized original P2M winner mode')
                    difference=previous-len(b)
                    wins+=difference>0;ties+=difference==0;losses+=difference<0
                    old_b+=previous;new_b+=len(b)
                    d=source_bytes.setdefault(source,{'cases':0,'p2c_repacked':0,'old_bytes':0,'new_bytes':0,'saved_bytes':0})
                    d['cases']+=1;d['p2c_repacked']+=mode=='P2C:index';d['old_bytes']+=previous;d['new_bytes']+=len(b);d['saved_bytes']+=difference
                    out.append({'index':i,'source':source,'column':r['column'],'start':r['start'],'original_mode':mode,'new_mode':new_mode,
                        'original_bytes':previous,'repacked_bytes':len(b),'saved_bytes':difference,
                        'archived_original_relative_l2':r['relative_l2'],'original_sha256':sha(orig),'new_sha256':sha(b),
                        'bitwise_decoded_output_equal':'true' if mode=='P2C:index' else 'unchanged_original_bytes'})
                    new_streams.append(b)
                assert_true((old_b,changed)==(EXPECTED_ORIGINAL_BYTES,117),'frozen P2M totals drift')
                assert_true((new_b,old_b-new_b)==(11125,1126),'P8 expected proof-of-concept totals drift')
                assert_true((wins,ties,losses)==(79,63,0),'P8 paired savings distribution drift')
                assert_true({s:d['cases'] for s,d in source_bytes.items()}==EXPECTED_SOURCE,'source family sizes drift')
                return {
                    'status':'P8_ARCHIVED_REAL_DERIVED_REPACKING_EXPLORATORY_NOT_FINAL',
                    'archive_members_verified':{'P2L':n1,'P7':n2},'own_package_hashes_verified':n,
                    'archived_source_zips_sha256':{'P2L':P2L_SHA,'P7':P7_SHA},
                    'cases':EXPECTED_WINDOWS,'sparse_frames_repacked':changed,'dense_frames_unchanged':25,
                    'byte_totals':{'frozen_P2M_two_mode':old_b,'P7_generic_repacked':new_b,'conventional_dense_comparator':EXPECTED_DENSE_BYTES,'saved_against_frozen_P2M':old_b-new_b,'percent_saved_against_frozen_P2M':round(100*(old_b-new_b)/old_b,5),'percent_saved_against_original_dense':round(100*(EXPECTED_DENSE_BYTES-new_b)/EXPECTED_DENSE_BYTES,5)},
                    'paired_counts':{'smaller':wins,'equal':ties,'larger':losses},
                    'source_breakdown':dict(sorted(source_bytes.items())),
                    'repacked_sparse_decoded_FP64_exact_equal_count':changed,
                    'dense_original_streams_unchanged_sha_count':25,
                    'new_decoder_corruption_checks_passed':changed,
                    'original_measurements_compressed':False,'new_prospective_data_access':False,
                    'historical_final_holdouts_accessed':False,'preregistration_frozen':False,
                    'scientific_scope':'Repackage previously selected archived P2M compressed streams; do NOT encode original target y anew. No bitwise losslessness of source measurements is claimed.',
                    'accuracy_note':'All changed sparse frames yield binary64 decoded outputs identical including signed zero bits. Dense streams are unchanged. Original relative L2 claims are inherited from archived P2J metadata; original y values not reopened.',
                    'distribution_cost_note':'P7 generic decoder software/source distribution cost not charged. Includes each individual stream framing, mode ID, support ranks, FP16 coefficients, CRC32. This is small-window stream storage not file-level compression.',
                    'lrsc_specific_superiority_proven':False,
                },out,new_streams
            finally:sys.path.remove(str(t))
    finally:P2L.close();P7.close()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--package',required=True)
    ap.add_argument('--out',required=True)
    args=ap.parse_args()
    root=Path(args.package).resolve(strict=True);out=Path(args.out).expanduser().absolute()
    assert_true(not out.exists() and not out.is_symlink(),'Output already exists; refusing overwrite')
    report,records,streams=audit(root)
    out.mkdir(parents=True,exist_ok=False)
    d=out/'converted_streams';d.mkdir()
    for i,b in enumerate(streams):(d/f'{i:04d}.bin').write_bytes(b)
    (out/'P8_SUMMARY.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n',encoding='utf8')
    with (out/'P8_CASES.csv').open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    files=sorted(p for p in out.rglob('*') if p.is_file())
    (out/'P8_RESULT_SHA256.txt').write_text(''.join(f'{file_sha(p)}  {p.relative_to(out).as_posix()}\n' for p in files),encoding='ascii')
    print(json.dumps(report,sort_keys=True,indent=2))
    print('PASS: 142/142 archived P2M streams rewrapped or preserved; decoded bits identical; NO NEW DATA.')
    print('Evidence:',out)

if __name__=='__main__':main()
