"""Create fixed byte streams once; replay reads them, never regenerates."""
import json, hashlib, struct
from pathlib import Path
from wire_encoder import header,raw,sparse,LADDER
from p10_m0_math import reconstruct_prefix
P=Path(__file__).parent/'fixtures';P.mkdir(exist_ok=True)
records=[]
def record(name,N,frames,expected):
    b=header(len(expected),N)+b''.join(frames); (P/(name+'.bin')).write_bytes(b)
    records.append({'id':name,'samples':len(expected),'bytes':len(b),'wire_sha256':hashlib.sha256(b).hexdigest(),'expected_output_sha256':hashlib.sha256(struct.pack('<'+'d'*len(expected),*expected)).hexdigest()})
for N in (128,256):
    for n in (3,7,17,N):
        for k in LADDER:
            if k>n-2:continue
            for q in ((3,) if k==0 else (0,1,2)):
                for a32 in (False,True):
                    pos=[(j*(n-2))//k for j in range(k)] if k else []
                    # Dyadic exact coefficients/anchors in all tested formats.
                    c=[(-1)**j*(j+1)/128 for j in range(k)]
                    a,b=1.25,-2.75
                    record(f'n{N}_tail{n}_k{k}_q{q}_a{int(a32)}',N,[sparse(n,a,b,pos,c,q,a32,-3)],reconstruct_prefix(n,a,b,{j+1:v for j,v in zip(pos,c)}))
    x=[-0.0,0.0,1.5,-2.25]*(N//4)
    record(f'n{N}_mixed',N,[raw(x),sparse(7,1.25,-2.75,[0,4],[.125,-.25],1,True,2)],x+list(reconstruct_prefix(7,1.25,-2.75,{1:.125,5:-.25})))
    for n in (1,2,N):
        record(f'n{N}_raw{n}',N,[raw([-0.0]*n)],[-0.0]*n)
(P/'index.json').write_bytes((json.dumps(records,sort_keys=True,indent=2)+'\n').encode())
print(len(records),'fixtures')
