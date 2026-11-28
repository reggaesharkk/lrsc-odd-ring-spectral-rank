"""Adversarial P2J tests; no historical sources or final data required."""
import math
import struct
import unittest
import zlib

import numpy as np
from p2j_decoder import decode
from p2j_encoder import Encoder, Selection
from p2j_metric import relative_l2, passes

N=99


def p2b(values, precision=2, compression=1, *, mode=0, version=1, length=N, trailing=b''):
    fmt={2:'e',4:'f',8:'d'}[precision]
    raw=struct.pack('<'+fmt*N,*map(float,values))
    payload=zlib.compress(raw,9) if compression==1 else raw
    body=struct.pack('<4sBBBBH',b'P2B1',version,mode,precision,compression,length)+payload+trailing
    return body+struct.pack('<I',zlib.crc32(body)&0xffffffff)


def p2c(positions,values, *, mode=0, version=1, length=N):
    body=(struct.pack('<4sBBH',b'L3C1',version,mode,length)+
          bytes((len(positions),))+bytes(positions)+
          struct.pack('<'+len(values)*'e',*values))
    return body+struct.pack('<I',zlib.crc32(body)&0xffffffff)


class FakeP2B:
    @staticmethod
    def pack_float(values,precision):
        return struct.pack('<'+{2:'e',4:'f',8:'d'}[precision]*N,*map(float,values))
    @staticmethod
    def make_blob(mode,precision,compression,payload):
        assert mode == 0
        body=struct.pack('<4sBBBBH',b'P2B1',1,0,precision,compression,N)+(
            zlib.compress(payload,9) if compression else payload)
        return body+struct.pack('<I',zlib.crc32(body)&0xffffffff)


class FakeP2C:
    @staticmethod
    def encode(y,mode):
        assert mode == 0
        return p2c([],[])


