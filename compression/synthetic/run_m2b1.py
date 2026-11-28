"""Offline, fixed synthetic development comparison. No acquisition."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1'
import argparse,csv,hashlib,json,math,struct,sys,tempfile,zipfile,zlib
from pathlib import Path
import numpy as np
import scipy
from scipy.fft import dct,idct,dst,idst
import blosc2
blosc2.set_nthreads(1)
ROOT=Path(__file__).resolve().parent
PIN='10a5042fe07d2e7eec83ac7e7d126257bcb50dd4efd40f28a0de2fcebfe04380'
sha=lambda b:hashlib.sha256(b).hexdigest()
crc=lambda b:b+struct.pack('<I',zlib.crc32(b))
N=256
METHODS=('curvature','curvature_outer_zstd','dct','dst','dct_outer_zstd','dst_outer_zstd','dense_shuffle_zstd','lossless_zstd')
def compress(b,w=1,shuffle=False):
 return blosc2.compress(b,typesize=w,clevel=9,filter=blosc2.Filter.SHUFFLE if shuffle else blosc2.Filter.NOFILTER,codec=blosc2.Codec.ZSTD)
def decompress(b):return blosc2.decompress(b)
def header(kind,M):return crc(struct.pack('<8sBBBBQ',b'P10BASE1',1,kind,8,0,M))
def raw(x):return crc(b'\0'+np.asarray(x,dtype='<f8').tobytes())
def decode_spec(data):
 magic,v,kind,e,flags,M=struct.unpack_from('<8sBBBBQ',data)
 if (magic,v,e,flags)!=(b'P10BASE1',1,8,0) or kind not in (1,2) or crc(data[:20])!=data[:24]:raise ValueError('header')
 p=24;out=[]
 for off in range(0,M,N):
  n=min(N,M-off);start=p;mode=data[p];p+=1
  if mode==0:
   y=np.frombuffer(data[p:p+8*n],dtype='<f8').copy();p+=8*n
  elif mode in (1,2):
   exp,=struct.unpack_from('<h',data,p);p+=2
   if kind==2:a,b=struct.unpack_from('<dd',data,p);p+=16
   size,=struct.unpack_from('<I',data,p);p+=4
   q=np.frombuffer(decompress(data[p:p+size]),dtype='<i4' if mode==1 else '<i8');p+=size
   if len(q)!=(n if kind==1 else n-2):raise ValueError('coeff count')
   c=np.ldexp(q.astype(np.float64),exp)
   y=idct(c,type=2,norm='ortho') if kind==1 else np.r_[a,a+(b-a)*np.arange(1,n-1)/(n-1)+idst(c,type=1,norm='ortho'),b]
  else:raise ValueError('mode')
  if len(y)!=n or not np.isfinite(y).all() or crc(data[start:p])!=data[start:p+4]:raise ValueError('frame')
  p+=4;out.extend(y.tolist())
 if p!=len(data):raise ValueError('trailing bytes')
 return out

def err(x,y):
 if len(x)!=len(y):raise ValueError('length')
 d=[a-b for a,b in zip(x,y)];E=math.hypot(*d);H=max(map(abs,d));S=math.hypot(*x);R=max(x)-min(x)
 return E/S if S else (0 if E==0 else math.inf), H/R if R else (0 if H==0 else math.inf),H,math.fsum(abs(v)/len(d) for v in d)
def bytes64(x):return np.asarray(x,dtype='<f8').tobytes()
def passes(x,y,tau,joint):
 r,h,_,_=err(x,y);return r<=tau and (not joint or h<=tau) and (tau!=0 or bytes64(x)==bytes64(y))
def spec_candidates(x,kind,S,R,M):
 n=len(x);base=raw(x);out=[(base,0.,0.)]
 if kind==2 and n<3:return out
 a=np.asarray(x,dtype=np.float64)
 if kind==1:c=dct(a,type=2,norm='ortho');anchors=b''
 else:
  u,v=float(a[0]),float(a[-1]);anchors=struct.pack('<dd',u,v)
  c=dst(a[1:-1]-(u+(v-u)*np.arange(1,n-1)/(n-1)),type=1,norm='ortho')
 scale=max(S/math.sqrt(M),R,float(np.max(np.abs(c))),1e-300);e0=math.frexp(scale)[1]
 for exp in range(max(-1074,e0-42),min(1023,e0+2)+1):
  with np.errstate(over='ignore',invalid='ignore'):q=np.rint(np.ldexp(c,-exp))
  if not np.isfinite(q).all() or np.max(np.abs(q))>=2**63:continue
  width=4 if np.max(np.abs(q))<2**31 else 8
  z=compress(q.astype('<i4' if width==4 else '<i8').tobytes(),width,True)
  f=crc(struct.pack('<Bh',1 if width==4 else 2,exp)+anchors+struct.pack('<I',len(z))+z)
  if len(f)>=len(base):continue
  y=decode_spec(header(kind,n)+f);d=[u-v for u,v in zip(x,y)];out.append((f,math.hypot(*d),max(map(abs,d))))
 return sorted(out,key=lambda c:(len(c[0]),c[0]))
def choose_spec(x,kind,pre,tau,joint):
 S=math.hypot(*x);R=max(x)-min(x);M=len(x);frames=[]
 for off,cs in pre:
  n=min(N,M-off);budget=tau*math.sqrt(n/M)*S
  frames.append(next(f for f,e,h in cs if (tau!=0 or f[0]==0) and e<=budget and (not joint or h<=tau*R)))
 data=header(kind,M)+b''.join(frames);y=decode_spec(data)
 if not passes(x,y,tau,joint):data=header(kind,M)+b''.join(raw(x[i:i+N]) for i in range(0,M,N));y=decode_spec(data)
 return data,y

def dense(x,w,shuffle,kind):
 b=np.asarray(x,dtype={2:'<f2',4:'<f4',8:'<f8'}[w]).tobytes();z=compress(b,w,shuffle)
 return header(kind,len(x))+crc(struct.pack('<BI',w,len(z))+z)
def decode_dense(data):
 magic,v,kind,e,flags,M=struct.unpack_from('<8sBBBBQ',data);w,size=struct.unpack_from('<BI',data,24)
 if (magic,v,e,flags)!=(b'P10BASE1',1,8,0) or kind not in (3,4) or crc(data[:20])!=data[:24] or len(data)!=33+size or crc(data[24:-4])!=data[24:]:raise ValueError('dense frame')
 y=np.frombuffer(decompress(data[29:-4]),dtype={2:'<f2',4:'<f4',8:'<f8'}[w]);
 if len(y)!=M or not np.isfinite(y).all():raise ValueError('dense samples')
 return y.astype(np.float64).tolist()

def run(out):
 z=ROOT/'LRSC_P10_M2A_Raw_Signal_Development.zip'
 if sha(z.read_bytes())!=PIN:raise RuntimeError('frozen source hash')
 out.mkdir(parents=True,exist_ok=False);rows=[]
 with tempfile.TemporaryDirectory() as td:
  p=Path(td);zipfile.ZipFile(z).extractall(p)
  for line in (p/'SHA256SUMS.txt').read_text().splitlines():
   h,name=line.split(maxsplit=1)
   if sha((p/name).read_bytes())!=h:raise RuntimeError('inner manifest '+name)
  sys.path.insert(0,str(p));from m2_codec import prepare,select
  from wire_decoder import decode
  fixtures=json.loads((p/'fixtures/index.json').read_text())
  for name,info in sorted(fixtures.items()):
   b=(p/'fixtures'/f'{name}.f64').read_bytes()
   if sha(b)!=info['sha256']:raise RuntimeError('input')
   x=np.frombuffer(b,dtype='<f8').tolist();M=len(x);S=math.hypot(*x);R=max(x)-min(x)
   pre=prepare(x,N);spec={k:[(off,spec_candidates(x[off:off+N],k,S,R,M)) for off in range(0,M,N)] for k in (1,2)}
   ds=[]
   for w in (2,4,8):
    with np.errstate(over='ignore',invalid='ignore'):
     if not np.isfinite(np.asarray(x,dtype={2:'<f2',4:'<f4',8:'<f8'}[w])).all():continue
     d=dense(x,w,True,3);ds.append((d,decode_dense(d)))
   l=dense(x,8,False,4);ly=decode_dense(l)
   for tau in (.1,.01,.001,.0001,.00001,0.):
    for joint in (False,True):
     cur,_=select(x,N,pre,tau,joint,False);dy=decode(cur)
     dd,yd=choose_spec(x,1,spec[1],tau,joint);sd,ys=choose_spec(x,2,spec[2],tau,joint)
     d,y=min((t for t in ds if passes(x,t[1],tau,joint)),key=lambda t:len(t[0]))
     cand={'curvature':(cur,dy),'dct':(dd,yd),'dst':(sd,ys),'dense_shuffle_zstd':(d,y),'lossless_zstd':(l,ly)}
     for m,dec in (('curvature',decode),('dct',decode_spec),('dst',decode_spec)):
      orig,_=cand[m];outer=compress(orig);restored=decompress(outer)
      if restored!=orig:raise RuntimeError('outer lossless')
      cand[m+'_outer_zstd']=(outer,dec(restored))
     for m in METHODS:
      data,y=cand[m]
      if not passes(x,y,tau,joint):raise RuntimeError('whole-file gate '+m)
      r,h,ha,mae=err(x,y)
      rows.append(dict(series=name,samples=M,criterion='joint' if joint else 'relL2',tau=tau,method=m,bytes=len(data),bits_per_value=8*len(data)/M,relL2=r,normalizedLinf=h,max_abs=ha,MAE=mae,stream_sha256=sha(data),decoded_sha256=sha(bytes64(y)),input_sha256=sha(b)))
      if joint and tau==.001:
       q=out/'primary_streams';q.mkdir(exist_ok=True);(q/(name+'_'+m+'.bin')).write_bytes(data)
   print('PASS',name,flush=True)
 with (out/'P10_M2B1_CASES.csv').open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 primary=[r for r in rows if r['tau']==.001 and r['criterion']=='joint'];totals={m:sum(r['bytes'] for r in primary if r['method']==m) for m in METHODS}
 summary=dict(status='OFFLINE_SYNTHETIC_BASELINE_PILOT_NOT_FINAL',series=len(fixtures),rows=len(rows),all_actual_reconstructions_passed=True,primary_joint_tau=.001,N=N,primary_totals=totals,versions=dict(python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__,blosc2=blosc2.__version__),zfp_run=False,sz3_run=False,prospective_data_access=False,final_holdouts_accessed=False,protocol_frozen=False,source_zip_sha256=PIN,decoder_distribution_bytes_charged=False)
 (out/'P10_M2B1_SUMMARY.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
 (out/'P10_M2B1_SHA256.txt').write_text(''.join(f'{sha(f.read_bytes())}  {f.relative_to(out).as_posix()}\n' for f in sorted(out.rglob('*')) if f.is_file()),encoding='utf-8')
 print(json.dumps(summary,indent=2));print('PASS',len(rows),'decoded full-series evaluations')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);run(p.parse_args().output)
