"""P2AC proposed policy and synthetic transport negative security tests; never network."""
import csv
import io
import json
import shutil
import tempfile
import unittest
from unittest import mock
from pathlib import Path
import gzip
import zipfile
import p2ac_policy as P
import p2ac_transport as T
import p2x_ingest as X

SIDS=P.SOURCES


def make_csv(source, *,rows=3168,overrides=None,broken=None, extra=False):
    col=X.SOURCES[source][1]
    buff=io.StringIO(newline='')
    w=csv.writer(buff)
    w.writerow(('row',col,'dummy'))
    overrides=overrides or {}
    for i in range(rows):
        if broken==i:
            w.writerow((i,1))
        else:
            w.writerow((i,overrides.get(i, str(i%13)), 'mock'))
    if extra:w.writerow((1,'2','3','4'))
    return buff.getvalue().encode()


def make_zip(source, *,csv_data=None,rows=3168,overrides=None,broken=None,extra=False, gzip_trailing=False):
    if csv_data is None:csv_data=make_csv(source,rows=rows,overrides=overrides,broken=broken,extra=extra)
    member=X.SOURCES[source][0]
    if member.endswith('.gz'):
        csv_data=gzip.compress(csv_data,mtime=0)
        if gzip_trailing:csv_data+=b'trailing'
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as f:
        f.writestr(member,csv_data)
    return output.getvalue()


class FakeResponse:
    def __init__(self, body,source=SIDS[0],status=200,headers=None,step=1024):
        self.body=body;self.off=0;self.status=status;self.url=T.SOURCE_URLS[source]
        self.headers=list(headers if headers is not None else [])
        self.step=step
    def getheaders(self):return self.headers
    def read(self,n):
        if self.off>=len(self.body):return b''
        k=min(n,self.step,len(self.body)-self.off)
        chunk=self.body[self.off:self.off+k];self.off+=len(chunk);return chunk


