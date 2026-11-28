import unittest,struct,math
from m2_codec import prepare,select,packed,original_stats
from wire_decoder import decode
class Tests(unittest.TestCase):
 def test_affine(self):
  x=[float(i) for i in range(257)];p=prepare(x,256);b,m=select(x,256,p,1e-5,True);self.assertEqual(decode(b),x);self.assertEqual(m['affine_blocks'],1);self.assertEqual(m['raw_blocks'],1);self.assertEqual(len(b),50)
 def test_curvature(self):
  x=[float(max(0,i-57)) for i in range(128)];p=prepare(x,128);b,m=select(x,128,p,1e-5,True);self.assertLessEqual(m['relL2'],1e-5);self.assertEqual(m['curvature_blocks'],1)
 def test_lossless_signed_zero(self):
  x=[-0.,0.,1.,-2.];p=prepare(x,128);b,m=select(x,128,p,0,True);self.assertEqual(packed(x),packed(decode(b)))
 def test_constant_joint(self):
  x=[1.1]*128;p=prepare(x,128);b,m=select(x,128,p,1e-1,True);self.assertIsNone(m['normalizedLinf']);self.assertEqual(decode(b),x)
 def test_zero(self):
  x=[0.]*128;p=prepare(x,128);b,m=select(x,128,p,1e-1,True);self.assertEqual(m['relL2'],0)
 def test_spike(self):
  x=[1. if i==63 else 0. for i in range(128)];p=prepare(x,128);b,m=select(x,128,p,1e-5,True);self.assertLessEqual(m['normalizedLinf'],1e-5);self.assertLessEqual(m['relL2'],1e-5)
 def test_bad_inputs(self):
  for x in ([],[math.inf],[math.nan],[-1e308,1e308]):
   with self.assertRaises(ValueError):original_stats(x)
 def test_affine_ablation(self):
  x=[float(max(0,i-57)) for i in range(128)];p=prepare(x,128);b,m=select(x,128,p,1e-5,True,True);self.assertEqual(m['curvature_blocks'],0);self.assertEqual(m['raw_blocks'],1)
 def test_tails(self):
  for n in (1,2,3,7):
   x=[float(i) for i in range(n)];b,m=select(x,128,prepare(x,128),1e-3,True);self.assertEqual(decode(b),x)
if __name__=='__main__':unittest.main(verbosity=2)
