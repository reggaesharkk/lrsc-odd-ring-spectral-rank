"""Independent I2 auditor tests. All fixtures are artificial and generated in temp dirs."""
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import p2ac_i2_readonly_audit as A


def sha(blob):return hashlib.sha256(blob).hexdigest()


def make_fixture(root):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    valid={(s,i) for s in A.SOURCES for i in range(32) if (s,i)!=(A.SOURCES[1],1)}
    slots=[];target=[];cases=[]
    for s in A.SOURCES:
        for i in range(32):
            good=(s,i) in valid
            slots.append(dict(source=s,slot=i,start_row=i*99,status='VALID' if good else 'EXCLUDED',
                invalid_values=0 if good else 1,missing_rows=0,p2m_bytes=10 if good else '',
                dense_zlib_bytes=11 if good else '',saved_bytes=1 if good else '',
                zero_target=('True' if s==A.SOURCES[0] else 'False') if good else ''))
            target.append(dict(source=s,slot=i,start_row=i*99,status='VALID' if good else 'EXCLUDED',
                invalid_values=0 if good else 1,target_sha256=sha(f'{s}:{i}'.encode()) if good else ''))
            if good:
                for j,m in enumerate(A.METHODS):
                    n=10 if m=='p2m_frozen' else 11 if m=='dense_fp16_zlib' else 12+j
                    cases.append(dict(source=s,slot=i,start_row=i*99,method=m,label=m,
                        encoded_bytes=n,relative_l2='0',fallback='False',direct_valid='True',
                        support_k=0,stream_sha256=sha(f'{s}:{i}:{m}'.encode())))
    def makecsv(name, rows):
        with (root/name).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    makecsv('p2ac_cases.csv',cases)
    makecsv('p2ac_slots.csv',slots)
    makecsv('p2ac_target_sha256.csv',target)
    totals={m:sum(int(c['encoded_bytes']) for c in cases if c['method']==m) for m in A.METHODS}
    per={}
    for s in A.SOURCES:
        n=32 if s!=A.SOURCES[1] else 31
        per[s]={'allocated_slots':32,'eligible_slots':n,'excluded_slots':32-n,
            'paired_saved_bytes':n,'wins':n,'ties':0,'losses':0}
    metrics={'allocated_slots':96,'eligible_slots':95,'excluded_slots':1,'streams':665,
             'serialized_bytes_by_method':totals,'primary_saved_bytes':95,
             'per_source':per}
    (root/'P2AC_METRICS.json').write_text(json.dumps(metrics)+'\n',encoding='utf-8')
    summary={'status':'P2AC_I1_R2_COMPLETE_SYNTHETIC_INTEGRATION_NOT_FINAL',
             'tests':'71/71','codec_streams':'665/665','p2y_sha256_replayed':'665/665',
             'corruption_rejections':'665/665','synthetic_captures':'3/3',
             'fixed_slots':'96/96','valid_slots':95,'excluded_slots':1,
             'GET_requests':0,'HEAD_requests':0,
             'historical_holdouts_accessed':False,'preregistration_frozen':False,'production_approved':False}
    (root/'P2AC_SUMMARY.json').write_text(json.dumps(summary),encoding='utf-8')
    (root/'P2AC_TESTS_CONSOLE.txt').write_text('Ran 71 tests in 0.1s\n\nOK\n',encoding='utf-8')
    receipts=[]
    for s in A.SOURCES:
        dest=root/'synthetic_captures'/s
        dest.mkdir(parents=True)
        payload=b'FAKE_ZIP_NOT_A_VALID_ARCHIVE_FOR_UNIT_TEST_'+s.encode()
        (dest/'archive.zip').write_bytes(payload)
        r={'source_id':s,'sha256':sha(payload),'body_length':len(payload),
           'origin':'INJECTED_TEST_RESPONSE_ONLY','live_network_used':False,
           'preregistration_frozen':False}
        (dest/'metadata.json').write_text(json.dumps(r),encoding='utf-8')
        receipts.append(r)
    (root/'P2AC_CAPTURE_LEDGER.json').write_text(json.dumps(receipts),encoding='utf-8')
    # R2 has 13 original source/test files; create harmless placeholders only
    # to exercise the 26-entry manifest contract. No reproduction claimed.
    for i in range(13):
        (root/f'placeholder_{i}.txt').write_text(f'fixture {i}',encoding='utf-8')
    lines=[]
    for file in sorted(root.rglob('*')):
        if file.is_file():
            lines.append(f'{A.digest(file)}  {file.relative_to(root).as_posix()}\n')
    assert len(lines)==26
    (root/'P2AC_EVIDENCE_SHA256.txt').write_text(''.join(lines),encoding='utf-8')
    return root


