import math
import struct
import unittest
import zlib
import numpy as np
from lrsc_p5_model import N,setup,dictionary,robust_relative_l2,stencil
from lrsc_p5_encoder import dense_candidates,sparse_candidate,frame
from lrsc_p5_decoder import decode,independent_dictionary

class MechanismTests(unittest.TestCase):
    def test_01_original_mask_is_symmetric(self):
        m,other,_=setup()
        self.assertTrue(np.array_equal(m,m[(-np.arange(N))%N]))
        self.assertTrue(np.array_equal(other,other[(-np.arange(N))%N]))
        self.assertFalse(np.array_equal(m,other))
    def test_02_expected_rank_mask(self):
        m,other,h=setup()
        self.assertEqual(int(m[:50].sum()),41)
        self.assertEqual(int(other[:50].sum()),41)
        self.assertTrue(np.isfinite(h).all())
    def test_03_independent_dictionary_values(self):
        for mid in (1,2,3):
            np.testing.assert_allclose(dictionary(mid),independent_dictionary(mid),rtol=1e-13,atol=1e-13)
    def test_04_roundtrip_analytic_channel_each_model(self):
        for mid in (1,2,3):
            y=0.125*dictionary(mid)[:,8]
            blob=sparse_candidate(y,mid)
            self.assertIsNotNone(blob)
            self.assertLessEqual(robust_relative_l2(y,decode(blob)),0.001)
            self.assertLess(len(blob),100)
    def test_05_zero_vector(self):
        for mid in (1,2,3):
            blob=sparse_candidate(np.zeros(N),mid)
            self.assertEqual(len(blob),12)
            np.testing.assert_array_equal(decode(blob),np.zeros(N))
    def test_06_raw64_bit_exact(self):
        y=np.array([((-1)**i)*0.1*(i+1) for i in range(N)],dtype=np.float64)
        blob=dense_candidates(y)['raw64']
        self.assertTrue(np.array_equal(decode(blob).view(np.uint64),y.view(np.uint64)))
    def test_07_bad_crc_rejected(self):
        blob=bytearray(sparse_candidate(np.zeros(N),1));blob[-1]^=1
        with self.assertRaises(ValueError):decode(blob)
    def test_08_bad_header_rejected(self):
        blob=frame(1,b'')
        body=b'NOPE'+blob[4:-4]
        mutated=body+struct.pack('<I',zlib.crc32(body)&0xffffffff)
        with self.assertRaises(ValueError):decode(mutated)
    def test_09_duplicate_index_rejected(self):
        blob=frame(1,b'\x01'+struct.pack('<e',0.25)+b'\x01'+struct.pack('<e',0.25),2)
        with self.assertRaises(ValueError):decode(blob)
    def test_10_nonfinite_rejected(self):
        y=np.zeros(N);y[0]=float('nan')
        with self.assertRaises(ValueError):dense_candidates(y)
    def test_11_large_values_relative_error_stable(self):
        x=np.full(N,1e200);y=np.zeros(N)
        self.assertAlmostEqual(robust_relative_l2(x,y),1.)
    def test_12_small_values_relative_error_stable(self):
        x=np.full(N,1e-220);y=np.zeros(N)
        self.assertAlmostEqual(robust_relative_l2(x,y),1.)
    def test_13_dense_fallback_when_sparse_not_good(self):
        y=np.random.default_rng(42).normal(size=N)
        blob=dense_candidates(y)['raw64'];self.assertEqual(len(blob),804)
    def test_14_bogus_dictionary_mode_rejected(self):
        with self.assertRaises(ValueError):decode(frame(17,b''))
    def test_15_dense_trailing_bytes_rejected(self):
        y=np.zeros(N);blob=frame(4,zlib.compress(np.zeros(N,dtype='<f2').tobytes())+b'junk')
        with self.assertRaises(ValueError):decode(blob)

if __name__=='__main__':unittest.main(verbosity=2)
