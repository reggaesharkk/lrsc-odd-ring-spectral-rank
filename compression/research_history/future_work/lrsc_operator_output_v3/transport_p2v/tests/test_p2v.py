from __future__ import annotations
import hashlib
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from p2v_transport import (NoRedirect, validate_url, checked_metadata,
                           head_metadata_once, ingest_blob_once, atomic_seal)

URL='https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip'
HEADERS={'Content-Type':'application/zip','Content-Length':'12',
         'ETag':'"xyz"','Last-Modified':'Sun, 22 Nov 2026 00:00:00 GMT'}

class FakeResponse:
    status=200
    def __init__(self,url=URL,headers=HEADERS):self._url=url;self.headers=headers;self.read_calls=0
    def geturl(self):return self._url
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,*args):raise AssertionError('HEAD read body forbidden')

class FakeOpener:
    def __init__(self,response=None):self.requests=[];self.response=response or FakeResponse()
    def open(self,req,timeout):
        self.requests.append((req.full_url,req.get_method(),timeout))
        return self.response

class Tests(unittest.TestCase):
    def test_01_exact_https(self):self.assertTrue(validate_url(URL,URL))
    def test_02_redirect_rejected(self):
        with self.assertRaises(ValueError):validate_url(URL,URL+'?token=1')
    def test_03_http_rejected(self):
        with self.assertRaises(ValueError):validate_url(URL,'http'+URL[5:])
    def test_04_host_rejected(self):
        with self.assertRaises(ValueError):validate_url(URL,URL.replace('archive.ics.uci.edu','evil.invalid'))
    def test_05_wrong_port_rejected(self):
        u=URL.replace('archive.ics.uci.edu','archive.ics.uci.edu:444')
        with self.assertRaises(ValueError):validate_url(u,u)
    def test_06_query_rejected_even_matching(self):
        u=URL+'?x=1'
        with self.assertRaises(ValueError):validate_url(u,u)
    def test_07_head_ok(self):
        info=checked_metadata(URL,actual_url=URL,status=200,headers=HEADERS)
        self.assertEqual(info['declared_length'],12)
        self.assertFalse(info['body_read'])
        self.assertIsNone(info['archive_sha256'])
    def test_08_bad_status(self):
        with self.assertRaises(ValueError):checked_metadata(URL,actual_url=URL,status=302,headers=HEADERS)
    def test_09_no_get(self):
        with self.assertRaises(ValueError):checked_metadata(URL,actual_url=URL,status=200,headers=HEADERS,request_method='GET')
    def test_10_html_rejected(self):
        with self.assertRaises(ValueError):checked_metadata(URL,actual_url=URL,status=200,headers={'Content-Type':'text/html'})
    def test_11_length_cap(self):
        with self.assertRaises(ValueError):checked_metadata(URL,actual_url=URL,status=200,headers={'Content-Type':'application/zip','Content-Length':'999999999'})
    def test_12_length_invalid(self):
        with self.assertRaises(ValueError):checked_metadata(URL,actual_url=URL,status=200,headers={'Content-Type':'application/zip','Content-Length':'nan'})
    def test_13_header_smuggling_rejected(self):
        with self.assertRaises(ValueError):checked_metadata(URL,actual_url=URL,status=200,headers={'Content-Type':'application/zip','ETag':'good\r\nExtra:bad'})
    def test_14_header_budget(self):
        with self.assertRaises(ValueError):checked_metadata(URL,actual_url=URL,status=200,headers={'Content-Type':'application/zip','X-Super':'x'*17000})
    def test_15_injected_head_never_reads_body(self):
        c=FakeOpener();item=head_metadata_once(URL,opener=c)
        self.assertEqual(c.requests[0][1],'HEAD');self.assertEqual(item['etag'],'"xyz"')
    def test_16_injected_redirect_detected(self):
        c=FakeOpener(FakeResponse(url=URL+'?redirected=1'))
        with self.assertRaises(ValueError):head_metadata_once(URL,opener=c)
    def test_17_redirect_handler_disallows(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,'m',{},'https://elsewhere'))
    def test_18_single_pass_chunks(self):
        calls=[]
        def once():
            calls.append(1)
            yield b'ab'
            yield b'cd'
        blob,digest=ingest_blob_once(once(),cap=4,expected_length=4)
        self.assertEqual(blob,b'abcd');self.assertEqual(digest,hashlib.sha256(blob).hexdigest());self.assertEqual(calls,[1])
    def test_19_body_cap(self):
        with self.assertRaises(ValueError):ingest_blob_once([b'abc',b'def'],cap=5)
    def test_20_short_body(self):
        with self.assertRaises(ValueError):ingest_blob_once([b'abc'],cap=7,expected_length=5)
    def test_21_empty_body(self):
        with self.assertRaises(ValueError):ingest_blob_once([],cap=5)
    def test_22_wrong_body_type(self):
        with self.assertRaises(ValueError):ingest_blob_once([b'abc','text'],cap=100)
    def test_23_atomic_create(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip'; r=atomic_seal(p,b'abc')
            self.assertEqual(r['sha256'],hashlib.sha256(b'abc').hexdigest())
            self.assertEqual(p.read_bytes(),b'abc')
    def test_24_atomic_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip';atomic_seal(p,b'abc')
            with self.assertRaises(FileExistsError):atomic_seal(p,b'def')
            self.assertEqual(p.read_bytes(),b'abc')
    def test_25_no_empty_atomic_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):atomic_seal(Path(d)/'empty',b'')
    def test_26_no_head_content_hash_claim(self):
        r=checked_metadata(URL,actual_url=URL,status=200,headers={'Content-Type':'application/octet-stream'})
        self.assertIsNone(r['archive_sha256']);self.assertIsNone(r['declared_length'])

if __name__=='__main__':unittest.main()