class TestP2J(unittest.TestCase):
    def setUp(self):
        self.encoder=Encoder.__new__(Encoder)
        self.encoder.p2b=FakeP2B
        self.encoder.p2c=FakeP2C

    def test_metric_tiny_nonzero_not_zero(self):
        y=[1e-320]*N
        self.assertEqual(relative_l2(y,[0.0]*N),1)
        self.assertFalse(passes(y,[0.0]*N))

    def test_metric_huge_no_overflow(self):
        y=[1e308]*N
        self.assertEqual(relative_l2(y,[0.0]*N),1)
        self.assertEqual(relative_l2(y,y),0)
        self.assertFalse(passes(y,[-1e308]*N))

    def test_metric_zero_rule(self):
        self.assertEqual(relative_l2([0.0]*N,[0.0]*N),0)
        self.assertEqual(relative_l2([0.0]*N,[1e-320]*N),math.inf)

    def test_metric_nonfinite_malformed_shape(self):
        self.assertEqual(relative_l2([1]*N,[math.nan]*N),math.inf)
        self.assertEqual(relative_l2([1]*N,[math.inf]*N),math.inf)
        self.assertEqual(relative_l2([1]*N,[0]*98),math.inf)
        self.assertEqual(relative_l2([math.nan]*N,[0]*N),math.inf)

    def test_metric_tolerance_boundary(self):
        y=[1.0]*N
        self.assertTrue(passes(y,[0.9995]*N))
        self.assertFalse(passes(y,[0.998]*N))

    def test_p2c_zero_and_cluster(self):
        self.assertEqual(decode(p2c([],[])),(0.0,)*N)
        positions=[0,1,98]
        values=[1.0,-1.0,2.0]
        d=decode(p2c(positions,values))
        self.assertEqual(len(d),N)
        self.assertEqual(d[0], 0.5*(-1+2)-1)

    def test_p2c_repeated_unsorted_out_of_bounds(self):
        for positions in ([3,3],[8,2],[0,99]):
            with self.subTest(positions=positions):
                with self.assertRaises(ValueError):
                    decode(p2c(positions,[1.0,2.0]))

    def test_p2c_format_mutations(self):
        for args in (dict(mode=1), dict(version=2), dict(length=98)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    decode(p2c([5],[0.25],**args))

    def test_p2c_99_coefficients(self):
        values=[0.125]*N
        self.assertEqual(len(decode(p2c(list(range(N)),values))),N)

    def test_p2b_all_three_locked_modes(self):
        for precision,comp in ((2,1),(4,0),(8,0)):
            with self.subTest(precision=precision):
                blob=p2b([0.25]*N,precision,comp)
                self.assertEqual(decode(blob),(0.25,)*N)

    def test_p2b_unsupported_modes(self):
        for args in (dict(mode=2),dict(version=2),dict(length=100),
                     dict(precision=2,compression=0),dict(precision=8,compression=1)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    decode(p2b([0.25]*N,**args))

    def test_bomb_and_trailing_compressed_data(self):
        packed=zlib.compress(b'A'*10000)
        body=struct.pack('<4sBBBBH',b'P2B1',1,0,2,1,N)+packed
        blob=body+struct.pack('<I',zlib.crc32(body)&0xffffffff)
        with self.assertRaises(ValueError):
            decode(blob)
        with self.assertRaises(ValueError):
            decode(p2b([0.25]*N,trailing=b'JUNK'))

    def test_crc_truncation_unknown_magic(self):
        blob=p2c([1],[1.0])
        bad=bytearray(blob)
        bad[-1]^=1
        for candidate in (bytes(bad),blob[:-1],b'FAIL'+blob[4:]):
            with self.subTest(candidate=candidate[:6]):
                with self.assertRaises(ValueError):
                    decode(candidate)

    def test_signed_zero_fallback_exact(self):
        y=np.array([(-0.0 if i%2 else 0.0) for i in range(N)])
        blob=p2b(y,8,0)
        raw=blob[10:-4]
        self.assertEqual(raw,struct.pack('<'+'d'*N,*y))
        self.assertEqual(decode(blob),tuple(y))

    def test_encoder_safely_falls_to_raw64_tiny(self):
        y=np.full(N,1e-320,dtype=np.float64)
        chosen=self.encoder.encode(y)
        self.assertEqual(chosen.mode,'P2B:dense_fp64_raw')
        self.assertEqual(chosen.error,0)
        self.assertEqual(len(chosen.blob),806)

    def test_encoder_safely_falls_to_raw64_huge(self):
        y=np.full(N,1e308,dtype=np.float64)
        chosen=self.encoder.encode(y)
        self.assertEqual(chosen.mode,'P2B:dense_fp64_raw')
        self.assertEqual(chosen.error,0)

    def test_encoder_dense_vs_sparse(self):
        y=np.full(N,0.25,dtype=np.float64)
        chosen=self.encoder.encode(y)
        self.assertEqual(chosen.mode,'P2B:dense_fp16_zlib')
        z=np.zeros(N)
        chosen_zero=self.encoder.encode(z)
        self.assertEqual(chosen_zero.mode,'P2C:index')

    def test_encoder_rejects_invalid_input(self):
        for x in (np.ones(98),np.full(N,float('nan')),np.full(N,float('inf'))):
            with self.assertRaises(ValueError):
                self.encoder.encode(x)

    def test_policy_numeric_tie(self):
        items=[Selection(b'123','P2C:index',0.0,1),Selection(b'456','P2B:dense_fp16_zlib',0.0,0)]
        self.assertEqual(min(items,key=lambda x:(len(x.blob),x.priority)).mode,'P2B:dense_fp16_zlib')

    def test_p2b_signed_zero_preservation(self):
        y=[-0.0]*N
        rec=decode(p2b(y,8,0))
        self.assertTrue(all(math.copysign(1.0,x)<0 for x in rec))


if __name__ == '__main__':
    unittest.main()
