"""Self-contained LSH6 decoder and serialization tests; pytest optional."""
import math
import struct
import unittest
from unittest.mock import patch

import numpy as np

import run_v6
from independent_lsh6_decoder import M, HEADER, ENTRY, CRC, decode_lsh6, normalized_spatial_atoms


class TestLSH6(unittest.TestCase):
    def test_header_and_empty_dc(self):
        blob=run_v6.serialize_lsh6([],np.zeros(0),17.25)
        self.assertEqual(len(blob),HEADER.size+CRC.size)
        self.assertTrue(all(x==17.25 for x in decode_lsh6(blob)))

    def test_arbitrary_shifted_atoms(self):
        ids=[10,112,510,950]
        coeff=np.array([1.,-.5,.25,-1.],dtype=np.float16)
        blob=run_v6.serialize_lsh6(ids,coeff,6.5)
        self.assertEqual(len(blob),HEADER.size+ENTRY.size*len(ids)+CRC.size)
        y=decode_lsh6(blob)
        atoms=normalized_spatial_atoms()
        expected=[6.5+sum(float(v)*atoms[id//M][(i-id%M)%M] for id,v in zip(ids,coeff)) for i in range(M)]
        self.assertLess(max(abs(a-b) for a,b in zip(y,expected)),1e-12)

    def test_noncanonical_and_corruption(self):
        blob=run_v6.serialize_lsh6([1,3],np.asarray([1.,-.5],np.float16),0.)
        broken=bytearray(blob);broken[-1]^=1
        with self.assertRaises(ValueError):decode_lsh6(broken)
        with self.assertRaises(ValueError):decode_lsh6(blob[:-2])
        with self.assertRaises(ValueError):run_v6.serialize_lsh6([2,2],np.array([1.,2.]),0.)

    def test_no_atoms_for_constant(self):
        # Exercise the production encoder's DC-only edge case.
        signal=np.full(M, 12.25, dtype=np.float64)
        result=run_v6.experiment_encode(signal,np.zeros((M,11*M)),210)
        self.assertTrue(result['passes'])
        self.assertEqual(result['channels'], 0)
        self.assertEqual(result['bytes'],36)

    def test_two_shifted_atoms_fit(self):
        # Construct a known positive control using the decoder's independent atoms.
        original=np.asarray(normalized_spatial_atoms(),dtype=np.float64).T
        dictionary=run_v6.shifted_dictionary(original)
        signal=20.0+3*dictionary[:,123]+1.5*dictionary[:,987]
        result=run_v6.experiment_encode(signal,dictionary,210)
        self.assertTrue(result['passes'])
        self.assertLessEqual(result['error'],run_v6.TOL)
        self.assertTrue(result['beats_baseline'])

    def test_normalization(self):
        atoms=normalized_spatial_atoms()
        self.assertEqual(len(atoms),11)
        for a in atoms:
            self.assertLess(abs(sum(a)),1e-12)
            self.assertAlmostEqual(math.sqrt(sum(v*v for v in a)),1.0,places=11)


if __name__=='__main__':unittest.main()
