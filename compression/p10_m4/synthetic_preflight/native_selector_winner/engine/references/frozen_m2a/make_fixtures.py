"""Local synthetic development only; output files become fixed inputs for replays."""
import math,struct,random,json,hashlib
from pathlib import Path
p=Path(__file__).parent/'fixtures';p.mkdir(exist_ok=True)
M=1025;r=random.Random(882731);x=list(range(M)); walk=[];a=0.
for i in x:a+=r.gauss(0,1);walk.append(a)
series={
 'zero':[0.]*M,'affine':[0.125*i-64 for i in x],
 'piecewise_linear':[0.05*i+0.3*max(i-103,0)-0.6*max(i-411,0)+0.18*max(i-822,0) for i in x],
 'smooth_sine':[math.sin(i*.027)+.4*math.sin(i*.004) for i in x],
 'chirp':[math.sin(.00025*i*i) for i in x],
 'steps':[float((i//79)%3-1) for i in x],
 'rough_noise':[r.gauss(0,1) for i in x], 'random_walk':walk,
 'decimal_sensor':[round(20+4*math.sin(.02*i)+r.gauss(0,.1),1) for i in x],
 'large_offset':[1e9+.1*math.sin(i*.03) for i in x],
 'single_spike':[100. if i==499 else 0. for i in x],
 'near_zero_blocks':[1e-9*math.sin(i) if 256<=i<768 else math.sin(i*.01) for i in x],
 'tail2':[float(i) for i in range(258)]}
meta={}
for key,v in series.items():
 b=struct.pack('<'+'d'*len(v),*v);(p/(key+'.f64')).write_bytes(b);meta[key]={'samples':len(v),'sha256':hashlib.sha256(b).hexdigest()}
(p/'index.json').write_text(json.dumps(meta,indent=2,sort_keys=True)+'\n')
