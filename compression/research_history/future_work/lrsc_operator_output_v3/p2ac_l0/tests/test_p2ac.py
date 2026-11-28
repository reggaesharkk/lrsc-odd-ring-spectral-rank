import unittest
import tempfile
from pathlib import Path
from p2ac_cross_platform import compare_records, slots_agree, digest, verify_manifest

class TestP2ACL0(unittest.TestCase):
    def r(self,slot,sha='a'*64):
        return dict(source='a',slot=slot,method='m',start_row=slot*99,
          encoded_bytes=13,stream_sha256=sha,label='m',support_k='',
          fallback='False',direct_valid='True',relative_l2='0')
    def test_01_digest(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'test.bin';f.write_bytes(b'abc')
            self.assertEqual(digest(f),'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
    def test_02_manifest_rejects_wrong_count(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'M.txt').write_text('')
            with self.assertRaises(ValueError):verify_manifest(d,'M.txt',1)
    def test_03_manifest_rejects_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'M.txt').write_text('a'*64+'  ../secret\n')
            with self.assertRaises(ValueError):verify_manifest(d,'M.txt',1)
    def test_04_manifest_rejects_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'t.bin';f.write_bytes(b'a');s=digest(f)
            (Path(d)/'M.txt').write_text(s+'  t.bin\n'+s+'  t.bin\n')
            with self.assertRaises(ValueError):verify_manifest(d,'M.txt',2)
    def test_05_manifest_accepts_exact(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'t.bin';f.write_bytes(b'a');s=digest(f)
            (Path(d)/'M.txt').write_text(s+'  t.bin\n')
            self.assertEqual(verify_manifest(d,'M.txt',1),1)
    def test_06_manifest_rejects_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'t.bin';f.write_bytes(b'a');s=digest(f)
            (Path(d)/'M.txt').write_text(s+'  t.bin\n');f.write_bytes(b'b')
            with self.assertRaises(ValueError):verify_manifest(d,'M.txt',1)
    def test_07_compare_missing_rejected(self):
        with self.assertRaises(ValueError):compare_records([self.r(0)],[self.r(0)])
    def test_08_compare_duplicates_rejected(self):
        with self.assertRaises(ValueError):compare_records([self.r(0),self.r(0)],[self.r(0)])
    def test_09_slots_missing_false(self):
        self.assertFalse(slots_agree([],[]))
    def test_10_slots_compare(self):
        def slot(i):return dict(source='a',slot=i,start_row=i*99,status='VALID',invalid_values=0,
            missing_rows=0,p2m_bytes=10,dense_zlib_bytes=11,saved_bytes=1,zero_target='False')
        s=[slot(i) for i in range(96)]
        self.assertTrue(slots_agree(s,s))
        bad=[dict(x) for x in s];bad[-1]['status']='EXCLUDED'
        self.assertFalse(slots_agree(s,bad))

if __name__=='__main__':unittest.main()