class ExactDecimalTests(unittest.TestCase):
    def test_01_zero(self):self.assertEqual(P.parse_exact_int('0'),0.0)
    def test_02_negative_zero(self):self.assertEqual(P.parse_exact_int('-0.000'),0.0)
    def test_03_integer_scientific(self):self.assertEqual(P.parse_exact_int('1.2e2'),120.0)
    def test_04_tiny_nonzero_rejected(self):self.assertIsNone(P.parse_exact_int('1e-999'))
    def test_05_hidden_fraction_rejected(self):self.assertIsNone(P.parse_exact_int('2.0000000000000001'))
    def test_06_float_rounding_rejected(self):self.assertIsNone(P.parse_exact_int('9007199254740993'))
    def test_07_max_in_range(self):self.assertEqual(P.parse_exact_int(str(P.MAX_EXACT_INT)),float(P.MAX_EXACT_INT))
    def test_08_range_overflow(self):self.assertIsNone(P.parse_exact_int('9007199254740992'))
    def test_09_fraction(self):self.assertIsNone(P.parse_exact_int('2.5'))
    def test_10_negative(self):self.assertIsNone(P.parse_exact_int('-2'))
    def test_11_sentinel(self):self.assertIsNone(P.parse_exact_int('-999.000'))
    def test_12_sentinel_second(self):self.assertIsNone(P.parse_exact_int('-9.999e1'))
    def test_13_nonfinite(self):
        for s in ('nan','NaN','Inf','-Infinity'):
            with self.subTest(s=s):self.assertIsNone(P.parse_exact_int(s))
    def test_14_unicode_digit(self):self.assertIsNone(P.parse_exact_int('１２'))
    def test_15_excess_token(self):self.assertIsNone(P.parse_exact_int('9'*129))
    def test_16_missing(self):self.assertIsNone(P.parse_exact_int(''))
    def test_17_all_sources(self):
        for source in SIDS:
            with self.subTest(source=source):
                obj=P.ingest_exact(make_zip(source),source,p2x=X)
                self.assertEqual((obj['valid_slots'],obj['excluded_slots']),(32,0))
    def test_18_invalid_fixed_slot(self):
        obj=P.ingest_exact(make_zip(SIDS[1],overrides={140:''}),SIDS[1],p2x=X)
        self.assertEqual(obj['slots'][1]['status'],'EXCLUDED')
        self.assertEqual(obj['slots'][0]['status'],'VALID')
        self.assertEqual(obj['slots'][2]['status'],'VALID')
    def test_19_decimal_loss_fails_slot(self):
        obj=P.ingest_exact(make_zip(SIDS[0],overrides={140:'2.0000000000000001'}),SIDS[0],p2x=X)
        self.assertEqual(obj['slots'][1]['invalid_values'],1)
    def test_20_short_source_rejected(self):
        with self.assertRaisesRegex(ValueError,'Incomplete source'):
            P.ingest_exact(make_zip(SIDS[0],rows=3167),SIDS[0],p2x=X)
    def test_21_extra_structural_columns_rejected(self):
        with self.assertRaises(ValueError):P.ingest_exact(make_zip(SIDS[0],extra=True),SIDS[0],p2x=X)
    def test_22_ragged_csv_rejected(self):
        with self.assertRaises(ValueError):P.ingest_exact(make_zip(SIDS[0],broken=250),SIDS[0],p2x=X)
    def test_23_csv_bom(self):
        raw=b'\xef\xbb\xbf'+make_csv(SIDS[0]);self.assertEqual(P.parse_fixed_windows_exact(raw,'Appliances')['valid_slots'],32)
    def test_24_zip_corruption_rejected(self):
        data=make_zip(SIDS[0]);bad=data[:60]+bytes([data[60]^128])+data[61:]
        with self.assertRaises((ValueError,zipfile.BadZipFile,RuntimeError,EOFError)):
            P.ingest_exact(bad,SIDS[0],p2x=X)
    def test_25_nested_gzip_trailing_rejected(self):
        with self.assertRaises(ValueError):P.ingest_exact(make_zip(SIDS[2],gzip_trailing=True),SIDS[2],p2x=X)
    def test_26_giant_zip_size_rejected(self):
        with self.assertRaises(ValueError):P.ingest_exact(b'PK'+b'0'*P.MAX_ZIP_BYTES,SIDS[0],p2x=X)
    def test_27_source_order(self):
        with self.assertRaises(ValueError):P.ingest_exact(make_zip(SIDS[0]),'other',p2x=X)
    def test_28_duplicate_header(self):
        raw=make_csv(SIDS[0]).replace(b'row,Appliances,dummy',b'row,Appliances,Appliances',1)
        with self.assertRaises(ValueError):P.parse_fixed_windows_exact(raw,'Appliances')
    def test_29_nul_header(self):
        raw=make_csv(SIDS[0]).replace(b'row,',b'ro\x00w,',1)
        with self.assertRaises(ValueError):P.parse_fixed_windows_exact(raw,'Appliances')
    def test_30_invalid_after_window_rejects_structure(self):
        raw=make_csv(SIDS[0],rows=3169,broken=3168)
        with self.assertRaises(ValueError):P.parse_fixed_windows_exact(raw,'Appliances')


