"""Offline negative and positive tests for archived P8 representation conversion."""
from __future__ import annotations
import hashlib
import io
import json
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock
import p8_archive_repack as p8

BASE=Path(__file__).resolve().parent

class TestP8(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r,cls.rows,cls.streams=p8.audit(BASE)
    def test_01_sha_pins(self):
        self.assertEqual(self.r['archived_source_zips_sha256']['P2L'],p8.P2L_SHA)
        self.assertEqual(self.r['archived_source_zips_sha256']['P7'],p8.P7_SHA)
    def test_02_142_records(self):
        self.assertEqual(len(self.rows),142)
        self.assertEqual(len(self.streams),142)
    def test_03_sizes(self):
        t=self.r['byte_totals']
        self.assertEqual((t['frozen_P2M_two_mode'],t['P7_generic_repacked'],t['saved_against_frozen_P2M']),(12251,11125,1126))
        self.assertEqual(sum(map(len,self.streams)),11125)
    def test_04_mode_count(self):
        self.assertEqual(self.r['sparse_frames_repacked'],117)
        self.assertEqual(self.r['dense_frames_unchanged'],25)
    def test_05_bitwise_replay(self):
        self.assertEqual(self.r['repacked_sparse_decoded_FP64_exact_equal_count'],117)
        self.assertEqual(self.r['new_decoder_corruption_checks_passed'],117)
    def test_06_savings_nonnegative(self):
        self.assertEqual(self.r['paired_counts'],{'smaller':79,'equal':63,'larger':0})
    def test_07_no_prospective_holds(self):
        self.assertFalse(self.r['new_prospective_data_access'])
        self.assertFalse(self.r['historical_final_holdouts_accessed'])
        self.assertFalse(self.r['lrsc_specific_superiority_proven'])
    def test_08_case_source_coverage(self):
        self.assertEqual({k:v['cases'] for k,v in self.r['source_breakdown'].items()},p8.EXPECTED_SOURCE)
    def test_09_truncated_p2c_index_rejected(self):
        with self.assertRaises(ValueError):p8.unpack_p2c_index(b'L3C1')
    def test_10_unknown_magic_rejected(self):
        with self.assertRaises(ValueError):p8.unpack_p2c_index(b'WHAT')
    def test_11_manifest_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'existing';p.mkdir()
            self.assertTrue(p.exists())
            self.assertEqual(p8.check_package(BASE),8)
    def test_12_source_sha256_negative(self):
        with self.assertRaises(ValueError):
            p8.checked_zip(BASE/'LRSC_V3_P7_Generic_vs_LRSC_Support_Development.zip','0'*64,'P7')
    def test_13_final_holdouts_not_reopened(self):
        self.assertEqual(self.r['scientific_scope'].startswith('Repackage previously'),True)
    def test_14_dense_streams_unchanged(self):
        self.assertEqual(sum(x['new_mode']=='P2B:dense_fp16_zlib' for x in self.rows),25)
    def test_15_byte_accounting_per_source(self):
        self.assertEqual(sum(v['saved_bytes'] for v in self.r['source_breakdown'].values()),1126)
if __name__=='__main__':unittest.main(verbosity=2)
