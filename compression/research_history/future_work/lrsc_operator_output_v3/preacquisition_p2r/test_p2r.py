"""Pure synthetic test vectors only: no prospective source observations."""
import io
import csv
import gzip
import unittest
import zipfile
import numpy as np
from p2r_ingest_transform import extract_csv_bytes, read_column, fixed_slots, make_target

class TestP2R(unittest.TestCase):
    def test_zero(self):
        assert np.array_equal(make_target([12.0]*99), np.zeros(99))
    def test_mean_zero(self):
        y=make_target(np.arange(99,dtype=float))
        assert np.isfinite(y).all()
        assert abs(float(y.sum()))<1e-12
    def test_nonfinite_input(self):
        a=np.zeros(99);a[4]=float('inf')
        with self.assertRaises(ValueError): make_target(a)
    def test_shape(self):
        with self.assertRaises(ValueError): make_target(np.zeros(98))
    def test_csv_order_and_missing(self):
        vals=read_column(b'A,B\n1, 2\n3, NA\n4,5\n','B')
        self.assertEqual(vals,[2.0,None,5.0])
    def test_header_duplicate(self):
        with self.assertRaises(ValueError): read_column(b'A,A\n1,2\n','A')
    def test_fixed_slot_no_slide(self):
        vals=[float(i) for i in range(32*99)];vals[17]=None
        slots=fixed_slots(vals)
        self.assertEqual(len(slots),32)
        self.assertEqual(slots[0].invalid_count,1)
        self.assertEqual(slots[1].start_row,99)
    def test_small_data_rejected(self):
        with self.assertRaises(ValueError): fixed_slots([1]*3167)
    def test_gzip(self):
        raw=b'cnt\n1\n2\n'
        self.assertEqual(extract_csv_bytes(gzip.compress(raw),'a.csv.gz','a.csv'),raw)
    def test_zip_member(self):
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:
            z.writestr('hour.csv',b'cnt\n1\n2\n')
            z.writestr('other.txt',b'ignore')
        self.assertEqual(extract_csv_bytes(out.getvalue(),'data.zip','hour.csv'),b'cnt\n1\n2\n')
    def test_nested_zip_gzip(self):
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:
            z.writestr('meter.csv.gz',gzip.compress(b'vol\n1\n2\n'))
        self.assertEqual(extract_csv_bytes(out.getvalue(),'data.zip','meter.csv.gz'),b'vol\n1\n2\n')
    def test_zip_wrong_member(self):
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z: z.writestr('hour.csv',b'cnt\n1\n')
        with self.assertRaises(ValueError):
            extract_csv_bytes(out.getvalue(),'data.zip','day.csv')
    def test_constant_window_is_eligible(self):
        slots=fixed_slots([4.0]*(32*99))
        self.assertEqual(len(slots),32)
        self.assertEqual(slots[0].invalid_count,0)
        self.assertTrue(np.all(make_target(slots[0].readings)==0))

if __name__=='__main__': unittest.main()
