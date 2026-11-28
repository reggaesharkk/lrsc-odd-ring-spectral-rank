"""P2AC-I1-R1 regression checks for authentic nested P2Q lock paths."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from p2ac_stage import validate_p2q_source_lock

class P2QSourceLockTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='p2ac-q-lock-')
        self.root=Path(self.temp.name)
        self.names=['README.md','P2Q_PROTOCOL.md','RUN_P2Q.ps1',
            'p2q/__init__.py','p2q/decoder.py','p2q/encoder.py',
            'p2q/experiment.py','p2q/run_p2q.py','p2q/zstd_backend.py',
            'tests/test_p2q.py']
        self.lock={}
        for name in self.names:
            f=self.root.joinpath(*name.split('/'))
            f.parent.mkdir(parents=True,exist_ok=True)
            content=('original locked '+name).encode()
            f.write_bytes(content)
            self.lock[name]=hashlib.sha256(content).hexdigest()
    def tearDown(self): self.temp.cleanup()
    def test_01_authentic_nested_format_passes(self):
        self.assertEqual(validate_p2q_source_lock(self.lock,self.root),10)
    def test_02_locked_hash_tamper_rejected(self):
        (self.root/'p2q/decoder.py').write_bytes(b'tamper')
        with self.assertRaisesRegex(ValueError,'Frozen source drift'):
            validate_p2q_source_lock(self.lock,self.root)
    def test_03_parent_directory_traversal_rejected(self):
        bad=dict(self.lock); bad['../escaped.py']=bad.pop('p2q/decoder.py')
        with self.assertRaisesRegex(ValueError,'format invalid'):
            validate_p2q_source_lock(bad,self.root)
    def test_04_absolute_path_rejected(self):
        bad=dict(self.lock); bad['/tmp/escaped.py']=bad.pop('p2q/decoder.py')
        with self.assertRaisesRegex(ValueError,'format invalid'):
            validate_p2q_source_lock(bad,self.root)
    def test_05_backslash_rejected(self):
        bad=dict(self.lock); bad[r'p2q\decoder.py']=bad.pop('p2q/decoder.py')
        with self.assertRaisesRegex(ValueError,'format invalid'):
            validate_p2q_source_lock(bad,self.root)
    def test_06_wrong_count_rejected(self):
        bad=dict(self.lock); bad.pop('README.md')
        with self.assertRaisesRegex(ValueError,'format invalid'):
            validate_p2q_source_lock(bad,self.root)
    def test_07_non_hex_digest_rejected(self):
        bad=dict(self.lock); bad['README.md']='not_sha256'
        with self.assertRaisesRegex(ValueError,'format invalid'):
            validate_p2q_source_lock(bad,self.root)

if __name__=='__main__':unittest.main()
