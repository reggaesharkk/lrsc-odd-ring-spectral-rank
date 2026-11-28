"""P2S unit tests: synthetic fixture only, no public observations."""
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from p2s_synthetic_runner import fixture_archives, METHODS, _synthetic_value

class TestP2S(unittest.TestCase):
    def test_fixture_count(self):
        self.assertEqual(len(fixture_archives()),3)
    def test_fixture_member_names(self):
        self.assertEqual(tuple(f.member for f in fixture_archives()),
                         ('energydata_complete.csv','hour.csv','Metro_Interstate_Traffic_Volume.csv.gz'))
    def test_fixture_columns(self):
        self.assertEqual(tuple(f.column for f in fixture_archives()),('Appliances','cnt','traffic_volume'))
    def test_fixture_hashes_deterministic(self):
        self.assertEqual(tuple(f.digest for f in fixture_archives()),tuple(f.digest for f in fixture_archives()))
    def test_sparse_control_present(self):
        self.assertIn('generic_support_matched',METHODS)
    def test_frozen_portable_present(self):
        self.assertIn('p2m_frozen',METHODS)
    def test_no_duplicates(self):
        self.assertEqual(len(METHODS),len(set(METHODS)))
    def test_zero_window(self):
        for s in range(3):
            self.assertEqual([_synthetic_value(s,0,i) for i in range(99)],[14.0]*99)
    def test_nonconstant_next_window(self):
        self.assertNotEqual(_synthetic_value(0,1,0),_synthetic_value(0,1,1))
    def test_fixture_zip_valid(self):
        import io,zipfile
        for f in fixture_archives():
            with zipfile.ZipFile(io.BytesIO(f.archive)) as z:
                self.assertEqual(z.namelist(),[f.member])
    def test_fixture_nested_gzip(self):
        import io,zipfile,gzip
        fx=fixture_archives()[-1]
        with zipfile.ZipFile(io.BytesIO(fx.archive)) as z:
            self.assertIn(b'traffic_volume',gzip.decompress(z.read(fx.member)))
    def test_fixture_stable(self):
        self.assertEqual(fixture_archives()[0].archive,fixture_archives()[0].archive)

if __name__=='__main__': unittest.main()
