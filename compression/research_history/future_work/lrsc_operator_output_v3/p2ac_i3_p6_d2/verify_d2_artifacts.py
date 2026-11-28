"""Independent stdlib-only artifact consistency verifier, no source imports."""
import argparse,csv,hashlib,json,collections
from pathlib import Path

EXPECTED_SOURCE_DIGESTS={
 'development_outputs.npy':'369f9149e367020fd5b9c8a1022f7fbf7a96586cd9f183b94e2e0bf745587168',
 'development_index.json':'4da31d575e36f975545c6fb5aa1399f1e6fa990e7ee5a804e906b6700ec7ecba',
 'P6_CASES.csv':'ce5cbc7348bf058dfe7d77aedd961de00cc3906e346c3e79d04a7fca1511c35e',
 'lrsc_p5_model.py':'804a387770f4cefac34f4a9b2e40483da450534bc162e097f9c0c7553a36401e',
 'p6_codec.py':'ffea57a86c6fbf13b7c6890136137911a4b29b43ef1f1c45426433d570d31b65'}

def digest(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()

def verify(p):
 p=Path(p)
 sha_file=p/'P6_D2_EVIDENCE_SHA256.txt'
 manifest=dict((k,v) for v,k in (ln.split('  ',1) for ln in sha_file.read_text().splitlines()))
 assert set(manifest)=={'P6_D2_ALL_CANDIDATES.csv','P6_D2_DIAGNOSTIC_SUMMARY.json'}
 for fname,h in manifest.items():assert digest(p/fname)==h, fname
 with (p/'P6_D2_ALL_CANDIDATES.csv').open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 r=json.loads((p/'P6_D2_DIAGNOSTIC_SUMMARY.json').read_text())
 assert r['source_sha256']==EXPECTED_SOURCE_DIGESTS
 assert len(rows)==2112 and r['rows']==2112 and r['samples']==96
 tally=collections.Counter((z['candidate'],int(z['index'])) for z in rows)
 assert set(tally)=={(m,i) for m in ['split_only','lrsc_masked','orbit_shift_control','fourier_control'] for i in range(96)}
 assert set(tally.values())=={1,7}
 for i in range(96):
  assert tally['split_only',i]==1
  for m in ['lrsc_masked','orbit_shift_control','fourier_control']:assert tally[m,i]==7
 for z in rows:
  assert int(z['candidate_bytes'])==int(z['frame_bytes'])+int(z['coeff_index_bytes'])+int(z['even_payload_bytes'])+int(z['odd_payload_bytes'])
  assert int(z['extra_bytes_over_dense'])==int(z['candidate_bytes'])-int(z['dense_bytes'])
  assert z['meets_tolerance']=='True' and float(z['relative_l2'])<=0.001
 assert sum(int(z['candidate_bytes']) for z in rows if z['candidate']=='split_only')==18042
 assert r['fully_framed_dense_baseline_bytes']==14417
 for mode,total in [('lrsc_masked',20265),('orbit_shift_control',20266),('fourier_control',20326)]:
  l=[z for z in rows if z['candidate']==mode]
  winners=[min((z for z in l if int(z['index'])==i),key=lambda z:(int(z['candidate_bytes']),int(z['k']))) for i in range(96)]
  assert sum(int(z['candidate_bytes']) for z in winners)==total
  assert all(int(z['candidate_bytes'])>int(z['dense_bytes']) for z in winners)
  assert all(int(z['k'])==1 for z in winners)
 assert r['independent_decoder_implementation_used'] is False
 assert not r['preregistration_frozen'] and r['new_prospective_requests']==0 and r['final_holdouts_evaluated']==0
 return len(rows)

if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--directory',default=str(Path(__file__).parent));z=a.parse_args()
 print('PASS: audited',verify(z.directory),'candidate records; byte accounting, source pins and SHA manifests agree')
