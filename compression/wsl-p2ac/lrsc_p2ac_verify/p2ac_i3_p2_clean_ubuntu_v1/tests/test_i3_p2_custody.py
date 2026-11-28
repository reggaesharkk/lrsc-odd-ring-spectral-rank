import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import i3_p2_custody as c

SRC='bike_hourly_275'

class CustodyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'root'
        self.root.mkdir(mode=0o700)

    def create_good(self, data=b'a,b\n1,2\n'):
        a=c.begin(self.root,SRC)
        c.write_offline_body(a,[data])
        return a

    def test_01_valid_complete(self):
        a=self.create_good()
        self.assertEqual(c.inspect_attempt(a)['status'],'COMPLETE')
        self.assertEqual(c.scan(self.root)['counts']['COMPLETE'],1)
    def test_02_exact_sha(self):
        a=self.create_good(b'\x00\x01\xff')
        r=json.loads((a/'success.json').read_text())
        self.assertEqual(r['body_sha256'],c._sha(b'\x00\x01\xff'))
    def test_03_multiple_attempts(self):
        self.create_good()
        self.create_good()
        self.assertEqual(c.scan(self.root)['counts']['COMPLETE'],2)
    def test_04_reject_overwrite_body(self):
        a=self.create_good()
        with self.assertRaises(c.CustodyError):
            c.write_offline_body(a,[b'bad'])
    def test_05_reject_duplicate_attempt_id(self):
        a=c.begin(self.root,SRC,attempt_id='a'*32)
        with self.assertRaises(FileExistsError):
            c.begin(self.root,SRC,attempt_id='a'*32)
        self.assertEqual(c.inspect_attempt(a)['status'],'ORPHAN')
    def test_06_unknown_source(self):
        with self.assertRaises(c.CustodyError):c.begin(self.root,'unknown')
    def test_07_invalid_root(self):
        with self.assertRaises(c.CustodyError):c.begin(self.root/'missing',SRC)
    def test_08_empty_body(self):
        a=c.begin(self.root,SRC)
        with self.assertRaises(c.CustodyError):c.write_offline_body(a,[b''])
        self.assertEqual(c.inspect_attempt(a)['status'],'ORPHAN')
    def test_09_cap_rejection(self):
        a=c.begin(self.root,SRC)
        old=c.MAX_BODY
        c.MAX_BODY=10
        try:
            with self.assertRaises(c.CustodyError):c.write_offline_body(a,[b'a'*11])
            self.assertEqual(c.inspect_attempt(a)['status'],'ORPHAN')
        finally:c.MAX_BODY=old
    def test_10_bad_type(self):
        a=c.begin(self.root,SRC)
        with self.assertRaises(c.CustodyError):c.write_offline_body(a,['not bytes'])
    def test_11_record_failure(self):
        a=c.begin(self.root,SRC)
        c.fail_offline(a,'TLS_FAILURE')
        self.assertEqual(c.inspect_attempt(a)['status'],'FAILED')
    def test_12_prebody_failure_is_journaled(self):
        r=c.attempt_injected(self.root,SRC,[],simulate_header_failure=True)
        self.assertEqual(r['status'],'FAILED')
        self.assertEqual(c.scan(self.root)['counts']['FAILED'],1)
    def test_13_rejected_body_is_journaled(self):
        r=c.attempt_injected(self.root,SRC,[b'a',3])
        self.assertEqual(r['status'],'FAILED')
    def test_14_valid_injection(self):
        r=c.attempt_injected(self.root,SRC,[b'a',b'b'])
        self.assertEqual(r['status'],'COMPLETE')
    def test_15_tamper_body(self):
        a=self.create_good()
        (a/'body.bin').write_bytes(b'CHANGED')
        self.assertEqual(c.inspect_attempt(a)['status'],'INVALID')
    def test_16_tamper_success_receipt(self):
        a=self.create_good()
        data=json.loads((a/'success.json').read_text());data['body_bytes']=999
        (a/'success.json').write_bytes(c._canonical(data))
        self.assertEqual(c.inspect_attempt(a)['status'],'INVALID')
    def test_17_tamper_start_receipt(self):
        a=self.create_good()
        d=json.loads((a/'start.json').read_text());d['source_id']='metro_traffic_492'
        (a/'start.json').write_bytes(c._canonical(d))
        self.assertEqual(c.inspect_attempt(a)['status'],'INVALID')
    def test_18_json_key_order_is_canonical(self):
        a=self.create_good()
        d=json.loads((a/'success.json').read_text())
        (a/'success.json').write_bytes(json.dumps(d,indent=2).encode())
        self.assertEqual(c.inspect_attempt(a)['status'],'INVALID')
    def test_19_conflicting_terminal(self):
        a=self.create_good()
        (a/'failure.json').write_bytes(b'{}')
        self.assertEqual(c.inspect_attempt(a)['status'],'INVALID')
    def test_20_unknown_entry(self):
        a=self.create_good()
        (a/'junk.txt').write_text('junk')
        self.assertEqual(c.inspect_attempt(a)['status'],'INVALID')
    def test_21_symlink_member(self):
        a=self.create_good()
        (a/'body.bin').unlink()
        try:
            (a/'body.bin').symlink_to(a/'start.json')
        except (OSError, NotImplementedError) as exc:
            self.skipTest('Native symlink unavailable: '+str(exc))
        self.assertEqual(c.inspect_attempt(a)['status'],'INVALID')
    def test_22_noncanonical_failure_code(self):
        a=c.begin(self.root,SRC)
        with self.assertRaises(c.CustodyError):c.fail_offline(a,'error: internal path')
    def test_23_missing_start(self):
        a=c.begin(self.root,SRC)
        (a/'start.json').unlink()
        self.assertEqual(c.inspect_attempt(a)['status'],'INVALID')
    def test_24_detect_interruption_after_start(self):
        a=c.begin(self.root,SRC)
        with self.assertRaises(c.SimulatedInterruption):
            c.write_offline_body(a,[b'ab'],interrupt_at='after_start')
        self.assertEqual(c.inspect_attempt(a)['status'],'ORPHAN')
    def test_25_detect_interruption_during_body(self):
        a=c.begin(self.root,SRC)
        with self.assertRaises(c.SimulatedInterruption):
            c.write_offline_body(a,[b'ab'],interrupt_at='during_body')
        self.assertEqual(c.inspect_attempt(a)['status'],'ORPHAN')
    def test_26_detect_interruption_after_body_fsync(self):
        a=c.begin(self.root,SRC)
        with self.assertRaises(c.SimulatedInterruption):
            c.write_offline_body(a,[b'ab'],interrupt_at='after_body_fsync')
        self.assertEqual(c.inspect_attempt(a)['status'],'ORPHAN')
    def test_27_detect_partial_success_receipt(self):
        a=c.begin(self.root,SRC)
        with self.assertRaises(c.SimulatedInterruption):
            c.write_offline_body(a,[b'ab'],interrupt_at='after_success_open')
        self.assertEqual(c.inspect_attempt(a)['status'],'INVALID')
    def test_28_subprocess_termination_after_start(self):
        script='import sys,os;sys.path.insert(0,sys.argv[2]);import i3_p2_custody as c;a=c.begin(sys.argv[1],"bike_hourly_275");os._exit(23)'
        p=subprocess.run([sys.executable,'-c',script,str(self.root),str(Path(c.__file__).parent)],capture_output=True)
        self.assertEqual(p.returncode,23, p.stderr.decode(errors='replace'))
        self.assertEqual(c.scan(self.root)['counts']['ORPHAN'],1)
    def test_29_subprocess_termination_after_body_fsync(self):
        script='import sys,os;sys.path.insert(0,sys.argv[2]);import i3_p2_custody as c;a=c.begin(sys.argv[1],"bike_hourly_275");\ntry:c.write_offline_body(a,[b"abc"],interrupt_at="after_body_fsync")\nexcept c.SimulatedInterruption:os._exit(24)'
        p=subprocess.run([sys.executable,'-c',script,str(self.root),str(Path(c.__file__).parent)],capture_output=True)
        self.assertEqual(p.returncode,24, p.stderr.decode(errors='replace'))
        self.assertEqual(c.scan(self.root)['counts']['ORPHAN'],1)
    def test_30_subprocess_termination_during_success(self):
        script='import sys,os;sys.path.insert(0,sys.argv[2]);import i3_p2_custody as c;a=c.begin(sys.argv[1],"bike_hourly_275");\ntry:c.write_offline_body(a,[b"abc"],interrupt_at="after_success_open")\nexcept c.SimulatedInterruption:os._exit(25)'
        p=subprocess.run([sys.executable,'-c',script,str(self.root),str(Path(c.__file__).parent)],capture_output=True)
        self.assertEqual(p.returncode,25, p.stderr.decode(errors='replace'))
        self.assertEqual(c.scan(self.root)['counts']['INVALID'],1)
    def test_31_no_network_api(self):
        self.assertFalse(hasattr(c,'acquire_live'))
    def test_32_no_auto_promote_orphan(self):
        a=c.begin(self.root,SRC)
        report=c.scan(self.root)
        self.assertEqual(report['counts']['ORPHAN'],1)
        self.assertFalse((a/'success.json').exists())
    def test_33_immutable_terminal_failure(self):
        a=c.begin(self.root,SRC)
        c.fail_offline(a,'HTTP_FAILURE')
        with self.assertRaises(c.CustodyError):c.fail_offline(a,'TLS_FAILURE')

if __name__=='__main__':unittest.main()
