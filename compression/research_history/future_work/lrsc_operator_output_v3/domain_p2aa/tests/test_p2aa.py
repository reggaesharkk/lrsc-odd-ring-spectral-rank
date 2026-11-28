"""Domain policy tests use only locally fabricated injected ZIP bytes, no network."""
import unittest
import p2x_ingest as p2x
import p2z_policy as p2z
from test_p2z import archive_for
from p2aa_domain import ingest_domain, SOURCE_IDS

class TestP2AA(unittest.TestCase):
    def audit(self,source='appliance_energy_374',changes=None,rows=3168):
        return ingest_domain(archive_for(source,changes=changes,rows=rows),source,p2x=p2x,p2z=p2z)
    def test_01_source_ids(self):self.assertEqual(tuple(p2x.SOURCES),SOURCE_IDS)
    def test_02_appliance_positive(self):self.assertEqual(self.audit()['valid_slots'],32)
    def test_03_appliance_zero(self):self.assertEqual(self.audit(changes={140:'0'})['valid_slots'],32)
    def test_04_appliance_negative(self):
        r=self.audit(changes={140:'-2'});self.assertEqual((r['valid_slots'],r['domain_newly_excluded_slots']),(31,1))
    def test_05_appliance_fraction_allowed(self):self.assertEqual(self.audit(changes={140:'2.5'})['valid_slots'],32)
    def test_06_bike_count_negative(self):
        r=self.audit('bike_hourly_275',{140:'-1'});self.assertEqual((r['valid_slots'],r['domain_newly_excluded_slots']),(31,1))
    def test_07_bike_fraction_rejected(self):
        r=self.audit('bike_hourly_275',{140:'2.5'});self.assertEqual(r['slots'][1]['domain_invalid_values'],1)
    def test_08_bike_integer_positive(self):self.assertEqual(self.audit('bike_hourly_275',{140:'2.0'})['valid_slots'],32)
    def test_09_bike_zero(self):self.assertEqual(self.audit('bike_hourly_275',{140:'0'})['valid_slots'],32)
    def test_10_traffic_negative(self):self.assertEqual(self.audit('metro_traffic_492',{140:'-1'})['valid_slots'],31)
    def test_11_traffic_fraction(self):self.assertEqual(self.audit('metro_traffic_492',{140:'1.1'})['valid_slots'],31)
    def test_12_traffic_integer(self):self.assertEqual(self.audit('metro_traffic_492',{140:'1e2'})['valid_slots'],32)
    def test_13_sentinel_preserved(self):
        r=self.audit(changes={140:'-999'});self.assertEqual((r['sentinel_excluded_slots'],r['domain_newly_excluded_slots']),(1,0))
    def test_14_existing_invalid_preserved(self):
        r=self.audit(changes={140:'',141:'-2'});self.assertEqual((r['slots'][1]['invalid_values'],r['domain_newly_excluded_slots']),(1,0))
    def test_15_nonfinite_preserved(self):
        r=self.audit(changes={140:'NaN'});self.assertEqual((r['valid_slots'],r['domain_newly_excluded_slots']),(31,0))
    def test_16_short_rejection(self):
        with self.assertRaises(ValueError):self.audit(rows=3167)
    def test_17_no_slot_shift(self):
        r=self.audit(changes={140:'-2'});self.assertEqual((r['slots'][1]['start_row'],r['slots'][2]['start_row']),(99,198))
    def test_18_two_domain_invalids(self):
        r=self.audit('bike_hourly_275',{140:'-2',141:'2.4'});self.assertEqual((r['slots'][1]['domain_invalid_values'],r['domain_invalid_values_in_otherwise_valid_slots']),(2,2))
    def test_19_no_archive_access(self):
        with self.assertRaises(ValueError):ingest_domain(b'',SOURCE_IDS[0],p2x=p2x,p2z=p2z)
    def test_20_wrong_source_rejected(self):
        with self.assertRaises(ValueError):ingest_domain(b'abc','wrong',p2x=p2x,p2z=p2z)
    def test_21_float_negative_zero_count(self):
        self.assertEqual(self.audit('bike_hourly_275',{140:'-0.0'})['valid_slots'],32)
    def test_22_extra_rows_still_static(self):
        r=self.audit(rows=3169);self.assertEqual((r['source_total_rows'],r['slots'][31]['start_row']),(3169,3069))
    def test_23_artificial_fixture_semantics(self):
        from p2y_fixtures import fixture_archives
        out=[ingest_domain(a.blob,a.source_id,p2x=p2x,p2z=p2z) for a in fixture_archives()]
        self.assertEqual(([r['valid_slots'] for r in out],[r['excluded_slots'] for r in out]),([32,31,32],[0,1,0]))
        self.assertEqual(sum(r['domain_newly_excluded_slots'] for r in out),0)
    def test_24_limit_from_p2z(self):
        from unittest.mock import patch
        with patch.object(p2z,'ZIP_BYTE_CAP',1):
            with self.assertRaises(ValueError):self.audit()

if __name__=='__main__':unittest.main()
