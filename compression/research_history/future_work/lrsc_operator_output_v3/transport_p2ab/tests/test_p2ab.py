"""P2AB offline contract tests. No network or real observations."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import p2x_ingest as p2x
import p2z_policy as p2z
import p2aa_domain as p2aa
import p2ab_domain as p2ab
import p2ab_capture as transport
from test_p2z import archive_for
from p2y_fixtures import fixture_archives


class DomainTests(unittest.TestCase):
    def setUp(self):
        self.s = p2ab.SOURCE_IDS[0]
    def runpolicy(self, source=None, changes=None, rows=3168):
        source=source or self.s
        return p2ab.ingest_domain_v2(archive_for(source,changes=changes,rows=rows),
            source,p2x=p2x,p2z=p2z,p2aa=p2aa)
    def test_01_all_three_targets_integer(self):
        self.assertEqual(p2ab.SOURCE_IDS,tuple(p2x.SOURCES))
    def test_02_appliance_integer_accepted(self):
        self.assertEqual(self.runpolicy(changes={140:'2.0'})['valid_slots'],32)
    def test_03_appliance_fraction_rejected(self):
        r=self.runpolicy(changes={140:'2.5'})
        self.assertEqual((r['valid_slots'],r['p2ab_new_excluded_slots'],r['p2ab_new_noninteger_readings']),(31,1,1))
    def test_04_appliance_fraction_unrounded(self):
        self.assertEqual(self.runpolicy(changes={140:'2.0000001'})['valid_slots'],31)
    def test_05_negative_appliance_preserves_p2aa_exclusion(self):
        r=self.runpolicy(changes={140:'-2'})
        self.assertEqual((r['valid_slots'],r['p2ab_new_excluded_slots']),(31,0))
    def test_06_negative_zero_accepted(self):
        self.assertEqual(self.runpolicy(changes={140:'-0.0'})['valid_slots'],32)
    def test_07_bike_fraction_still_excluded(self):
        r=self.runpolicy(p2ab.SOURCE_IDS[1],{140:'2.5'})
        self.assertEqual((r['valid_slots'],r['p2ab_new_excluded_slots']),(31,0))
    def test_08_traffic_fraction_still_excluded(self):
        self.assertEqual(self.runpolicy(p2ab.SOURCE_IDS[2],{140:'2.5'})['valid_slots'],31)
    def test_09_bike_integer_accepted(self):
        self.assertEqual(self.runpolicy(p2ab.SOURCE_IDS[1],{140:'2.0'})['valid_slots'],32)
    def test_10_traffic_integer_accepted(self):
        self.assertEqual(self.runpolicy(p2ab.SOURCE_IDS[2],{140:'2.0'})['valid_slots'],32)
    def test_11_old_sentinels_remain_excluded_without_approval(self):
        r=self.runpolicy(changes={140:'-999'})
        self.assertEqual((r['valid_slots'],r['sentinel_excluded_slots'],r['p2ab_new_excluded_slots']),(31,1,0))
        self.assertFalse(r['sentinel_semantics_approved'])
    def test_12_short_source_remains_rejected(self):
        with self.assertRaises(ValueError):self.runpolicy(rows=3167)
    def test_13_no_shift(self):
        r=self.runpolicy(changes={140:'2.5'})
        self.assertEqual((r['slots'][1]['start_row'],r['slots'][2]['start_row']),(99,198))
    def test_14_two_new_invalids_counted(self):
        r=self.runpolicy(changes={140:'2.5',141:'3.5'})
        self.assertEqual((r['p2ab_new_noninteger_readings'],r['p2ab_new_excluded_slots']),(2,1))
    def test_15_existing_p2x_exclusion_is_not_reparsed(self):
        r=self.runpolicy(changes={140:'',141:'2.5'})
        self.assertEqual((r['p2ab_new_excluded_slots'],r['excluded_slots']),(0,1))
    def test_16_source_mapping_guard(self):
        with self.assertRaises(ValueError):
            p2ab.ingest_domain_v2(b'abc','wrong',p2x=p2x,p2z=p2z,p2aa=p2aa)
    def test_17_artificial_fixtures_unchanged(self):
        f=fixture_archives()
        audits=[p2ab.ingest_domain_v2(item.blob,item.source_id,p2x=p2x,p2z=p2z,p2aa=p2aa) for item in f]
        self.assertEqual([r['valid_slots'] for r in audits],[32,31,32])
        self.assertEqual(sum(r['p2ab_new_excluded_slots'] for r in audits),0)
    def test_18_parent_metadata_has_not_been_rewritten(self):
        self.assertEqual(p2aa.POLICY,'P2AA_DOMAIN_POLICY_DRAFT_v1')
        self.assertEqual(p2ab.POLICY,'P2AB_DOMAIN_POLICY_DRAFT_v1')


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name)/'raw_captures'
        self.s=p2ab.SOURCE_IDS[0]
        self.payload=archive_for(self.s)
    def capture(self,chunks=None,**kw):
        return transport.capture_mock(self.s,
                [self.payload] if chunks is None else chunks,
                self.root,p2x=p2x,p2z=p2z,p2aa=p2aa,p2ab=p2ab,**kw)
    def test_19_no_content_headers_allowed_only_with_full_archive(self):
        r=self.capture()
        self.assertEqual((r['network_requests'],r['valid_slots']), (0,32))
        self.assertIsNone(r['content_length_declared'])
        self.assertFalse(r['server_authenticity_verified'])
    def test_20_archive_readback_hash(self):
        self.capture()
        r,a,b=transport.verify_capture(self.root,self.s,p2x=p2x,p2z=p2z,p2aa=p2aa,p2ab=p2ab)
        self.assertEqual((b,r['archive_sha256']), (self.payload,hashlib.sha256(self.payload).hexdigest()))
    def test_21_many_small_chunks(self):
        r=self.capture(chunks=[self.payload[i:i+7] for i in range(0,len(self.payload),7)])
        self.assertEqual(r['body_bytes'],len(self.payload))
    def test_22_declared_length_accepted_if_exact(self):
        r=self.capture(content_length=len(self.payload),content_type='application/zip')
        self.assertEqual(r['content_length_declared'],len(self.payload))
    def test_23_declared_length_mismatch_abort(self):
        with self.assertRaises(ValueError):self.capture(content_length=len(self.payload)+1)
        self.assertFalse((self.root/self.s).exists())
    def test_24_wrong_mime_fail_closed(self):
        with self.assertRaises(ValueError):self.capture(content_type='text/html')
    def test_25_wrong_url_fail_closed(self):
        with self.assertRaises(ValueError):self.capture(observed_url='https://example.com/redirect')
    def test_26_non_200_fail_closed(self):
        with self.assertRaises(ValueError):self.capture(status=302)
    def test_27_content_encoding_fail_closed(self):
        with self.assertRaises(ValueError):self.capture(content_encoding='gzip')
    def test_28_empty_chunk_rejected(self):
        with self.assertRaises(ValueError):self.capture(chunks=[b''])
    def test_29_nonbyte_chunk_rejected(self):
        with self.assertRaises(ValueError):self.capture(chunks=[bytearray(self.payload)])
    def test_30_cap_enforced_before_commit(self):
        with patch.object(transport,'BODY_CAP',len(self.payload)-1):
            with self.assertRaises(ValueError):self.capture()
        self.assertFalse((self.root/self.s).exists())
    def test_31_non_zip_rejected(self):
        with self.assertRaises(ValueError):self.capture(chunks=[b'not really an archive'])
    def test_32_incomplete_generator_abort(self):
        def fail():
            yield self.payload[:10]
            raise IOError('injected connection failure')
        with self.assertRaises(IOError):self.capture(chunks=fail())
        self.assertFalse((self.root/self.s).exists())
    def test_33_no_pending_files_after_failure(self):
        with self.assertRaises(ValueError):self.capture(chunks=[b'corrupt'])
        self.assertFalse(list(self.root.glob('.p2ab-pending-*')))
    def test_34_repeated_write_refuses_overwrite(self):
        self.capture()
        with self.assertRaises(FileExistsError):self.capture()
    def test_35_tampered_raw_detected(self):
        self.capture()
        (self.root/self.s/'archive.zip').write_bytes(b'corrupted')
        with self.assertRaises(RuntimeError):transport.verify_capture(self.root,self.s,p2x=p2x,p2z=p2z,p2aa=p2aa,p2ab=p2ab)
    def test_36_tampered_metadata_detected(self):
        self.capture()
        file=self.root/self.s/'metadata.json'
        d=json.loads(file.read_text());d['valid_slots']+=1;file.write_text(json.dumps(d))
        with self.assertRaises(RuntimeError):transport.verify_capture(self.root,self.s,p2x=p2x,p2z=p2z,p2aa=p2aa,p2ab=p2ab)
    def test_37_all_three_sources_commit_and_verify(self):
        for item in fixture_archives():
            transport.capture_mock(item.source_id,[item.blob[:10],item.blob[10:]],self.root,
                p2x=p2x,p2z=p2z,p2aa=p2aa,p2ab=p2ab)
            record, audit, body=transport.verify_capture(self.root,item.source_id,
                p2x=p2x,p2z=p2z,p2aa=p2aa,p2ab=p2ab)
            self.assertEqual(record['body_bytes'],len(item.blob))
    def test_38_truncated_zip_rejected(self):
        with self.assertRaises(Exception):self.capture(chunks=[self.payload[:-10]])
    def test_39_source_is_not_external_input_string(self):
        with self.assertRaises(ValueError):transport.capture_mock('../bad',[self.payload],self.root,p2x=p2x,p2z=p2z,p2aa=p2aa,p2ab=p2ab)
    def test_40_bad_type_for_length(self):
        with self.assertRaises(ValueError):self.capture(content_length='9000')
    def test_41_bad_declared_mime_even_if_zip_is_valid(self):
        with self.assertRaises(ValueError):self.capture(content_type='application/gzip')
    def test_42_no_extra_files_in_commit(self):
        self.capture()
        self.assertEqual(sorted(p.name for p in (self.root/self.s).iterdir()),['archive.zip','metadata.json'])

if __name__ == '__main__':
    unittest.main()
