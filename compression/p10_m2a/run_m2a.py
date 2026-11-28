"""Offline synthetic pilot; fixed input bytes, unchanged M1 decoder."""
import argparse,csv,hashlib,json,struct,subprocess,sys,math
from pathlib import Path
from m2_codec import prepare,select,packed,error,original_stats
from wire_decoder import decode
root=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def run(out):
 for line in (root/'SHA256SUMS.txt').read_text().splitlines():
  h,name=line.split(maxsplit=1)
  if sha((root/name).read_bytes())!=h:raise RuntimeError('source mismatch '+name)
 out.mkdir(parents=True,exist_ok=False)
 t=subprocess.run([sys.executable,'-m','unittest','-v','test_m2'],cwd=root,capture_output=True,text=True)
 (out/'P10_M2A_TESTS_CONSOLE.txt').write_text(t.stdout+t.stderr,encoding='utf-8')
 if t.returncode:raise RuntimeError(t.stdout+t.stderr)
 fixtures=json.loads((root/'fixtures/index.json').read_text()); rows=[]
 for name,v in sorted(fixtures.items()):
  b=(root/'fixtures'/f'{name}.f64').read_bytes()
  if sha(b)!=v['sha256'] or len(b)!=8*v['samples']:raise RuntimeError('fixture mismatch')
  x=list(struct.unpack('<'+'d'*v['samples'],b));S,R=original_stats(x)
  for N in (256,128):
   p=prepare(x,N)
   for tau in (0.1,0.01,0.001,0.0001,0.00001,0.):
    for joint in (False,True):
     for affine in (False,True):
      data,m=select(x,N,p,tau,joint,affine);y=decode(data)
      # Independent metric accumulation on bounded fixed fixtures, not encoder's metric helper.
      e2=math.sqrt(math.fsum((a-c)**2 for a,c in zip(x,y))); s2=math.sqrt(math.fsum(a*a for a in x)); h2=max(abs(a-c) for a,c in zip(x,y))
      if len(x)!=len(y) or e2>tau*s2 or (joint and h2>tau*R) or (tau==0 and packed(y)!=b):raise RuntimeError('independent whole file gate')
      for off in range(0,len(x),N):
       xx=x[off:off+N];yy=y[off:off+N];ee=math.sqrt(math.fsum((a-c)**2 for a,c in zip(xx,yy)))
       if ee>tau*math.sqrt(len(xx)/len(x))*s2:raise RuntimeError('independent block gate')
      if N==256 and joint and tau==.001 and not affine:
       d=out/'primary_streams';d.mkdir(exist_ok=True);(d/(name+'.bin')).write_bytes(data)
      rows.append(dict(series=name,N=N,criterion='joint' if joint else 'relL2',tau=tau,method='affine_only' if affine else 'sparse_curvature',samples=len(x),raw_input_bytes=len(b),raw64_wire_bytes=24+8*len(x)+5*math.ceil(len(x)/N),bytes=len(data),bits_per_value=8*len(data)/len(x),input_sha256=sha(b),wire_sha256=sha(data),decoded_sha256=sha(packed(y)),**m))
  print('PASS',name,flush=True)
 with (out/'P10_M2A_CASES.csv').open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 target=[r for r in rows if r['N']==256 and r['criterion']=='joint' and r['tau']==.001]
 totals={m:sum(r['bytes'] for r in target if r['method']==m) for m in ('sparse_curvature','affine_only')}
 totals['raw64_wire']=sum(r['raw64_wire_bytes'] for r in target if r['method']=='sparse_curvature');totals['raw_input']=sum(r['raw_input_bytes'] for r in target if r['method']=='sparse_curvature')
 summary=dict(status='M2A_SYNTHETIC_DEVELOPMENT_NOT_COMPETITIVE_BENCHMARK',series=len(fixtures),rows=len(rows),unit_tests_passed=9,all_whole_file_gates_passed=True,wire_version=2,primary_N=256,primary_joint_tau=.001,primary_byte_totals=totals,primary_rows=[{k:r[k] for k in ('series','method','bytes','raw_blocks','affine_blocks','curvature_blocks','relL2','normalizedLinf')} for r in target],global_fallback_rows=sum(r['global_fallback'] for r in rows),source_manifest_sha256=sha((root/'SHA256SUMS.txt').read_bytes()),new_prospective_data_access=False,final_holdouts_accessed=False,protocol_frozen=False,native_baselines_run=False,spectral_baselines_run=False,LRSC_specific_gain_claimed=False)
 (out/'P10_M2A_SUMMARY.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
 files=sorted(p for p in out.rglob('*') if p.is_file());(out/'P10_M2A_EVIDENCE_SHA256.txt').write_text(''.join(f'{sha(f.read_bytes())}  {f.relative_to(out).as_posix()}\n' for f in files),encoding='utf-8')
 print(json.dumps(totals,indent=2));print(f'PASS: {len(rows)} full-series cases; both distortion gates checked; development only')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);run(p.parse_args().output)
