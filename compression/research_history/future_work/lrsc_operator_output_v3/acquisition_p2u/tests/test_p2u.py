import io,json,tempfile,unittest,zipfile
from pathlib import Path
from p2u_acquisition_contract import (
    validate_plan, validate_url, digest_response_chunks,
    validate_archive_structure, atomic_write_new
)

PLAN=json.loads((Path(__file__).resolve().parents[1]/'P2U_SOURCE_PLAN.json').read_text())
LIM=PLAN['archive_security_limits']

def archive(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,content in files: z.writestr(name,content)
    return b.getvalue()

class P2U(unittest.TestCase):
    def test_01_exact_three_sources(self):
        self.assertTrue(validate_plan(PLAN))
    def test_02_no_source_substitution(self):
        p=json.loads(json.dumps(PLAN));p['sources'][0]['numeric_column']='lights'
        with self.assertRaises(ValueError):validate_plan(p)
    def test_03_fixed_windows(self):
        p=json.loads(json.dumps(PLAN));p['start_indices'][5]=500
        with self.assertRaises(ValueError):validate_plan(p)
    def test_04_no_known_prospective_sha(self):
        p=json.loads(json.dumps(PLAN));p['sources'][1]['content_sha256']='0'*64
        with self.assertRaises(ValueError):validate_plan(p)
    def test_05_https_exact_uri(self):
        u=PLAN['sources'][0]['proposed_archive_url']
        self.assertTrue(validate_url(u,u))
    def test_06_redirect_rejected(self):
        u=PLAN['sources'][0]['proposed_archive_url']
        with self.assertRaises(ValueError):validate_url(u,u+'?download=1')
    def test_07_http_rejected(self):
        u=PLAN['sources'][0]['proposed_archive_url']
        with self.assertRaises(ValueError):validate_url(u,u.replace('https:','http:'))
    def test_08_cross_host_rejected(self):
        u=PLAN['sources'][0]['proposed_archive_url']
        with self.assertRaises(ValueError):validate_url(u,u.replace('archive.ics.uci.edu','evil.example'))
    def test_09_chunk_bytes(self):
        b,h=digest_response_chunks(iter([b'123',b'456']),max_bytes=6,declared_length=6)
        self.assertEqual(b,b'123456');self.assertEqual(len(h),64)
    def test_10_content_length_mismatch(self):
        with self.assertRaises(ValueError):digest_response_chunks([b'a'],max_bytes=10,declared_length=2)
    def test_11_oversize_rejected(self):
        with self.assertRaises(ValueError):digest_response_chunks([b'abc',b'def'],max_bytes=5)
    def test_12_empty_response_rejected(self):
        with self.assertRaises(ValueError):digest_response_chunks([],max_bytes=10)
    def test_13_bad_chunk_type(self):
        with self.assertRaises(ValueError):digest_response_chunks([b'abc','text'],max_bytes=10)
    def test_14_valid_archive_structure(self):
        self.assertEqual(validate_archive_structure(archive([('hour.csv',b'a,b\n1,2\n')]),
                         member='hour.csv',limits=LIM)['member'],'hour.csv')
    def test_15_missing_member(self):
        with self.assertRaises(ValueError):validate_archive_structure(archive([('day.csv',b'a')]),member='hour.csv',limits=LIM)
    def test_16_traversal_rejected(self):
        with self.assertRaises(ValueError):validate_archive_structure(archive([('../bad',b'a'),('hour.csv',b'b')]),member='hour.csv',limits=LIM)
    def test_17_duplicate_member_rejected(self):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            bad=archive([('hour.csv',b'a'),('hour.csv',b'b')])
        with self.assertRaises(ValueError):validate_archive_structure(bad,member='hour.csv',limits=LIM)
    def test_18_zip_expansion_cap(self):
        lim=dict(LIM,max_uncompressed_total_bytes=2)
        with self.assertRaises(ValueError):validate_archive_structure(archive([('hour.csv',b'abc')]),member='hour.csv',limits=lim)
    def test_19_gzip_member_preserved(self):
        import gzip
        content=gzip.compress(b'a,b\n1,2\n',mtime=0)
        self.assertEqual(validate_archive_structure(archive([('Metro_Interstate_Traffic_Volume.csv.gz',content)]),
                 member='Metro_Interstate_Traffic_Volume.csv.gz',limits=LIM)['declared_member_bytes'],len(content))
    def test_20_atomic_create_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'raw.zip'
            self.assertEqual(atomic_write_new(p,b'abc')['size'],3)
            with self.assertRaises(FileExistsError):atomic_write_new(p,b'xyz')
            self.assertEqual(p.read_bytes(),b'abc')
    def test_21_offline_no_network_imports(self):
        code=(Path(__file__).resolve().parents[1]/'p2u_acquisition_contract.py').read_text()
        import ast
        tree=ast.parse(code)
        imports=[n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
        self.assertNotIn('urllib.request',imports)
        self.assertNotIn('http.client',imports)
        self.assertNotIn('requests',imports)
        self.assertNotIn('socket',imports)
    def test_22_changed_static_url_rejected(self):
        p=json.loads(json.dumps(PLAN));p['sources'][0]['proposed_archive_url']=p['sources'][0]['proposed_archive_url'].replace('374','375')
        with self.assertRaises(ValueError):validate_plan(p)
    def test_23_bad_doi_rejected(self):
        p=json.loads(json.dumps(PLAN));p['sources'][0]['doi']='10.0000/changed'
        with self.assertRaises(ValueError):validate_plan(p)
    def test_24_symlink_rejected(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:
            link=zipfile.ZipInfo('hour.csv');link.create_system=3;link.external_attr=(0o120777<<16)
            z.writestr(link,b'payload')
        with self.assertRaises(ValueError):validate_archive_structure(b.getvalue(),member='hour.csv',limits=LIM)
    def test_25_malformed_security_limits(self):
        p=json.loads(json.dumps(PLAN));p['archive_security_limits']['max_download_bytes']=-1
        with self.assertRaises(ValueError):validate_plan(p)

if __name__=='__main__':unittest.main()
