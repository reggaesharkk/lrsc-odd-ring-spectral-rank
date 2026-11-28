"""P2T synthetic-only evaluator checks. No network, external data or holdouts."""
import csv, gzip, io, math, struct, unittest, zipfile, zlib
from types import SimpleNamespace
import numpy as np
from p2t_eval_core import Source, evaluate_archives, METHODS

N=99

def archive(rows, malformed=False):
    b=io.StringIO(newline='');w=csv.writer(b,lineterminator='\n');w.writerow(['cnt'])
    for i in range(rows): w.writerow(['NA' if malformed and i==11 else str(i+1)])
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:z.writestr('hour.csv',b.getvalue().encode())
    return out.getvalue()

class Encoder:
    decoder=None

def pack(y):
    payload=struct.pack('<99d',*y)
    return b'FAK1'+payload+struct.pack('<I',zlib.crc32(b'FAK1'+payload)&0xffffffff)

def decode(b):
    b=bytes(b)
    if len(b)!=4+99*8+4 or b[:4]!=b'FAK1' or (zlib.crc32(b[:-4])&0xffffffff)!=struct.unpack('<I',b[-4:])[0]:
        raise ValueError('bad CRC or length')
    return struct.unpack('<99d',b[4:-4])

def choose(y, encoder):
    s={m:SimpleNamespace(blob=pack(y),label=m,error=0.0,fallback=False) for m in METHODS}
    return s,{m:True for m in METHODS},0

def metric(a,b):
    return 0.0 if all(x==y for x,y in zip(a,b)) else 1.0

def extract(archive,filename,member):
    with zipfile.ZipFile(io.BytesIO(archive)) as z:return z.read(member)

def read(csv_bytes,column):
    r=csv.DictReader(io.StringIO(csv_bytes.decode()));return [float(x[column]) if x[column]!='NA' else None for x in r]

def slots(v,count):
    if len(v)<99*count: raise ValueError('truncated')
    return [SimpleNamespace(index=i,start_row=i*99,
                readings=v[i*99:(i+1)*99],
                invalid_count=sum(x is None for x in v[i*99:(i+1)*99])) for i in range(count)]

def make(r):
    return np.asarray(r,dtype=np.float64)

def go(sources, **kw):
    return evaluate_archives(sources,Encoder=Encoder,portable_decode=decode,
        choose=choose,comparator_decode=decode,stable_error=metric,
        extract_csv_bytes=extract,read_column=read,fixed_slots=slots,
        make_target=make,slots_per_source=2,**kw)

class TestP2T(unittest.TestCase):
    def setUp(self):self.good=Source('toy','hour.csv','cnt','synthetic.zip',archive(198))
    def test_two_slots_seven_methods(self):
        report,rows,slots_,blobs=go((self.good,))
        self.assertEqual((report['source_slots'],len(rows),len(blobs)),(2,14,14))
        self.assertEqual(report['corruption_rejections'],14)
        self.assertEqual(report['excluded_slots'],0)
    def test_invalid_fixed_slot_not_replaced(self):
        bad=Source('toy','hour.csv','cnt','synthetic.zip',archive(198,True))
        report,rows,slots_,blobs=go((bad,))
        self.assertEqual((report['source_slots'],report['valid_slots'],report['excluded_slots']), (2,1,1))
        self.assertEqual(slots_[0]['status'],'EXCLUDED_MISSING_OR_INVALID')
        self.assertEqual(slots_[1]['index'],1)
        self.assertEqual(len(rows),7)
    def test_short_source_fails(self):
        bad=Source('toy','hour.csv','cnt','synthetic.zip',archive(197))
        with self.assertRaises(ValueError):go((bad,))
    def test_duplicate_source_rejected(self):
        with self.assertRaises(ValueError):go((self.good,self.good))
    def test_not_bytes_rejected(self):
        s=Source('toy','hour.csv','cnt','synthetic.zip',bytearray(archive(198)))
        with self.assertRaises(ValueError):go((s,))
    def test_missing_method_rejected(self):
        with self.assertRaises(ValueError):go((self.good,),methods=('p2m_frozen',))
    def test_zero_sources_rejected(self):
        with self.assertRaises(ValueError):go(())
    def test_absolute_slot_indices_not_reassigned(self):
        report,rows,slot_rows,_=go((self.good,))
        self.assertEqual([r['start_row'] for r in slot_rows],[0,99])
        self.assertEqual(sorted(set(r['start_row'] for r in rows)),[0,99])
    def test_report_paired_accounting(self):
        report,_,_,_=go((self.good,))
        self.assertEqual(report['paired_saving_bytes'],0)
        self.assertEqual(report['source_summaries']['toy']['ties'],2)
    def test_no_mutation_of_archive_bytes(self):
        before=self.good.archive_bytes
        go((self.good,))
        self.assertEqual(before,self.good.archive_bytes)

if __name__=='__main__':unittest.main()
