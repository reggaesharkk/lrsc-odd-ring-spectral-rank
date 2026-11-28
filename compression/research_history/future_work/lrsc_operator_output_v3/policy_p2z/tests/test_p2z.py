"""Offline, deterministic tests; creates ONLY small synthetic in-memory archives."""
from __future__ import annotations
import csv
import gzip
import io
import unittest
import zipfile
from unittest.mock import patch
import numpy as np
import p2x_ingest as p2x
import p2r_ingest_transform as p2r
import p2z_policy as p2z


def archive_for(source, *, rows=3168, changes=None, tail=None, column=None,
                nested=None, ragged_at=None, duplicate_header=False, bad_utf8=False,
                bad_member=False, extra_member=None):
    changes = changes or {}
    member, numeric, nested_default = p2x.SOURCES[source]
    nested = nested_default if nested is None else nested
    column = column or numeric
    text = io.StringIO(newline='')
    writer=csv.writer(text,lineterminator='\n')
    writer.writerow(['row', column, column if duplicate_header else 'second'])
    for i in range(rows):
        cell=changes.get(i, str((i%13) + 1))
        row=[i,cell,'synthetic']
        if i==ragged_at:row=row[:2]
        writer.writerow(row)
    if tail is not None:text.write(tail)
    body=text.getvalue().encode('utf-8')
    if bad_utf8:body=body.replace(b'1,2,synthetic', b'1,\xff,synthetic',1)
    if nested:body=gzip.compress(body,mtime=0)
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('wrong.csv' if bad_member else member,body)
        if extra_member is not None:z.writestr(extra_member,b'junk')
    return out.getvalue()


