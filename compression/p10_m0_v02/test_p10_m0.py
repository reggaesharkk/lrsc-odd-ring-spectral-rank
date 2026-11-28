"""Stdlib-only P10-M0 tests, deterministic fixtures; NOT benchmark data."""
import hashlib
import json
import math
import random
import struct
import unittest

from p10_m0_math import (budget_for_block, candidate_passes,
                         curvature_from_signal, reconstruct_green_oracle,
                         reconstruct_prefix, scaled_l2)


class ReconstructionChecks(unittest.TestCase):
    def setUp(self):
        self.cases = []

    def test_operator_inverse_family(self):
        rng = random.Random(20261124)
        for n in [3, 7, 17, 128, 256]:
            t = [i / (n - 1) for i in range(n)]
            cases = {
                'zeros': [0.0] * n,
                'constant': [7.25] * n,
                'affine': [3.0 + 0.125 * i for i in range(n)],
                'sinusoid': [math.sin(2 * math.pi * 2 * z) for z in t],
                'step': [-4.0 if i < n // 2 else 2.0 for i in range(n)],
                'spike': [4.0 if i == n // 2 else 0.0 for i in range(n)],
                'decimal_quantized': [round(2.6 * math.sin(10 * z), 1) for z in t],
                'rough': [rng.uniform(-2.0, 2.0) for _ in range(n)],
                'large_offset': [1e9 + 0.25 * math.sin(7 * z) for z in t],
            }
            for label, x in cases.items():
                d = curvature_from_signal(x)
                y = reconstruct_prefix(n, x[0], x[-1], d)
                ref = reconstruct_green_oracle(n, x[0], x[-1], d)
                err = max(abs(a - b) for a, b in zip(x, y))
                referr = max(abs(a - b) for a, b in zip(y, ref))
                bound = 5e-10 * max(1.0, max(abs(z) for z in x))
                self.assertLessEqual(err, bound, (n, label, err, bound))
                self.assertLessEqual(referr, bound, (n, label, referr, bound))
                self.assertEqual(y[0], x[0]); self.assertEqual(y[-1], x[-1])
                self.cases.append((n, label, err, referr))
        self.assertEqual(len(self.cases), 45)

    def test_known_impulse_green_sign(self):
        n = 7
        j = 3
        y = reconstruct_prefix(n, 0.0, 0.0, {j: 1.0})
        self.assertAlmostEqual(y[j], -1.5)
        self.assertTrue(all(v <= 0 for v in y))
        ref = reconstruct_green_oracle(n, 0.0, 0.0, {j:1.0})
        for a,b in zip(y,ref): self.assertAlmostEqual(a,b)

    def test_sparse_zero_dict_matches_explicit_zero_dict(self):
        for n in [3, 128, 256]:
            a,b=-1.25,2.5
            y1 = reconstruct_prefix(n,a,b,{})
            y2 = reconstruct_prefix(n,a,b,{i:0.0 for i in range(1,n-1)})
            self.assertEqual(y1,y2)

    def test_input_rejections(self):
        for args in [(2,0.0,0.0,{}),(257,0.0,0.0,{}),(3,float('nan'),0.0,{}),
                     (7,0.,0.,{0:1.0}),(7,0.,0.,{6:1.0}),(7,0.,0.,{2:float('inf')})]:
            with self.assertRaises(ValueError): reconstruct_prefix(*args)
        with self.assertRaises(ArithmeticError):
            reconstruct_prefix(256,1e308,-1e308,{})

    def test_global_budget_proves_rel_l2_aggregate(self):
        # Two blocks with extremely different norms. Old local-norm rule would
        # force tiny error in the near-zero block; global rule permits it.
        M = 384
        x1=[0.0]*128
        x2=[123.0]*256
        x=x1+x2
        tau=1e-3
        norm=scaled_l2(x)
        b1=budget_for_block(norm,128,M,tau)
        b2=budget_for_block(norm,256,M,tau)
        self.assertGreater(b1,0)
        y1=[b1/math.sqrt(128)*0.9]*128
        y2=[123.0+b2/math.sqrt(256)*0.9]*256
        self.assertTrue(candidate_passes(x1,y1,global_norm=norm,global_size=M,
                                         global_range=123.,tau=tau,joint=False))
        self.assertTrue(candidate_passes(x2,y2,global_norm=norm,global_size=M,
                                         global_range=123.,tau=tau,joint=False))
        e=scaled_l2([a-b for a,b in zip(x,y1+y2)])
        self.assertLessEqual(e,tau*norm)

    def test_joint_rejects_single_spike(self):
        x=[0.0] * 256
        x[0]=100.0
        y=list(x); y[100]=0.095
        norm=scaled_l2(x)
        self.assertTrue(candidate_passes(x,y,global_norm=norm,global_size=256,
                                         global_range=100.0,tau=1e-3,joint=False))
        # Here 0.095 < 0.1, so joint should pass. Raise just above 0.1 but
        # below L2 0.1 is impossible for this particular same-tau setup.
        # Instead test a global scaled budget with multiple short blocks.
        X=[0.0]*256 + [100.0]*256
        y0=[0.0]*256; y0[70]=0.11
        norm=scaled_l2(X)
        self.assertTrue(candidate_passes(X[:256],y0,global_norm=norm,global_size=512,
                                         global_range=100.0,tau=1e-3,joint=False))
        self.assertFalse(candidate_passes(X[:256],y0,global_norm=norm,global_size=512,
                                          global_range=100.0,tau=1e-3,joint=True))

    def test_constant_joint_denominator(self):
        x=[5.0]*128
        n=scaled_l2(x)
        self.assertTrue(candidate_passes(x,x,global_norm=n,global_size=128,
                                         global_range=0.0,tau=1e-3,joint=True))
        y=x.copy(); y[1]+=1e-10
        self.assertFalse(candidate_passes(x,y,global_norm=n,global_size=128,
                                          global_range=0.0,tau=1e-3,joint=True))

    def test_reference_stable_digest(self):
        # A compact repeatability fingerprint for a proposal, NOT a
        # cross-platform guarantee or a frozen future bitstream checksum.
        records=[]
        for n in [3,7,128,256]:
            d={1:0.125,n-2:-0.0625} if n>3 else {1:0.125}
            vals=reconstruct_prefix(n,1.25,-2.75,d)
            records.append({'n':n,'hex':[v.hex() for v in vals]})
        raw=json.dumps(records,sort_keys=True,separators=(',',':')).encode()
        self.assertEqual(len(hashlib.sha256(raw).hexdigest()),64)
        print('P10_M0_REFERENCE_SHA256='+hashlib.sha256(raw).hexdigest())


if __name__=='__main__':
    unittest.main(verbosity=2)
