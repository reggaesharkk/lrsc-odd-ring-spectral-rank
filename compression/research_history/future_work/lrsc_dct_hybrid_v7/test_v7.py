"""V7 stdlib decoder/NumPy encoder tests; no D:\\2111 required."""
import unittest
import struct
import numpy as np

import ldh7_encoder as e
from independent_ldh7_decoder import decode_ldh7, decode_dct7, spatial_lrsc_atoms, HEADER, CRC, N

class TestV7(unittest.TestCase):
    def test_dc_only(self):
        blob=e.encode_frame([],[],[],[],7.125)
        self.assertEqual(len(blob),HEADER.size+CRC.size)
        self.assertEqual(decode_ldh7(blob),[7.125]*N)

    def test_compact_dct_one_atom(self):
        B=e.dct_basis()
        blob=e.encode_dct7([7],[4.5],2.25)
        y=np.asarray(decode_dct7(blob))
        self.assertEqual(len(blob),15+3)
        self.assertLess(np.max(np.abs(y-(2.25+4.5*B[:,6]))),1e-12)

    def test_dct_one_atom(self):
        B=e.dct_basis()
        blob=e.encode_frame([7],[4.5],[],[],2.25)
        y=np.asarray(decode_ldh7(blob))
        self.assertLess(np.max(np.abs(y - (2.25+4.5*B[:,6]))),1e-12)

    def test_lrsc_one_atom(self):
        idx=9*99+31
        blob=e.encode_frame([],[],[idx],[2.0],1.5)
        atom=spatial_lrsc_atoms()[9]
        expected=np.array([1.5+2.0*atom[(i-31)%N] for i in range(N)])
        self.assertLess(np.max(np.abs(np.asarray(decode_ldh7(blob))-expected)),1e-12)

    def test_mixed_atoms(self):
        B=e.dct_basis(); a=spatial_lrsc_atoms()[5]; idx=5*N+12
        blob=e.encode_frame([3,20],[1.0,-0.25],[idx],[0.5],3.0)
        y=np.asarray(decode_ldh7(blob))
        expected=3+B[:,2]-0.25*B[:,19]+0.5*np.array([a[(i-12)%N] for i in range(N)])
        self.assertLess(np.max(np.abs(y-expected)),1e-12)

    def test_corruption_and_truncation(self):
        blob=e.encode_frame([1],[1.5],[],[],2.0)
        broken=bytearray(blob);broken[-1]^=1
        with self.assertRaises(ValueError):decode_ldh7(broken)
        with self.assertRaises(ValueError):decode_ldh7(blob[:-1])
        with self.assertRaises(ValueError):decode_ldh7(blob + b'junk')

    def test_noncanonical(self):
        with self.assertRaises(ValueError):e.encode_frame([2,2],[1,2],[],[],0)
        with self.assertRaises(ValueError):e.encode_frame([],[],[11,11],[1,2],0)
        with self.assertRaises(ValueError):e.encode_frame([99],[1],[],[],0)
        with self.assertRaises(ValueError):e.encode_frame([],[],[],[],float('nan'))

    def test_dct_select_one_tone(self):
        B=e.dct_basis()
        signal=4+1.25*B[:,22]
        candidate,*_=e.dct_search(signal,B)
        self.assertIsNotNone(candidate)
        self.assertEqual(candidate['dct'],1)
        self.assertLess(candidate['error'],e.TOL)

    def test_hybrid_lrsc_positive_control(self):
        B=e.dct_basis();base=spatial_lrsc_atoms()[2]
        D=np.column_stack([np.roll(np.asarray(atom),shift) for atom in spatial_lrsc_atoms() for shift in range(N)])
        signal=7+2.5*np.roll(np.asarray(base),18)
        _,order,coeff,dc,_=e.dct_search(signal,B)
        candidate,diag=e.hybrid_search(signal,B,D,order,coeff,dc,250)
        self.assertIsNotNone(candidate)
        self.assertLess(candidate['bytes'],250)
        self.assertLess(candidate['error'],e.TOL)
        self.assertGreater(candidate['lrsc'],0)

if __name__=='__main__':unittest.main()
