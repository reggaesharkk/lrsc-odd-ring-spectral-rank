import csv,sys
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parent
def read(name):
    with (root/name).open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
a=read('P10_M2A_CASES.csv')
b=read('P10_M2B1_CASES.csv')
native=read('native.csv')
by=defaultdict(list)
for r in b:
    if not r['method'].startswith('curvature'):by[r['series'],r['criterion'],float(r['tau'])].append((int(r['bytes']),r['method'],r['relL2'],r['normalizedLinf']))
for r in native:
    if r['status']=='PASS':by[r['series'],'joint' if 'joint' in r['criterion'] else 'relL2',float(r['tau'])].append((int(r['bytes']),r['method'],r['relative_l2'],r['range_normalized_max']))
wins=[]
for r in a:
    k=r['series'],r['criterion'],float(r['tau'])
    if r['N']!='256' or r['method']!='sparse_curvature' or not by[k]:continue
    n,method,l2,linf=min(by[k]); size=int(r['bytes'])
    if size>=n:continue
    wins.append(dict(**r,baseline=method,baseline_bytes=n,baseline_relL2=l2,baseline_normalizedLinf=linf,savings_percent=100*(n-size)/n,baseline_to_codec=n/size,raw_to_codec=int(r['raw_input_bytes'])/size))
with (root/'wins.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=wins[0]);w.writeheader();w.writerows(wins)
for r in wins:
    if r['criterion']=='joint' and float(r['tau'])==.001:print(r['series'],r['samples'],r['baseline'],r['baseline_bytes'],r['bytes'],r['relL2'],r['normalizedLinf'],r['curvature_blocks'])
