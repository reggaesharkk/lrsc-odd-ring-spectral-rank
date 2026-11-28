"""Developer tests for P2B1 binary format and independent decoder."""
import math
import struct
import unittest
import zlib

import numpy as np
from v3p2b_decoder import decode, HEADER, MAGIC
from v3p2b_benchmark import encode_candidates, make_blob, rel_error


class TestV3P2B(unittest.TestCase):
    def test_21_variants_on_zero(self):
        signal = np.zeros(99, dtype=np.float64)
        blobs = list(encode_candidates(signal))
        self.assertEqual(len(blobs), 21)
        for label, mode, blob in blobs:
            with self.subTest(label=label):
                np.testing.assert_array_equal(decode(blob), signal)

    def test_variants_on_structured_signal(self):
        z = np.zeros(99)
        z[7] = 0.875
        z[41] = -0.375
        signal = (np.roll(z, 1) + np.roll(z, -1)) / 2 - z
        for label, mode, blob in encode_candidates(signal):
            with self.subTest(label=label):
                self.assertLess(rel_error(signal, np.array(decode(blob))), 0.001)

    def test_crc_rejects_corruption(self):
        blob = next(encode_candidates(np.zeros(99)))[2]
        bad = bytearray(blob)
        bad[-1] ^= 1
        with self.assertRaises(ValueError):
            decode(bad)

    def test_missing_magic_rejected(self):
        with self.assertRaises(ValueError):
            decode(b"garbage")

    def test_sparse_duplicate_index_rejected(self):
        payload = bytes([2, 5, 5]) + struct.pack("<2e", 1., 2.)
        blob = make_blob(1, 2, 0, payload)
        with self.assertRaises(ValueError):
            decode(blob)

    def test_sparse_index_range_rejected(self):
        payload = bytes([1, 99]) + struct.pack("<e", 1.)
        blob = make_blob(2, 2, 0, payload)
        with self.assertRaises(ValueError):
            decode(blob)

    def test_sparse_missing_payload_rejected(self):
        with self.assertRaises(ValueError):
            decode(make_blob(2, 2, 0, b"\x01"))

    def test_zlib_trailing_rejected(self):
        compressed = zlib.compress(struct.pack("<99e", *([0.] * 99))) + b"excess"
        body = HEADER.pack(MAGIC, 1, 0, 2, 1, 99) + compressed
        blob = body + struct.pack("<I", zlib.crc32(body) & 0xffffffff)
        with self.assertRaises(ValueError):
            decode(blob)


if __name__ == "__main__":
    unittest.main(verbosity=2)