class SecurityAuditTests(unittest.TestCase):
    def test_01_valid_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'a.txt').write_text('a')
            (root/'SHA256SUMS.txt').write_text(A.digest(root/'a.txt')+'  a.txt\n')
            self.assertEqual(len(A.check_manifest(root,'SHA256SUMS.txt',1)),1)

    def test_02_duplicate_manifest_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'a.txt').write_text('a')
            line=A.digest(root/'a.txt')+'  a.txt\n'
            (root/'manifest.txt').write_text(line*2)
            with self.assertRaisesRegex(A.AuditFailure,'Duplicate'):
                A.check_manifest(root,'manifest.txt',2)

    def test_03_path_escape_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'manifest.txt').write_text('a'*64+'  ../escape\n')
            with self.assertRaises(A.AuditFailure):A.check_manifest(root,'manifest.txt',1)

    def test_04_symlink_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'a.txt').write_text('a')
            link=root/'b.txt'
            try:link.symlink_to(root/'a.txt')
            except (OSError,NotImplementedError):self.skipTest('Native symlink not supported')
            (root/'manifest.txt').write_text(A.digest(root/'a.txt')+'  b.txt\n')
            with self.assertRaisesRegex(A.AuditFailure,'Symlink'):
                A.check_manifest(root,'manifest.txt',1)

    def test_05_missing_file_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'manifest.txt').write_text('a'*64+'  missing.txt\n')
            with self.assertRaises((A.AuditFailure,FileNotFoundError)):
                A.check_manifest(root,'manifest.txt',1)

    def test_06_hash_tamper_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'a.txt').write_text('a')
            (root/'manifest.txt').write_text('a'*64+'  a.txt\n')
            with self.assertRaisesRegex(A.AuditFailure,'mismatch'):
                A.check_manifest(root,'manifest.txt',1)

    def test_07_json_key_order_ignored(self):
        self.assertIsNone(A.compare_json_strict({'b':2,'a':1},{'a':1,'b':2}))

    def test_08_json_value_type_matters(self):
        self.assertEqual(A.compare_json_strict({'a':True},{'a':1}),'$.a:type')

    def test_09_fully_formed_artificial_audit(self):
        with tempfile.TemporaryDirectory() as d:
            result=make_fixture(Path(d)/'result')
            audit=A.inspect_output(result)
            self.assertEqual((audit['slots'],audit['cases'],audit['primary_saved_bytes']),(96,665,95))

    def test_10_missing_case_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            result=make_fixture(Path(d)/'result')
            casefile=result/'p2ac_cases.csv'
            casefile.write_text('\n'.join(casefile.read_text().splitlines()[:-1])+'\n')
            with self.assertRaisesRegex(A.AuditFailure,'mismatch'):
                A.inspect_output(result)

    def test_11_corrupt_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            result=make_fixture(Path(d)/'result')
            (result/'P2AC_METRICS.json').write_text('{}')
            with self.assertRaisesRegex(A.AuditFailure,'hash mismatch'):
                A.inspect_output(result)

    def test_12_metric_tamper_with_updated_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            result=make_fixture(Path(d)/'result')
            metrics=result/'P2AC_METRICS.json'
            data=json.loads(metrics.read_text());data['primary_saved_bytes']=200
            metrics.write_text(json.dumps(data))
            manifest=result/'P2AC_EVIDENCE_SHA256.txt'
            lines=[(A.digest(metrics)+'  P2AC_METRICS.json' if line.endswith('  P2AC_METRICS.json') else line)
                   for line in manifest.read_text().splitlines()]
            manifest.write_text('\n'.join(lines)+'\n')
            with self.assertRaisesRegex(A.AuditFailure,'Primary byte contrast drift'):
                A.inspect_output(result)

    def test_13_capture_metadata_tamper_detected(self):
        with tempfile.TemporaryDirectory() as d:
            result=make_fixture(Path(d)/'result')
            r= result/'synthetic_captures'/A.SOURCES[0]/'metadata.json'
            obj=json.loads(r.read_text());obj['origin']='REAL';r.write_text(json.dumps(obj))
            manifest=result/'P2AC_EVIDENCE_SHA256.txt'
            name=f'synthetic_captures/{A.SOURCES[0]}/metadata.json'
            manifest.write_text('\n'.join((A.digest(r)+'  '+name if x.endswith('  '+name) else x)
                                     for x in manifest.read_text().splitlines())+'\n')
            with self.assertRaisesRegex(A.AuditFailure,'metadata differs'):
                A.inspect_output(result)

if __name__=='__main__':unittest.main()
