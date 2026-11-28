import hashlib
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import p2ac_i3_transport_candidate as t

class Response:
    def __init__(self, body=b'PK\x03\x04fake', status=200, headers=None, url=None):
        self.stream=io.BytesIO(body)
        self.status=status
        self.headers=headers if headers is not None else [('Content-Length',str(len(body))),('Content-Type','application/zip')]
        self.url=url or t.SOURCE_URLS['appliance_energy_374']
    def getheaders(self): return self.headers
    def read(self,n):return self.stream.read(n)

class TransportTests(unittest.TestCase):
    def test_01_known_pin(self):
        self.assertEqual(t.pinned_target('bike_hourly_275')[0],t.HOST)
    def test_02_unknown_pin(self):
        with self.assertRaises(t.TransportRejected): t.pinned_target('evil')
    def test_03_none_pin(self):
        with self.assertRaises(t.TransportRejected): t.pinned_target(None)
    def test_04_good_headers(self):
        self.assertEqual(t.validate_headers(200,[('Content-Type','application/zip'),('Content-Length','100')])['content_length'],100)
    def test_05_missing_headers_accepted(self):
        self.assertIsNone(t.validate_headers(200,[])['content_length'])
    def test_06_redirect_rejected(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(302,[])
    def test_07_location_on_200_rejected(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('Location','https://evil.test/')])
    def test_08_range_rejected(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('Content-Range','bytes 0-1/1')])
    def test_09_duplicate_length_rejected(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('Content-Length','1'),('content-length','1')])
    def test_10_injection_rejected(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('X-Test','ok\r\nInjected: true')])
    def test_11_decompression_rejected(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('Content-Encoding','gzip')])
    def test_12_ambiguous_framing_rejected(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('Content-Length','1'),('Transfer-Encoding','chunked')])
    def test_13_mime_rejected(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('Content-Type','text/html')])
    def test_14_large_length_rejected(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('Content-Length',str(t.BODY_CAP+1))])
    def test_15_empty_rejected(self):
        with self.assertRaises(t.TransportRejected):list(t.iter_chunks(io.BytesIO(b'')))
    def test_16_bounded_body(self):
        with self.assertRaises(t.TransportRejected):list(t.iter_chunks(io.BytesIO(b'abcd'),cap=3))
    def test_17_body_exact_cap(self):
        self.assertEqual(b''.join(t.iter_chunks(io.BytesIO(b'abcd'),cap=4)),b'abcd')
    def test_18_dns_public_pin(self):
        fake=lambda *args,**kwargs:[(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',('8.8.8.8',443))]
        self.assertEqual(t.resolved_public_endpoint(t.HOST,resolver=fake)[1],'8.8.8.8')
    def test_19_dns_private_rejected(self):
        fake=lambda *args,**kwargs:[(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',('127.0.0.1',443))]
        with self.assertRaises(t.TransportRejected):t.resolved_public_endpoint(t.HOST,resolver=fake)
    def test_20_dns_mixed_rejected(self):
        fake=lambda *args,**kwargs:[(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',('8.8.8.8',443)),(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',('10.2.3.4',443))]
        with self.assertRaises(t.TransportRejected):t.resolved_public_endpoint(t.HOST,resolver=fake)
    def test_21_no_dns_rebinding(self):
        fake=lambda *args,**kwargs:[(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',('8.8.4.4',443))]
        family,ip=t.resolved_public_endpoint(t.HOST,resolver=fake)
        self.assertEqual(ip,'8.8.4.4')
        self.assertEqual(family,socket.AF_INET)
    def test_22_live_blocked(self):
        with self.assertRaises(PermissionError):t.acquire_live('anything')
    def test_23_injected_success_receipt(self):
        body=b'PK\x03\x04example'
        def validator(data,source):
            return {'archive_sha256':hashlib.sha256(data).hexdigest(),'csv_sha256':'0'*64,'slots':[None]*32}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            out=t.capture_injected_only('appliance_energy_374',Response(body),p,validate_archive=validator)
            self.assertEqual(out['status'],'OFFLINE_VALIDATED')
            self.assertEqual(out['network_requests'],0)
            ap=Path(out['attempt_directory'])
            self.assertEqual((ap/'archive.zip').read_bytes(),body)
            self.assertEqual(json.loads((ap/'receipt.json').read_text())['archive_sha256'],hashlib.sha256(body).hexdigest())
    def test_24_injected_bad_hash_keeps_failure(self):
        def validator(data,source):return {'archive_sha256':'f'*64,'slots':[None]*32}
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(t.TransportRejected):t.capture_injected_only('appliance_energy_374',Response(),Path(d),validate_archive=validator)
            attempts=list(Path(d).glob('.pending-i3-*'))
            self.assertEqual(len(attempts),1)
            self.assertEqual(json.loads((attempts[0]/'receipt.json').read_text())['status'],'FAILED')
    def test_25_injected_length_mismatch_keeps_failure(self):
        with tempfile.TemporaryDirectory() as d:
            r=Response(b'bytes',headers=[('Content-Length','10')])
            with self.assertRaises(t.TransportRejected):t.capture_injected_only('appliance_energy_374',r,Path(d),validate_archive=lambda *args:None)
            attempts=list(Path(d).glob('.pending-i3-*'))
            self.assertEqual(len(attempts),1)
            self.assertIn('Declared and received',json.loads((attempts[0]/'receipt.json').read_text())['error'])
    def test_26_injected_final_url_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            r=Response(url='https://evil.invalid/')
            with self.assertRaises(t.TransportRejected):t.capture_injected_only('appliance_energy_374',r,Path(d),validate_archive=lambda *args:None)
    def test_27_symlink_root_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            child=Path(d)/'alias'
            try:child.symlink_to(Path(d),target_is_directory=True)
            except (OSError,NotImplementedError) as e:
                if getattr(e,'winerror',None) == 1314 or isinstance(e,NotImplementedError):
                    self.skipTest('Native symlink creation unavailable; no simulated claim')
                raise
            with self.assertRaises(t.TransportRejected):t.capture_injected_only('appliance_energy_374',Response(),child,validate_archive=lambda *args:None)
    def test_28_no_retries_in_mock_capture(self):
        with tempfile.TemporaryDirectory() as d:
            r=Response(b'a',status=503)
            with self.assertRaises(t.TransportRejected):t.capture_injected_only('appliance_energy_374',r,Path(d),validate_archive=lambda *args:None)
            self.assertEqual(len(list(Path(d).glob('.pending-i3-*'))),1)
    def test_29_missing_root_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(t.TransportRejected):t.capture_injected_only('appliance_energy_374',Response(),Path(d)/'missing',validate_archive=lambda *args:None)
    def test_30_bad_validator_slot_count(self):
        body=b'PK'
        def validator(data,source):return {'archive_sha256':hashlib.sha256(data).hexdigest(),'slots':[None]*31}
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(t.TransportRejected):t.capture_injected_only('appliance_energy_374',Response(body),Path(d),validate_archive=validator)
    def test_31_bad_transfer_encoding(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('Transfer-Encoding','gzip')])
    def test_32_huge_headers(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('X-V', 'a'*17000)])
    def test_33_bad_content_length(self):
        with self.assertRaises(t.TransportRejected):t.validate_headers(200,[('Content-Length','+10')])

if __name__=='__main__':unittest.main()
