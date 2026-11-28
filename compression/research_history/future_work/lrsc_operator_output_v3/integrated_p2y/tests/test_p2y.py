"""Unit tests deliberately use fake deterministic encoders + mock archive bytes only."""
from __future__ import annotations
from dataclasses import dataclass
import csv,gzip,hashlib,io,struct,unittest,zipfile,zlib
import numpy as np
from p2y_core import Archive, METHODS, SOURCE_IDS, evaluate_mock_archives

@dataclass(frozen=True)
class Outcome:
    blob: bytes
    error: float
    fallback: bool
    label: str

class Encoder:
    pass

def pack(y, method):
    buf=b'P' if method=='p2m_frozen' else b'C'
    payload=struct.pack('<99d',*y)
    data=buf+payload
    return data+hashlib.sha256(data).digest()[:8]

def unpack(blob):
    b=bytes(blob)
    if len(b)!=1+99*8+8 or b[0:1] not in (b'P',b'C') or hashlib.sha256(b[:-8]).digest()[:8]!=b[-8:]:
        raise ValueError('bad fake stream')
    return np.array(struct.unpack('<99d',b[1:-8]),dtype=np.float64)

def choose(y,enc):
    r={m:Outcome(pack(y,m),0.0,False,m) for m in METHODS}
    return r, {m:True for m in METHODS}, 99

def error(y,r):
    return float(np.linalg.norm(y-r)/max(float(np.linalg.norm(y)),1e-100))

def target(readings):
    return np.asarray(readings,dtype=np.float64)

from p2y_fixtures import fixture_archives

class TestP2Y(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Tests use the actual immutable P2X parser, located beside P2X output on the local machine.
        from p2x_ingest import ingest_injected_archive
        cls.ingest=staticmethod(ingest_injected_archive)
        cls.fixtures=fixture_archives()
        cls.summary,cls.rows,cls.slots,cls.streams=evaluate_mock_archives(
            cls.fixtures,ingest=cls.ingest,make_target=target,Encoder=Encoder,
            portable_decode=unpack,choose=choose,comparator_decode=unpack,stable_error=error)

    def test_01_exact_three_sources(self):self.assertEqual(len(self.fixtures),3)
    def test_02_fully_accounted_slots(self):self.assertEqual(len(self.slots),96)
    def test_03_excluded_fixed_position(self):
        self.assertEqual([(r['source'],r['slot']) for r in self.slots if r['status']=='EXCLUDED'],[('bike_hourly_275',1)])
    def test_04_valid_count(self):self.assertEqual(self.summary['valid'],95)
    def test_05_excluded_count(self):self.assertEqual(self.summary['excluded'],1)
    def test_06_seven_methods_per_valid_slot(self):self.assertEqual(len(self.rows),665)
    def test_07_stream_count(self):self.assertEqual(len(self.streams),665)
    def test_08_corruptions_rejected(self):self.assertEqual(self.summary['corruption_rejections'],665)
    def test_09_zero_vector_preserved(self):
        self.assertEqual(sum(bool(r['zero_target']) for r in self.slots if r['status']=='VALID'),32)
    def test_10_no_reassigned_slot(self):
        self.assertEqual({(r['source'],r['slot']) for r in self.slots}, {(s,i) for s in SOURCE_IDS for i in range(32)})
    def test_11_all_encoded_hashes(self):
        self.assertTrue(all(hashlib.sha256(self.streams[f"{r['source']}/{r['slot']:03d}/{r['method']}.bin"]).hexdigest()==r['stream_sha256'] for r in self.rows))
    def test_12_byte_totals_reconcile(self):
        for m in METHODS:
            self.assertEqual(sum(r['encoded_bytes'] for r in self.rows if r['method']==m),self.summary['method_bytes'][m])
    def test_13_paired_savings_reconcile(self):
        self.assertEqual(sum(int(r['saved_bytes']) for r in self.slots if r['status']=='VALID'),self.summary['primary_paired_saved_bytes'])
    def test_14_duplicate_source_rejected(self):
        copies=list(self.fixtures);copies[1]=copies[0]
        with self.assertRaises(ValueError):self._run(copies)
    def test_15_reordered_sources_rejected(self):
        with self.assertRaises(ValueError):self._run(tuple(reversed(self.fixtures)))
    def test_16_bad_source_blob_rejected(self):
        x=list(self.fixtures);x[0]=Archive(SOURCE_IDS[0],b'broken')
        with self.assertRaises((ValueError,zipfile.BadZipFile)):self._run(x)
    def test_17_missing_methods_rejected(self):
        def broken(y,enc):
            r,d,k=choose(y,enc);r.pop('raw_fp64');return r,d,k
        with self.assertRaises(RuntimeError):self._run(chooser=broken)
    def test_18_wrong_decoder_rejected(self):
        with self.assertRaises(RuntimeError):self._run(portable_decoder=lambda b:np.ones(98))
    def test_19_undetected_corruption_rejected(self):
        with self.assertRaises(RuntimeError):self._run(portable_decoder=lambda b: np.zeros(99))
    def test_20_declared_error_mismatch_rejected(self):
        def bad(y,enc):
            r,d,k=choose(y,enc);r['p2m_frozen']=Outcome(r['p2m_frozen'].blob,0.9,False,'bad');return r,d,k
        with self.assertRaises(RuntimeError):self._run(chooser=bad)
    def test_21_injected_derived_vector_wrong_shape(self):
        with self.assertRaises(RuntimeError):self._run(transform=lambda x:np.zeros(98))
    def test_22_no_original_data_or_holdout_access(self):
        self.assertFalse(self.summary['original_observations_accessed']);self.assertEqual(self.summary['final_holdouts_evaluated'],0)
    def test_23_one_slot_is_not_slid(self):
        slot=next(r for r in self.slots if r['source']=='bike_hourly_275' and r['slot']==2)
        self.assertEqual(slot['start_row'],198)
    def test_24_mock_zip_metro_gzip(self):
        report=self.ingest(self.fixtures[2].blob,'metro_traffic_492')
        self.assertEqual((report['valid_slots'],report['excluded_slots']),(32,0))
    def test_25_no_excluded_encoded(self):
        self.assertFalse(any(r['source']=='bike_hourly_275' and r['slot']==1 for r in self.rows))
    def _run(self,sources=None,chooser=choose,portable_decoder=unpack,transform=target):
        return evaluate_mock_archives(self.fixtures if sources is None else sources,
            ingest=self.ingest,make_target=transform,Encoder=Encoder,portable_decode=portable_decoder,
            choose=chooser,comparator_decode=unpack,stable_error=error)
