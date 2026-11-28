"""P2Q hostile-format and numerical tests; no source/holdout I/O."""
from __future__ import annotations
import hashlib
import math
import struct
import unittest
import zlib
import numpy as np
from p2q.decoder import decode, N
from p2q.encoder import dense, sparse_index
from p2q.experiment import trial, stable_error, generic_search
from p2q.zstd_backend import compress, decompress_exact, implementation

class TestP2Q(unittest.TestCase):
    def setUp(self):
        self.zero=np.zeros(N,dtype=np.float64)
        self.sig=np.sin(np.arange(N)*0.34)
    def test_01_raw64(self):
        self.assertEqual(tuple(self.sig),decode(dense(self.sig,0)))
    def test_02_raw32(self):
        self.assertLess(stable_error(self.sig,decode(dense(self.sig,1))),1e-6)
    def test_03_zlib(self):
        self.assertLess(stable_error(self.sig,decode(dense(self.sig,2))),.001)
    def test_04_zstd(self):
        self.assertLess(stable_error(self.sig,decode(dense(self.sig,3))),.001)
    def test_05_zstd_library_present(self):
        self.assertTrue(implementation()['backend'])
    def test_06_zstd_truncated(self):
        frame=compress(b'abc'*66)
        with self.assertRaises(ValueError):decompress_exact(frame[:-2],198)
    def test_07_zstd_extra_frame(self):
        frame=compress(b'a'*198)
        with self.assertRaises(ValueError):decompress_exact(frame+frame,198)
    def test_08_zstd_oversized_limit(self):
        with self.assertRaises(ValueError):decompress_exact(compress(b'a'*198),2000)
    def test_09_generic_zero_support(self):
        self.assertEqual(decode(sparse_index(self.zero,0)),tuple(self.zero))
        self.assertEqual(len(sparse_index(self.zero,0)),13)
    def test_10_generic_fp16_support_count(self):
        x=np.zeros(N);x[[1,8,98]]=[.5,-2.,3.]
        self.assertEqual(len(sparse_index(x,3)),22)
        self.assertEqual(tuple(x),decode(sparse_index(x,3)))
    def test_11_generic_topk_deterministic(self):
        x=np.ones(N)
        self.assertEqual(sparse_index(x,5),sparse_index(x,5))
        self.assertEqual([0,1,2,3,4],list(sparse_index(x,5)[9:14]))
    def test_12_generic_invalid_K(self):
        for k in (-1,100,False,1.5):
            with self.assertRaises(ValueError):sparse_index(self.sig,k)
    def test_13_generic_nonsorted_rejected(self):
        b=bytearray(sparse_index(self.sig,2));b[9]=3;b[10]=3
        b[-4:]=struct.pack('<I',zlib.crc32(b[:-4]) & 0xffffffff)
        with self.assertRaises(ValueError):decode(b)
    def test_14_generic_oob_rejected(self):
        b=bytearray(sparse_index(self.sig,1));b[9]=255
        b[-4:]=struct.pack('<I',zlib.crc32(b[:-4]) & 0xffffffff)
        with self.assertRaises(ValueError):decode(b)
    def test_15_generic_malformed_length(self):
        b=bytearray(sparse_index(self.sig,4));b[8]=5
        b[-4:]=struct.pack('<I',zlib.crc32(b[:-4]) & 0xffffffff)
        with self.assertRaises(ValueError):decode(b)
    def test_16_corrupt_crc(self):
        for b in [dense(self.sig,0),dense(self.sig,1),dense(self.sig,2),dense(self.sig,3),sparse_index(self.sig,3)]:
            c=bytearray(b);c[-1]^=1
            with self.assertRaises(ValueError):decode(c)
    def test_17_wrong_version(self):
        b=bytearray(dense(self.sig,0));b[4]=2;b[-4:]=struct.pack('<I',zlib.crc32(b[:-4]) & 0xffffffff)
        with self.assertRaises(ValueError):decode(b)
    def test_18_excessive_blob(self):
        with self.assertRaises(ValueError):decode(b'A'*4097)
    def test_19_zlib_trailing_data(self):
        b=bytearray(dense(self.sig,2));b[-4:-4]=b'BAD'
        b[-4:]=struct.pack('<I',zlib.crc32(b[:-4]) & 0xffffffff)
        with self.assertRaises(ValueError):decode(b)
    def test_20_small_fp32_fallback(self):
        a=np.full(N,1e-250)
        self.assertGreater(stable_error(a,decode(dense(a,1))),0.5)
    def test_21_huge_fp16_fail_closed(self):
        a=np.full(N,1e300)
        with self.assertRaises(ValueError):dense(a,2)
        self.assertEqual(tuple(a),decode(dense(a,0)))
    def test_22_zero_rule(self):
        self.assertEqual(stable_error(self.zero,decode(dense(self.zero,0))),0)
        self.assertTrue(math.isinf(stable_error(self.zero,np.ones(N))))
    def test_23_signed_zero_raw64(self):
        a=np.zeros(N);a[3]=-0.0
        b=dense(a,0)
        self.assertEqual(struct.unpack('<Q',b[10+3*8:10+4*8])[0],0x8000000000000000)
    def test_24_reject_nan(self):
        a=self.sig.copy();a[8]=np.nan
        with self.assertRaises(ValueError):dense(a,0)
    def test_25_reject_inf(self):
        a=self.sig.copy();a[8]=np.inf
        with self.assertRaises(ValueError):sparse_index(a,9)
    def test_26_identity_all_present(self):
        a=np.ones(N)
        self.assertEqual(len(sparse_index(a,99)),13+99*3)
        self.assertEqual(decode(sparse_index(a,99)),tuple(a))
    def test_27_identity_search_zero(self):
        t=generic_search(self.zero)
        self.assertEqual(len(t.blob),13)
        self.assertEqual(t.error,0)
    def test_28_generic_search_single(self):
        y=np.zeros(N);y[7]=1
        t=generic_search(y)
        self.assertEqual(len(t.blob),16)
        self.assertIn('K1',t.label)
    def test_29_raw64_complete_bytes(self):
        self.assertEqual(len(dense(self.zero,0)),806)
        self.assertEqual(len(dense(self.zero,1)),410)
    def test_30_zstd_crc_corruption(self):
        b=bytearray(dense(self.sig,3));b[17]^=1
        with self.assertRaises(ValueError):decode(b)

if __name__=='__main__':unittest.main()