class TransportTests(unittest.TestCase):
    def setUp(self):self.temp=Path(tempfile.mkdtemp(prefix='p2ac-test-'));self.src=SIDS[0];self.body=make_zip(self.src)
    def tearDown(self):shutil.rmtree(self.temp)
    def _capture(self,response=None):
        return T.capture_injected(self.src,response or FakeResponse(self.body),self.temp,
            validate_archive=lambda b,s:P.ingest_exact(b,s,p2x=X))
    def test_31_no_headers_with_valid_zip(self):
        report=self._capture();self.assertEqual(report['body_length'],len(self.body));self.assertFalse(report['live_network_used'])
    def test_32_hash_readback(self):
        from hashlib import sha256
        report=self._capture();self.assertEqual(report['sha256'],sha256((self.temp/self.src/'archive.zip').read_bytes()).hexdigest())
    def test_33_metadata_persisted(self):
        report=self._capture();self.assertEqual(json.loads((self.temp/self.src/'metadata.json').read_text()),report)
    def test_34_write_once_rejected(self):
        self._capture()
        with self.assertRaises(FileExistsError):self._capture()
    def test_35_redirect_status(self):
        with self.assertRaises(ValueError):self._capture(FakeResponse(self.body,status=302))
    def test_36_final_url_change(self):
        r=FakeResponse(self.body);r.url+='?alternate=1'
        with self.assertRaises(ValueError):self._capture(r)
    def test_37_location_header(self):
        with self.assertRaises(ValueError):self._capture(FakeResponse(self.body,headers=[('Location','https://evil.test')]))
    def test_38_invalid_mime(self):
        with self.assertRaises(ValueError):self._capture(FakeResponse(self.body,headers=[('Content-Type','text/html')]))
    def test_39_valid_mime(self):
        self.assertEqual(self._capture(FakeResponse(self.body,headers=[('Content-Type','application/octet-stream')]))['body_length'],len(self.body))
    def test_40_bad_content_length(self):
        with self.assertRaises(ValueError):self._capture(FakeResponse(self.body,headers=[('Content-Length',str(len(self.body)+1))]))
    def test_41_duplicate_content_length(self):
        with self.assertRaises(ValueError):self._capture(FakeResponse(self.body,headers=[('Content-Length','2'),('content-length','2')]))
    def test_42_transfer_and_length(self):
        with self.assertRaises(ValueError):self._capture(FakeResponse(self.body,headers=[('Transfer-Encoding','chunked'),('Content-Length',str(len(self.body)))]))
    def test_43_compressed_transport(self):
        with self.assertRaises(ValueError):self._capture(FakeResponse(self.body,headers=[('Content-Encoding','gzip')]))
    def test_44_oversize_declared(self):
        with self.assertRaises(ValueError):self._capture(FakeResponse(self.body,headers=[('Content-Length',str(T.BODY_CAP+1))]))
    def test_45_actual_overflow(self):
        with self.assertRaises(ValueError):list(T.iter_bounded(io.BytesIO(b'12345'),cap=4))
    def test_46_injected_truncation(self):
        with self.assertRaises((ValueError,zipfile.BadZipFile)):
            self._capture(FakeResponse(self.body[:-15]))
        self.assertFalse((self.temp/self.src).exists())
    def test_47_symlink_root(self):
        # Native symlink test where allowed. Windows without the link-creation
        # privilege (WinError 1314) instead exercises the actual fail-closed
        # is_symlink branch under a narrowly scoped predicate simulation.
        # That fallback is NOT evidence of native Windows symlink protection.
        path=self.temp/'link'
        def attempt_capture():
            T.capture_injected(self.src,FakeResponse(self.body),path,
                validate_archive=lambda b,s:P.ingest_exact(b,s,p2x=X))
        try:
            path.symlink_to(self.temp,target_is_directory=True)
        except OSError as exc:
            if getattr(exc,'winerror',None)!=1314:
                raise
            real_is_symlink=Path.is_symlink
            def isolated_is_symlink(candidate):
                return candidate == path or real_is_symlink(candidate)
            with mock.patch.object(Path,'is_symlink',autospec=True,
                                   side_effect=isolated_is_symlink) as predicate:
                with self.assertRaisesRegex(ValueError,'Symlink root'):
                    attempt_capture()
                predicate.assert_called()
            self.assertFalse((path/self.src).exists())
        else:
            with self.assertRaisesRegex(ValueError,'Symlink root'):
                attempt_capture()
    def test_48_frozen_live_blocked(self):
        with self.assertRaises(PermissionError):T.acquire_live()
    def test_49_https_plan_no_network(self):
        self.assertEqual(T.reviewed_https_plan(self.src)['network_execution'],'DISABLED_IN_P2AC')
    def test_50_wrong_source(self):
        with self.assertRaises(ValueError):T.validate_response_headers('wrong',200,[],T.SOURCE_URLS[self.src])
    def test_51_corrupt_zip_cleanup(self):
        with self.assertRaises((ValueError,zipfile.BadZipFile)):
            self._capture(FakeResponse(b'not a zip'))
        self.assertFalse((self.temp/self.src).exists())
    def test_52_exact_body_content_length(self):
        self.assertEqual(self._capture(FakeResponse(self.body,headers=[('Content-Length',str(len(self.body)))]))['body_length'],len(self.body))
    def test_53_bad_transfer_encoding(self):
        with self.assertRaises(ValueError):self._capture(FakeResponse(self.body,headers=[('Transfer-Encoding','gzip')]))
    def test_54_size_reader_zero(self):
        with self.assertRaises(ValueError):list(T.iter_bounded(io.BytesIO(b'')))

if __name__=='__main__':unittest.main()
