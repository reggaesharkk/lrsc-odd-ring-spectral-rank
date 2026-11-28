import csv,gzip,io,struct,unittest,zipfile,zlib,hashlib,tempfile
from pathlib import Path
from unittest.mock import patch
import p2x_ingest as ing

def zipit(entries, compression=zipfile.ZIP_DEFLATED):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=compression) as z:
        for k,v in entries:z.writestr(k,v)
    return buf.getvalue()

def synthetic_csv(column, n=3168, corrupt=None, header=None):
    out=io.StringIO(newline='')
    wr=csv.writer(out)
    wr.writerow(header or ['time',column,'other'])
    for i in range(n):
        cell=corrupt.get(i,str(float(i%20))) if corrupt else str(float(i%20))
        wr.writerow([i,cell,'ok'])
    return out.getvalue().encode('utf-8')

class P2XTests(unittest.TestCase):
    def test_01_all_three_valid(self):
        for sid,(name,column,nested) in ing.SOURCES.items():
            c=synthetic_csv(column)
            b=zipit([(name,gzip.compress(c,mtime=0) if nested else c)])
            r=ing.ingest_injected_archive(b,sid)
            self.assertEqual((r['valid_slots'],r['excluded_slots'],r['source_total_rows']),(32,0,3168))
    def test_02_fixed_row_positions(self):
        r=ing.parse_fixed_windows(synthetic_csv('cnt'),'cnt')
        self.assertEqual([x['start_row'] for x in r['slots']],[i*99 for i in range(32)])
    def test_03_one_missing_number_excludes_only_one(self):
        r=ing.parse_fixed_windows(synthetic_csv('cnt',corrupt={99:''}),'cnt')
        self.assertEqual((r['valid_slots'],r['excluded_slots']),(31,1))
        self.assertEqual((r['slots'][1]['invalid_values'],r['slots'][1]['status']),(1,'EXCLUDED'))
    def test_04_nonfinite_NaN_excluded(self):
        r=ing.parse_fixed_windows(synthetic_csv('cnt',corrupt={100:'NaN'}),'cnt')
        self.assertEqual(r['slots'][1]['invalid_values'],1)
    def test_05_nonfinite_infinity_excluded(self):
        r=ing.parse_fixed_windows(synthetic_csv('cnt',corrupt={3150:'-Inf'}),'cnt')
        self.assertEqual(r['slots'][31]['invalid_values'],1)
    def test_06_float_overflow_excluded(self):
        r=ing.parse_fixed_windows(synthetic_csv('cnt',corrupt={0:'1e999'}),'cnt')
        self.assertEqual(r['slots'][0]['status'],'EXCLUDED')
    def test_07_zero_is_valid(self):
        r=ing.parse_fixed_windows(synthetic_csv('cnt',corrupt={0:'0'}),'cnt')
        self.assertEqual(r['slots'][0]['values'][0],0)
    def test_08_excess_short_input_not_reallocated(self):
        r=ing.parse_fixed_windows(synthetic_csv('cnt', n=110),'cnt')
        self.assertEqual((r['valid_slots'],r['excluded_slots']),(1,31))
        self.assertEqual(r['slots'][1]['missing_rows'],88)
    def test_09_more_rows_does_not_create_more_windows(self):
        r=ing.parse_fixed_windows(synthetic_csv('cnt',n=3300),'cnt')
        self.assertEqual(len(r['slots']),32)
        self.assertEqual(r['valid_slots'],32)
    def test_10_missing_column_rejected(self):
        with self.assertRaises(ValueError):ing.parse_fixed_windows(synthetic_csv('other'),'cnt')
    def test_11_duplicate_column_rejected(self):
        with self.assertRaises(ValueError):ing.parse_fixed_windows(b'cnt,cnt\n1,2\n','cnt')
    def test_12_empty_csv_rejected(self):
        with self.assertRaises(ValueError):ing.parse_fixed_windows(b'','cnt')
    def test_13_invalid_utf8_rejected(self):
        with self.assertRaises(ValueError):ing.parse_fixed_windows(b'cnt\n\xff','cnt')
    def test_14_column_count_rejected(self):
        with self.assertRaises(ValueError):ing.parse_fixed_windows(b'a,cnt\n1,2,3\n','cnt')
    def test_15_nul_rejected(self):
        with self.assertRaises(ValueError):ing.parse_fixed_windows(b'cnt\x00\n0\n','cnt')
    def test_16_utf8_bom_supported(self):
        r=ing.parse_fixed_windows(b'\xef\xbb\xbfcnt\n1\n','cnt')
        self.assertEqual(r['source_total_rows'],1)
    def test_17_archive_source_unknown(self):
        with self.assertRaises(ValueError):ing.extract_expected_member(b'abc','other')
    def test_18_archive_html_rejected(self):
        with self.assertRaises(ValueError):ing.extract_expected_member(b'<html>oops</html>','bike_hourly_275')
    def test_19_archive_missing_expected_member(self):
        with self.assertRaises(ValueError):ing.extract_expected_member(zipit([('day.csv',b'x')]),'bike_hourly_275')
    def test_20_archive_duplicate(self):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            b=zipit([('hour.csv',b'first'),('hour.csv',b'second')])
        with self.assertRaises(ValueError):ing.extract_expected_member(b,'bike_hourly_275')
    def test_21_archive_traversal(self):
        with self.assertRaises(ValueError):ing.extract_expected_member(zipit([('../evil',b'x'),('hour.csv',b'x')]),'bike_hourly_275')
    def test_22_archive_backslash(self):
        with self.assertRaises(ValueError):ing.extract_expected_member(zipit([('..\\x',b'x'),('hour.csv',b'x')]),'bike_hourly_275')
    def test_23_archive_absolute(self):
        with self.assertRaises(ValueError):ing.extract_expected_member(zipit([('/file',b'x'),('hour.csv',b'x')]),'bike_hourly_275')
    def test_24_archive_symlink(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:
            link=zipfile.ZipInfo('hour.csv');link.create_system=3;link.external_attr=(0o120777<<16)
            z.writestr(link,b'payload')
        with self.assertRaises(ValueError):ing.extract_expected_member(b.getvalue(),'bike_hourly_275')
    def test_25_zip_member_expansion_limit(self):
        with patch.object(ing,'MAX_SINGLE_MEMBER',10):
            with self.assertRaises(ValueError):ing.extract_expected_member(zipit([('hour.csv',b'12345678901')]),'bike_hourly_275')
    def test_26_zip_ratio_limit(self):
        with patch.object(ing,'MAX_RATIO',500):
            with self.assertRaises(ValueError):ing.extract_expected_member(zipit([('hour.csv',b'0'*200000)]),'bike_hourly_275')
    def test_27_zip_wrong_crc(self):
        b=bytearray(zipit([('hour.csv',b'abc123')],compression=zipfile.ZIP_STORED))
        index=b.find(b'abc123');self.assertGreaterEqual(index,0);b[index]=ord('x')
        with self.assertRaises((ValueError,zipfile.BadZipFile)):ing.extract_expected_member(bytes(b),'bike_hourly_275')
    def test_28_zip_bzip2_mode_rejected(self):
        with self.assertRaises(ValueError):ing.extract_expected_member(zipit([('hour.csv',b'test')],compression=zipfile.ZIP_BZIP2),'bike_hourly_275')
    def test_29_nested_gzip_success(self):
        c=synthetic_csv('traffic_volume');r=ing.inflate_nested_gzip(gzip.compress(c,mtime=0))
        self.assertEqual(r,c)
    def test_30_gzip_truncation_rejected(self):
        with self.assertRaises(ValueError):ing.inflate_nested_gzip(gzip.compress(b'abc')[:-4])
    def test_31_gzip_trailing_bytes_rejected(self):
        with self.assertRaises(ValueError):ing.inflate_nested_gzip(gzip.compress(b'abc')+b'evil')
    def test_32_gzip_concatenation_rejected(self):
        with self.assertRaises(ValueError):ing.inflate_nested_gzip(gzip.compress(b'abc')+gzip.compress(b'xyz'))
    def test_33_gzip_expansion_limit(self):
        with patch.object(ing,'MAX_CSV',10):
            with self.assertRaises(ValueError):ing.inflate_nested_gzip(gzip.compress(b'a'*100))
    def test_34_member_hash_matches(self):
        content=synthetic_csv('cnt');archive=zipit([('hour.csv',content)])
        r=ing.ingest_injected_archive(archive,'bike_hourly_275')
        self.assertEqual(r['archive_sha256'],hashlib.sha256(archive).hexdigest())
        self.assertEqual(r['member_sha256'],hashlib.sha256(content).hexdigest())
    def test_35_csv_quoted_number(self):
        r=ing.parse_fixed_windows(b'cnt,x\n"2.5",a\n','cnt')
        self.assertEqual(r['slots'][0]['status'],'EXCLUDED')
        self.assertEqual(r['slots'][0]['invalid_values'],0)
    def test_36_unsupported_gzip_is_not_accepted(self):
        b=zipit([('Metro_Interstate_Traffic_Volume.csv.gz',b'notgzip')])
        with self.assertRaises(ValueError):ing.ingest_injected_archive(b,'metro_traffic_492')
    def test_37_extra_corrupt_member_crc_rejected(self):
        b=bytearray(zipit([('hour.csv',b'abc'),('extra.bin',b'BADCONTENT')],compression=zipfile.ZIP_STORED))
        index=b.find(b'BADCONTENT');self.assertGreaterEqual(index,0);b[index]=ord('X')
        with self.assertRaises((ValueError,zipfile.BadZipFile)):ing.extract_expected_member(bytes(b),'bike_hourly_275')
    def test_38_no_network_imports(self):
        import ast
        p=Path(ing.__file__);root=ast.parse(p.read_text())
        names={node.module for node in ast.walk(root) if isinstance(node,ast.ImportFrom)}
        names|={node.names[0].name for node in ast.walk(root) if isinstance(node,ast.Import)}
        self.assertTrue(not names & {'requests','urllib.request','socket','http.client'})
    def test_39_missing_in_next_slot_not_imputed(self):
        r=ing.parse_fixed_windows(synthetic_csv('cnt',corrupt={198:'  '}),'cnt')
        self.assertEqual((r['slots'][1]['status'],r['slots'][2]['status']),('VALID','EXCLUDED'))
        self.assertEqual(r['slots'][2]['start_row'],198)
    def test_40_csv_malformed_quote_rejected(self):
        with self.assertRaises(ValueError):ing.parse_fixed_windows(b'cnt,x\n"1,bad\n','cnt')

if __name__=='__main__':unittest.main()
