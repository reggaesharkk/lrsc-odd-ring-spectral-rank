"""P2W strictly offline tests: synthetic HTTP transcripts and byte chunks only."""
import io, unittest, zipfile, warnings
from unittest.mock import patch
from p2w_guard import parse_head, simulated_bounded_get, SOURCES

NAME='bike_hourly_275'; URL, MEMBER=SOURCES[NAME]
def zipbody(records=None):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in (records or [(MEMBER,b'cnt\n1\n2\n')]):z.writestr(name,data)
    return out.getvalue()
def run(body=None, **kw):
    data=body if body is not None else zipbody()
    return simulated_bounded_get(NAME,actual_url=kw.get('url',URL),status=kw.get('status',200),
        response_headers=kw.get('headers',[]),body_chunks=kw.get('chunks',[data]))

class P2WGuardTests(unittest.TestCase):
    def test_01_missing_both_headers_indeterminate(self):
        v=parse_head(b'HTTP/1.1 200 OK\r\nServer: nginx\r\nConnection: keep-alive\r\n')
        self.assertEqual(v['head_decision'],'INDETERMINATE_METADATA_MISSING')
    def test_02_present_headers_plausible_only(self):
        v=parse_head(b'HTTP/1.1 200 OK\r\nContent-Type: application/zip\r\nContent-Length: 30\r\n')
        self.assertEqual(v['head_decision'],'HEAD_METADATA_PLAUSIBLE_NOT_ARCHIVE_VERIFIED')
    def test_03_head_html_denied(self):
        with self.assertRaises(ValueError):parse_head(b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n')
    def test_04_head_redirect_denied(self):
        with self.assertRaises(ValueError):parse_head(b'HTTP/1.1 302 Found\r\nLocation: https://example.com\r\n')
    def test_05_head_duplicate_rejected(self):
        with self.assertRaises(ValueError):parse_head(b'HTTP/1.1 200 OK\r\nServer: a\r\nSERVER: b\r\n')
    def test_06_get_mock_without_headers_validated(self):
        r=run();self.assertEqual(r['network_requests'],0);self.assertFalse(r['content_length_present'])
    def test_07_get_mock_with_headers_validated(self):
        data=zipbody();r=run(headers=[('Content-Type','application/octet-stream'),('Content-Length',str(len(data)))])
        self.assertTrue(r['content_type_present']);self.assertTrue(r['content_length_present'])
    def test_08_get_html_rejected(self):
        with self.assertRaises(ValueError):run(body=b'<!doctype html>')
    def test_09_get_error_status_rejected(self):
        with self.assertRaises(ValueError):run(status=404)
    def test_10_get_redirect_url_rejected(self):
        with self.assertRaises(ValueError):run(url=URL+'?next=1')
    def test_11_get_declared_length_mismatch(self):
        with self.assertRaises(ValueError):run(headers=[('Content-Length','99')])
    def test_12_get_unapproved_mime(self):
        with self.assertRaises(ValueError):run(headers=[('Content-Type','text/html')])
    def test_13_get_invalid_compressed_content(self):
        with self.assertRaises(ValueError):run(body=b'PK\x03\x04notreallyzip')
    def test_14_get_missing_exact_member(self):
        with self.assertRaises(ValueError):run(body=zipbody([('other.csv',b'a')]))
    def test_15_get_path_traversal(self):
        with self.assertRaises(ValueError):run(body=zipbody([('../attack',b'x'),(MEMBER,b'a')]))
    def test_16_get_zip_duplicate_member(self):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            blob=zipbody([(MEMBER,b'x'),(MEMBER,b'y')])
        with self.assertRaises(ValueError):run(body=blob)
    def test_17_get_zip_expansion_cap(self):
        # Highly compressible data: reject via compression-ratio check before extracting.
        with patch('p2w_guard.MAX_RATIO', 100):
            with self.assertRaises(ValueError):run(body=zipbody([(MEMBER,b'0'*300000)]))
    def test_18_get_corrupt_crc(self):
        blob=bytearray(zipbody());idx=blob.index(b'cnt\n') if b'cnt\n' in blob else -1
        if idx<0:
            # Use stored ZIP to force deterministic location of literal member bytes.
            o=io.BytesIO()
            with zipfile.ZipFile(o,'w',compression=zipfile.ZIP_STORED) as z:z.writestr(MEMBER,b'count,abc')
            blob=bytearray(o.getvalue());idx=blob.index(b'count,abc')
        blob[idx]^=1
        with self.assertRaises(ValueError):run(body=bytes(blob))
    def test_19_get_truncated_body(self):
        with self.assertRaises(ValueError):run(body=zipbody()[:-10])
    def test_20_get_duplicate_headers(self):
        with self.assertRaises(ValueError):run(headers=[('Content-Type','application/zip'),('content-type','application/zip')])
    def test_21_get_http_encoding_denied(self):
        with self.assertRaises(ValueError):run(headers=[('Content-Encoding','gzip')])
    def test_22_source_substitution_denied(self):
        with self.assertRaises(ValueError):simulated_bounded_get('other',actual_url=URL,status=200,response_headers=[],body_chunks=[zipbody()])
    def test_23_empty_body_rejected(self):
        with self.assertRaises(ValueError):run(chunks=[])
    def test_24_blank_chunk_rejected(self):
        with self.assertRaises(ValueError):run(chunks=[b''])
    def test_25_malformed_head_rejected(self):
        with self.assertRaises(ValueError):parse_head(b'HTTP/1.1 200 OK\r\nnot a header\r\n')
    def test_26_no_network_transport_in_module(self):
        import ast
        from pathlib import Path
        p=Path(__file__).resolve().parents[1]/'p2w_guard.py'
        tree=ast.parse(p.read_text())
        modules=[n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
        self.assertNotIn('urllib.request',modules)
        self.assertNotIn('http.client',modules)
        self.assertNotIn('requests',modules)

if __name__=='__main__':unittest.main()
