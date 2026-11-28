import unittest,struct,zlib,math, numpy as np
from p7_encoder import encode,combinadic_rank
from p7_decoder import decode,unrank,mask,width

class P7CodecTests(unittest.TestCase):
    def test_01_fixed_mask_size(self):
        self.assertEqual(int(mask(1).sum()),81)
        self.assertEqual(int(mask(2).sum()),81)
        self.assertFalse(np.array_equal(mask(1),mask(2)))
    def test_02_rank_unrank_all_small(self):
        for n in range(1,14):
            for k in range(0,n+1):
                for r in range(math.comb(n,k)):
                    if math.comb(n,k)>300:break
                    s=unrank(r,n,k)
                    self.assertEqual(combinadic_rank(s,n),r)
    def test_03_rank_bytes_with_k_zero(self):
        self.assertEqual(width(99,0),0)
    def test_04_roundtrip_zero_each_mode(self):
        for m in (0,1,2):
            b=encode(np.zeros(99),m)
            np.testing.assert_array_equal(decode(b),np.zeros(99))
    def test_05_roundtrip_sparse_masked(self):
        z=np.zeros(99);z[[0,1,7,21,30,88]]=np.array([0.125,-1.5,2,3,0.25,1.25]);
        y=(np.roll(z,1)+np.roll(z,-1))/2-z
        for m in (0,1,2):
            np.testing.assert_allclose(decode(encode(z,m)),y,atol=0,rtol=0)
    def test_06_roundtrip_wraparound(self):
        z=np.zeros(99);z[[98,0,1,2,70]]=np.array([1,2,3,4,5],dtype=np.float64)
        for m in (0,1,2):
            self.assertEqual(len(encode(z,m))>12,True)
            self.assertAlmostEqual(np.linalg.norm(decode(encode(z,m))-((np.roll(z,1)+np.roll(z,-1))/2-z)),0)
    def test_07_max_cardinality_rejected(self):
        z=np.ones(99);self.assertIsNone(encode(z,0))
    def test_08_crc(self):
        b=bytearray(encode(np.zeros(99),1));b[-1]^=1
        with self.assertRaises(ValueError):decode(b)
    def test_09_magic(self):
        b=bytearray(encode(np.zeros(99),0));b[0:4]=b'BAD!'
        body=b[:-4];b[-4:]=struct.pack('<I',zlib.crc32(body)&0xffffffff)
        with self.assertRaises(ValueError):decode(b)
    def test_10_invalid_mode(self):
        b=bytearray(encode(np.zeros(99),0));b[5]=9
        body=b[:-4];b[-4:]=struct.pack('<I',zlib.crc32(body)&0xffffffff)
        with self.assertRaises(ValueError):decode(b)
    def test_11_trailing_bytes(self):
        b=encode(np.zeros(99),0);body=b[:-4]+b'X';bad=body+struct.pack('<I',zlib.crc32(body)&0xffffffff)
        with self.assertRaises(ValueError):decode(bad)
    def test_12_invalid_noncanonical_rank(self):
        b=encode(np.zeros(99),0)
        # 98 indices cannot be sparse; exercise unrank validation directly.
        with self.assertRaises(ValueError):unrank(math.comb(99,4),99,4)
    def test_13_nonfinite_reject(self):
        z=np.zeros(99);z[0]=float('inf')
        with self.assertRaises(ValueError):encode(z,1)
    def test_14_zero_entries_in_coef_error(self):
        z=np.zeros(99);z[[1,2]]=0.0
        for m in (0,1,2):self.assertEqual(len(encode(z,m)),13+(int(m!=0)))
    def test_15_same_frame_header_overheads(self):
        z=np.zeros(99);z[2]=1
        for m in (0,1,2):
            self.assertTrue(encode(z,m).startswith(b'L7S1'))
            self.assertEqual(len(decode(encode(z,m))),99)

if __name__=='__main__':unittest.main(verbosity=2)
