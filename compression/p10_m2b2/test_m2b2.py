#!/usr/bin/env python3
import math
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import benchmark_m2b2 as b


class FrameTests(unittest.TestCase):
    def test_frame_roundtrip_and_overhead(self):
        payload=b"native-stream-sentinel"
        encoded=b.frame(payload,"zfp_fixed_accuracy",13,0.0125)
        self.assertEqual(len(encoded),len(payload)+44)
        actual,parameter=b.unpack_frame(encoded,"zfp_fixed_accuracy",13)
        self.assertEqual(actual,payload)
        self.assertEqual(parameter,0.0125)

    def test_header_corruption_rejected(self):
        encoded=bytearray(b.frame(b"payload","sz3_abs",5,0.25))
        encoded[10]^=1
        with self.assertRaisesRegex(ValueError,"metadata mismatch|CRC"):
            b.unpack_frame(bytes(encoded),"sz3_abs",5)

    def test_payload_corruption_rejected(self):
        encoded=bytearray(b.frame(b"payload","sz3_rel",5,0.25))
        encoded[b.HEADER.size]^=1
        with self.assertRaisesRegex(ValueError,"payload CRC"):
            b.unpack_frame(bytes(encoded),"sz3_rel",5)


class MetricTests(unittest.TestCase):
    def test_zero_norm_and_zero_range_definitions(self):
        zero=np.zeros(4,dtype=np.float64)
        exact=b.metrics(zero,zero)
        self.assertEqual(exact["relL2"],0.0)
        self.assertEqual(exact["normalizedLinf"],0.0)
        shifted=b.metrics(zero,np.ones(4,dtype=np.float64))
        self.assertTrue(math.isinf(shifted["relL2"]))
        self.assertTrue(math.isinf(shifted["normalizedLinf"]))

    def test_joint_gate_requires_both_measured_errors(self):
        values={"relL2":0.001,"normalizedLinf":0.02}
        self.assertTrue(b.passes(values,0.01,"relL2_only"))
        self.assertFalse(b.passes(values,0.01,"joint_relL2_and_range_normalized_Linf"))


class ReferenceTests(unittest.TestCase):
    def test_hash_pinned_packages_and_fixture_bytes(self):
        fixtures,audit=b.verify_inputs()
        self.assertEqual(len(fixtures),13)
        self.assertEqual(audit["source_manifests_status"],"PASS")
        self.assertEqual(audit["m2a_archive_sha256"],b.EXPECTED_M2A)
        self.assertEqual(audit["m2b1_archive_sha256"],b.EXPECTED_M2B1)


class SearchBackoffTests(unittest.TestCase):
    def test_native_candidate_failure_is_recorded_and_parameter_is_retried(self):
        x=np.asarray([1.0,2.0,3.0],dtype="<f8")
        calls=0

        def fake_codec(method,parameter,raw_path,n,temp,tools):
            nonlocal calls
            calls+=1
            if calls==1:
                raise RuntimeError("native buffer limit")
            return {
                "payload":b"stream",
                "decoded":x.copy(),
                "encode_s":0.001,
                "decode_s":0.001,
                "encode_command":"mock encode",
                "decode_command":"mock decode",
                "encode_stderr":"",
                "decode_stderr":"",
            }

        with patch("benchmark_m2b2.native_encode_decode",side_effect=fake_codec):
            result=b.search_codec("zfp_fixed_accuracy",x,Path("unused"),0.1,"relL2_only",{})
        self.assertEqual(len(result["search_candidate_failures"]),1)
        self.assertIn("native buffer limit",result["search_candidate_failures"][0]["error"])
        self.assertGreater(result["search_candidates"],1)


if __name__=="__main__": unittest.main(verbosity=2)
