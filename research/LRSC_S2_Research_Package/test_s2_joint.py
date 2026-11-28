#!/usr/bin/env python3
"""Regression checks for fixed-benchmark LRSC-S2 source and certificates."""
import json
import unittest
from fractions import Fraction as F
from pathlib import Path

from s2_certify import build

ROOT=Path(__file__).resolve().parent
OMIT25=tuple(range(17,42))

class JointApproximationTests(unittest.TestCase):
    def test_k25_joint_witness_rebuilds(self):
        r=build(OMIT25)
        self.assertEqual(r["mask_active_nodes"],81)
        self.assertEqual(r["mask_active_reflection_orbits"],41)
        self.assertEqual(r["selected_cardinality"],25)
        self.assertEqual(r["omitted_channels"],list(OMIT25))
        self.assertEqual(r["selected_channels"],list(range(17))+list(range(42,50)))
        self.assertTrue(r["field_squared_error_below_1e_minus_6_certified"])
        self.assertTrue(r["output_squared_error_below_1e_minus_6_certified"])

    def test_reported_exact_ratio_intervals_are_strict(self):
        record=json.loads((ROOT/"S2_WITNESS_K25.json").read_text())
        for key in ("field_relative_squared_exact_interval","output_relative_squared_exact_interval"):
            lo,hi=map(F,record[key])
            self.assertLessEqual(F(0),lo)
            self.assertLess(hi,F(1,10**6))

    def test_safe_mask_cell_contains_benchmark_and_independent_cell(self):
        p=json.loads((ROOT/"S2_WITNESS_K25.json").read_text())
        q=json.loads((ROOT/"S2_INDEPENDENT_CHECK_K25.json").read_text())
        plo,phi=map(F,p["certified_safe_theta_over_A2_cell"])
        ilo,ihi=map(F,q["independent_safe_theta_over_A2_cell"])
        self.assertLess(ilo,plo)
        self.assertLess(phi,ihi)
        self.assertLess(plo,F(32,100))
        self.assertLess(F(32,100),phi)

    def test_independent_interval_result_agrees(self):
        record=json.loads((ROOT/"S2_INDEPENDENT_CHECK_K25.json").read_text())
        self.assertEqual(record["status"],"PASS_INDEPENDENT_INTERVAL_RECOMPUTATION")
        self.assertTrue(record["both_ratios_enclosed_by_primary_certificate"])
        self.assertTrue(record["field_squared_error_lt_1e_minus_6"])
        self.assertTrue(record["output_squared_error_lt_1e_minus_6"])

    def test_published_k11_output_witness_is_not_a_joint_witness(self):
        published={0,1,3,42,43,44,45,46,47,48,49}
        with self.assertRaises(ArithmeticError):
            build(tuple(i for i in range(50) if i not in published))

    def test_invalid_duplicate_or_out_of_range_indices_rejected(self):
        with self.assertRaises(ValueError): build((17,17))
        with self.assertRaises(ValueError): build((50,))

    def test_exact_box_search_log_covers_every_intermediate_cardinality(self):
        lines=(ROOT/"logs"/"S2_BB_SEARCH.log").read_text().splitlines()
        rows=[line for line in lines if line.startswith("q=")]
        self.assertEqual(len(rows),14)
        self.assertEqual([int(line.split(";",1)[0][2:]) for line in rows],list(range(26,40)))
        for line in rows:
            self.assertIn("status=CERTIFIED_NO_PASS",line)
            self.assertIn("leaves=0",line)
            self.assertIn("ambiguous=0",line)
            self.assertIn("certified_pass_leaves=0",line)
        self.assertIn("STATUS=CERTIFIED_NO_PASS_FOR_K_11_TO_24",lines[-1])

if __name__=="__main__": unittest.main(verbosity=2)
