"""Portable P2M unit and archived-stream tests. Never accesses local D: drive."""
from __future__ import annotations
import csv
import hashlib
import math
from pathlib import Path
import struct
import tempfile
import unittest
import zlib
import numpy as np
from lrsc_p2m import Encoder, Selection, decode, relative_l2, passes
from lrsc_p2m.encoder import _dense, _p2c_index

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT/'reference'
N = 99


def digest(b):
    return hashlib.sha256(b).hexdigest()


def make_p2c(positions, values, version=1, mode=0, n=99):
    body=(struct.pack('<4sBBH',b'L3C1',version,mode,n)
          +bytes((len(positions),))+bytes(positions)
          +struct.pack('<'+'e'*len(values),*values))
    return body + struct.pack('<I', zlib.crc32(body)&0xffffffff)


def make_p2b(values, precision=2, compression=1, version=1, mode=0, n=99, trailing=b''):
    raw=struct.pack('<'+{2:'e',4:'f',8:'d'}[precision]*N,*map(float,values))
    body=struct.pack('<4sBBBBH',b'P2B1',version,mode,precision,compression,n)+(
        zlib.compress(raw,9) if compression==1 else raw)+trailing
    return body + struct.pack('<I', zlib.crc32(body)&0xffffffff)


class TestP2M(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoder = Encoder()

    def test_portable_construction_needs_no_root(self):
        self.assertEqual(self.encoder.MODES['P2C:index'],1)

    def test_robust_tiny_nonzero(self):
        y=[1e-320]*N
        self.assertEqual(relative_l2(y,[0.0]*N),1.0)
        self.assertFalse(passes(y,[0.0]*N))

    def test_robust_huge_finite(self):
        y=[1e308]*N
        self.assertEqual(relative_l2(y,[0.0]*N),1)
        self.assertEqual(relative_l2(y,y),0)
        self.assertFalse(passes(y,[-1e308]*N))

    def test_zero_and_invalid_metric(self):
        self.assertEqual(relative_l2([0.0]*N,[0.0]*N),0)
        self.assertTrue(math.isinf(relative_l2([0.0]*N,[1e-320]*N)))
        self.assertTrue(math.isinf(relative_l2([0.0]*N,[0.0]*98)))
        self.assertTrue(math.isinf(relative_l2([0.0]*N,[float('nan')]*N)))

    def test_metric_threshold(self):
        self.assertTrue(passes([1.0]*N,[0.9995]*N))
        self.assertFalse(passes([1.0]*N,[0.998]*N))

    def test_zero_selects_index(self):
        got=self.encoder.encode(np.zeros(N))
        self.assertEqual((got.mode,len(got.blob),got.error),('P2C:index',13,0.0))

    def test_dense_constant(self):
        got=self.encoder.encode(np.full(N,0.25))
        self.assertEqual(got.mode,'P2B:dense_fp16_zlib')
        self.assertEqual(tuple(decode(got.blob)),(0.25,)*N)

    def test_tiny_fallback_exact(self):
        got=self.encoder.encode(np.full(N,1e-320))
        self.assertEqual(got.mode,'P2B:dense_fp64_raw')
        self.assertEqual(len(got.blob),806)
        self.assertEqual(got.error,0)

    def test_huge_fallback_exact(self):
        got=self.encoder.encode(np.full(N,1e308))
        self.assertEqual(got.mode,'P2B:dense_fp64_raw')
        self.assertEqual(got.error,0)

    def test_fp32_fallback(self):
        # A small non-FP16-representable signal but exactly representable FP32.
        y=np.full(N,np.float64(1e-10))
        got=self.encoder.encode(y)
        self.assertIn(got.mode,('P2B:dense_fp32_raw','P2B:dense_fp64_raw'))
        self.assertLessEqual(got.error,0.001)

    def test_bad_input_rejected(self):
        for invalid in (np.ones(98),np.full(N,np.nan),np.full(N,np.inf),
                        [[1.0]*N],['not-a-number']*N):
            with self.subTest(invalid=np.shape(invalid)):
                with self.assertRaises(ValueError):
                    self.encoder.encode(invalid)

    def test_determinism(self):
        rng=np.random.default_rng(2106)
        for y in (rng.normal(size=N),np.zeros(N),np.sin(2*np.pi*np.arange(N)/N)):
            self.assertEqual(self.encoder.encode(y).blob,self.encoder.encode(y).blob)

    def test_priority_dense_first(self):
        d=Selection(b'123','P2B:dense_fp16_zlib',0,0)
        s=Selection(b'456','P2C:index',0,1)
        self.assertEqual(min((s,d),key=lambda x:(len(x.blob),x.priority)),d)

    def test_p2c_index_structure(self):
        z=np.zeros(N);z[10:13]=[0.5,0.75,0.5];z[40:42]=[0.25,0.125]
        y=(np.roll(z,1)+np.roll(z,-1))*0.5-z
        blob=_p2c_index(y)
        self.assertIsNotNone(blob)
        self.assertEqual(blob[:4],b'L3C1')
        self.assertLessEqual(relative_l2(y,decode(blob)),1e-10)

    def test_p2c_index_rejects_dense_support(self):
        rng=np.random.default_rng(23)
        y=rng.normal(size=N)
        # No promise how inverse median behaves for arbitrary dense output;
        # if it returns a blob, that blob must have sparse support under N/2.
        blob=_p2c_index(y)
        if blob is not None:
            self.assertLess(blob[8],N/2)

    def test_raw64_signed_zero_bits(self):
        y=np.asarray([(-0.0 if i%2 else 0.0) for i in range(N)],dtype=np.float64)
        blob=_dense(y,8,0)
        self.assertEqual(blob[10:-4],struct.pack('<99d',*y))
        decoded=decode(blob)
        self.assertTrue(all(math.copysign(1.0,decoded[i])<0 for i in range(1,N,2)))

    def test_corruption_and_unknown_magic(self):
        blob=self.encoder.encode(np.zeros(N)).blob
        corrupt=bytearray(blob);corrupt[-1]^=1
        for candidate in (bytes(corrupt),blob[:-1],b'NOPE'+blob[4:]):
            with self.subTest(blob=candidate[:6]):
                with self.assertRaises(ValueError):decode(candidate)

    def test_p2c_malformed_indices(self):
        for positions in ([1,1],[98,2],[0,99]):
            with self.subTest(positions=positions):
                with self.assertRaises(ValueError):decode(make_p2c(positions,[1.0,2.0]))

    def test_p2c_malformed_version_and_mode(self):
        for kwargs in ({'version':2},{'mode':1},{'n':98}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):decode(make_p2c([1],[1.0],**kwargs))

    def test_p2b_all_locked_decodes(self):
        for p,c in ((2,1),(4,0),(8,0)):
            with self.subTest(precision=p,compression=c):
                self.assertEqual(decode(make_p2b([0.25]*N,p,c)),(0.25,)*N)

    def test_p2b_rejects_unsupported_modes(self):
        for kwargs in ({'version':2},{'mode':2},{'n':98},{'compression':0},
                       {'precision':8,'compression':1}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):decode(make_p2b([0.25]*N,**kwargs))

    def test_zlib_bomb_and_trailing_rejected(self):
        body=struct.pack('<4sBBBBH',b'P2B1',1,0,2,1,N)+zlib.compress(b'A'*10000)
        blob=body+struct.pack('<I',zlib.crc32(body)&0xffffffff)
        for candidate in (blob,make_p2b([0.25]*N,trailing=b'JUNK')):
            with self.assertRaises(ValueError):decode(candidate)

    def test_archived_142_vectors(self):
        with (REF/'p2j_cases.csv').open(newline='',encoding='utf-8-sig') as f:
            cases=list(csv.DictReader(f))
        with (REF/'p2k_fingerprints.csv').open(newline='',encoding='utf-8-sig') as f:
            fingerprints=list(csv.DictReader(f))
        self.assertEqual((len(cases),len(fingerprints)),(142,142))
        total=0; counts={}; found=[]
        for i,(case,fp) in enumerate(zip(cases,fingerprints)):
            self.assertEqual(int(case['index']),i)
            self.assertEqual(int(fp['index']),i)
            blob=(REF/'winner_streams'/f'{i:04d}.bin').read_bytes()
            self.assertEqual(digest(blob),case['stream_sha256'])
            self.assertEqual(digest(blob),fp['stream_sha256'])
            self.assertEqual(len(blob),int(case['encoded_bytes']))
            vec=decode(blob)
            h=digest(struct.pack('<99d',*vec))
            self.assertEqual(h,fp['decoded_fp64_sha256'])
            self.assertEqual(case['mode'],fp['selected_mode'])
            bad=bytearray(blob);bad[-1]^=1
            with self.assertRaises(ValueError):decode(bad)
            total+=len(blob)
            counts[case['mode']]=counts.get(case['mode'],0)+1
            found.append(h)
        self.assertEqual(total,12251)
        self.assertEqual(counts,{'P2C:index':117,'P2B:dense_fp16_zlib':25})
        combined=digest(('\n'.join(found)+'\n').encode())
        self.assertEqual(combined,'d69437ef604cc8d583f7a79ec1e7c6a591df2e4526312af0cda3ea14166ee8fb')

    def test_cli_without_local_workspace(self):
        from subprocess import run
        import sys
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory)
            y=np.zeros(N,dtype='<f8')
            np.save(d/'source.npy',y,allow_pickle=False)
            p=run([sys.executable,'-B','-m','lrsc_p2m','encode',str(d/'source.npy'),str(d/'out.bin')],
                  cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertEqual((d/'out.bin').read_bytes(),self.encoder.encode(y).blob)
            p=run([sys.executable,'-B','-m','lrsc_p2m','decode',str(d/'out.bin'),str(d/'result.npy')],
                  cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
            np.testing.assert_array_equal(np.load(d/'result.npy',allow_pickle=False),y)


if __name__=='__main__':
    unittest.main()