class TestP2Z(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=p2z.SOURCE_IDS[0]
        cls.base=archive_for(cls.source)
        cls.by_source={name:archive_for(name) for name in p2z.SOURCE_IDS}
    def runpolicy(self, blob=None, source=None):
        return p2z.ingest_policy(self.base if blob is None else blob,
                                 self.source if source is None else source,p2x=p2x)

    def test_01_exact_three_sources(self):
        self.assertEqual(tuple(p2x.SOURCES),p2z.SOURCE_IDS)
    def test_02_valid_baseline(self):
        r=self.runpolicy();self.assertEqual((r['valid_slots'],r['excluded_slots']),(32,0))
    def test_03_slot_indices(self):
        self.assertEqual([s['slot'] for s in self.runpolicy()['slots']],list(range(32)))
    def test_04_start_positions(self):
        self.assertEqual([s['start_row'] for s in self.runpolicy()['slots']],[99*i for i in range(32)])
    def test_05_all_three_families(self):
        self.assertEqual([self.runpolicy(self.by_source[n],n)['valid_slots'] for n in p2z.SOURCE_IDS],[32,32,32])
    def test_06_blank_excludes_second(self):
        r=self.runpolicy(archive_for(self.source,changes={140:''}))
        self.assertEqual((r['valid_slots'],r['excluded_slots']),(31,1))
        self.assertIsNone(r['slots'][1]['values'])
    def test_07_blank_no_sliding(self):
        r=self.runpolicy(archive_for(self.source,changes={140:''}))
        self.assertEqual((r['slots'][2]['start_row'],r['slots'][2]['values'][0]),(198,float(198%13+1)))
    def test_08_sentinel_999(self):
        r=self.runpolicy(archive_for(self.source,changes={140:'-999'}))
        self.assertEqual((r['sentinel_excluded_slots'],r['valid_slots']),(1,31))
    def test_09_sentinel_99_99(self):
        r=self.runpolicy(archive_for(self.source,changes={140:'-99.99'}))
        self.assertEqual((r['sentinel_excluded_slots'],r['valid_slots']),(1,31))
    def test_10_numeric_equivalent_minus999(self):
        r=self.runpolicy(archive_for(self.source,changes={140:'-9.99e2'}))
        self.assertEqual(r['slots'][1]['sentinel_values'],1)
    def test_11_numeric_equivalent_minus99_99(self):
        r=self.runpolicy(archive_for(self.source,changes={140:'-99.9900'}))
        self.assertEqual(r['slots'][1]['sentinel_values'],1)
    def test_12_sentinel_two_values(self):
        r=self.runpolicy(archive_for(self.source,changes={140:'-999',141:'-99.99'}))
        self.assertEqual((r['slots'][1]['sentinel_values'],r['slots'][1]['invalid_values']),(2,2))
    def test_13_nearby_non_sentinel(self):
        r=self.runpolicy(archive_for(self.source,changes={140:'-998.999',141:'-99.990001'}))
        self.assertEqual(r['valid_slots'],32)
    def test_14_other_negative_number(self):
        r=self.runpolicy(archive_for(self.source,changes={140:'-2'}))
        self.assertEqual((r['valid_slots'],r['slots'][1]['values'][41]),(32,-2.))
    def test_15_nan_exclusion(self):
        self.assertEqual(self.runpolicy(archive_for(self.source,changes={140:'NaN'}))['valid_slots'],31)
    def test_16_inf_exclusion(self):
        self.assertEqual(self.runpolicy(archive_for(self.source,changes={140:'inf'}))['valid_slots'],31)
    def test_17_invalid_numeric_exclusion(self):
        self.assertEqual(self.runpolicy(archive_for(self.source,changes={140:'mystery'}))['valid_slots'],31)
    def test_18_existing_exclusion_stays_excluded(self):
        r=self.runpolicy(archive_for(self.source,changes={140:'',141:'-999'}))
        self.assertEqual((r['valid_slots'],r['sentinel_excluded_slots']),(31,0))
        self.assertEqual(r['slots'][1]['invalid_values'],1)
    def test_19_short_3167_fatal(self):
        with self.assertRaisesRegex(ValueError,'3,168-row'):
            self.runpolicy(archive_for(self.source,rows=3167))
    def test_20_short_200_fatal(self):
        with self.assertRaises(ValueError):self.runpolicy(archive_for(self.source,rows=200))
    def test_21_full_3168_ok(self):
        self.assertEqual(self.runpolicy(archive_for(self.source,rows=3168))['source_total_rows'],3168)
    def test_22_extra_3169_keeps_slots(self):
        r=self.runpolicy(archive_for(self.source,rows=3169))
        self.assertEqual((r['source_total_rows'],r['valid_slots']), (3169,32))
    def test_23_extra_malformed_row_rejected(self):
        with self.assertRaises(ValueError):self.runpolicy(archive_for(self.source,tail='bad,short\n'))
    def test_24_archive_bound_enforced(self):
        with patch.object(p2z,'ZIP_BYTE_CAP',len(self.base)-1):
            with self.assertRaisesRegex(ValueError,'archive size'):
                self.runpolicy()
    def test_25_csv_bound_enforced(self):
        with patch.object(p2z,'CSV_BYTE_CAP',100):
            with self.assertRaisesRegex(ValueError,'expanded CSV'):
                self.runpolicy()
    def test_26_wrong_source(self):
        with self.assertRaises(ValueError):self.runpolicy(source='wrong')
    def test_27_not_bytes(self):
        with self.assertRaises(ValueError):self.runpolicy(bytearray(self.base))
    def test_28_empty_archive(self):
        with self.assertRaises(ValueError):self.runpolicy(b'')
    def test_29_missing_member(self):
        with self.assertRaises(ValueError):self.runpolicy(archive_for(self.source,bad_member=True))
    def test_30_malicious_traversal(self):
        with self.assertRaises(ValueError):self.runpolicy(archive_for(self.source,extra_member='../bad'))
    def test_31_bad_crc(self):
        blob=bytearray(self.base)
        pos=blob.find(b'PK\x03\x04')
        self.assertGreaterEqual(pos,0)
        blob[0]=0
        with self.assertRaises(ValueError):self.runpolicy(bytes(blob))
    def test_32_metro_nested_gzip(self):
        r=self.runpolicy(self.by_source[p2z.SOURCE_IDS[2]],p2z.SOURCE_IDS[2])
        self.assertEqual((r['valid_slots'],r['member_name'].endswith('.gz')),(32,True))
    def test_33_gzip_trailing_garbage(self):
        src=p2z.SOURCE_IDS[2];member=p2x.SOURCES[src][0]
        body,_=p2x.extract_expected_member(self.by_source[src],src)
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as z:z.writestr(member,body+b'extra')
        with self.assertRaises(ValueError):self.runpolicy(stream.getvalue(),src)
    def test_34_ragged_row_rejected(self):
        with self.assertRaisesRegex(ValueError,'column count'):
            self.runpolicy(archive_for(self.source,ragged_at=140))
    def test_35_duplicate_header_rejected(self):
        with self.assertRaises(ValueError):self.runpolicy(archive_for(self.source,duplicate_header=True))
    def test_36_missing_column_rejected(self):
        with self.assertRaises(ValueError):self.runpolicy(archive_for(self.source,column='other'))
    def test_37_utf8_invalid_rejected(self):
        with self.assertRaises(ValueError):self.runpolicy(archive_for(self.source,bad_utf8=True))
    def test_38_tampered_source_mapping_rejected(self):
        class Fake:
            SOURCES={'wrong':('a','b',False)}
        with self.assertRaises(ValueError):p2z.ingest_policy(self.base,self.source,p2x=Fake)
    def test_39_p2r_original_sentinel_difference(self):
        self.assertEqual(p2r.read_column(b'v\n-999\n-99.99\n','v'),[None,None])
    def test_40_p2r_original_short_difference(self):
        with self.assertRaisesRegex(ValueError,'Insufficient rows'):
            p2r.fixed_slots([1.0]*200)
    def test_41_p2r_transform_zero_vector(self):
        target=p2r.make_target(tuple([3.0]*99))
        self.assertEqual(target.shape,(99,));self.assertTrue(np.all(target == 0))
    def test_42_p2x_original_sentinel_difference(self):
        a=p2x.ingest_injected_archive(archive_for(self.source,changes={140:'-999'}),self.source)
        self.assertEqual(a['valid_slots'],32)
    def test_43_policy_manifest_shape(self):
        r=self.runpolicy()
        self.assertEqual((len(r['archive_sha256']),len(r['csv_sha256']),len(r['member_sha256'])),(64,64,64))
    def test_44_no_target_generated_by_policy(self):
        self.assertNotIn('target',self.runpolicy())
    def test_45_no_slot_replacement(self):
        r=self.runpolicy(archive_for(self.source,changes={140:'-999'}))
        self.assertEqual((r['slots'][1]['start_row'],r['slots'][2]['start_row']),(99,198))

if __name__=='__main__':unittest.main()
