"""Actual localhost TLS -> P2 create-only custody integration tests."""
from __future__ import annotations
import hashlib
from pathlib import Path
import tempfile
import unittest


def make_suite(p0, p1, p2, Bridge):
    class IntegratedBufferedLocalTLS(unittest.TestCase):
        def setUp(self):
            self.tmp = tempfile.TemporaryDirectory(prefix='i3_p3_local_')
            self.addCleanup(self.tmp.cleanup)
            self.root = Path(self.tmp.name) / 'trusted_test_root'
            self.root.mkdir(mode=0o700)
            self.bridge = Bridge(p0, p1, p2)

        def call(self, **kw):
            r = self.bridge.attempt(self.root, **kw)
            record = p2.inspect_attempt(r['attempt'])
            self.assertEqual(record['status'], r['status'])
            return r

        def test_01_valid_tls_to_custody_exact_sha(self):
            r = self.call()
            self.assertEqual(r['sha256'], hashlib.sha256(p1.ZIP_BODY).hexdigest())
            self.assertEqual((r['attempt'] / 'body.bin').read_bytes(), p1.ZIP_BODY)
            self.assertEqual(r['server_calls'], 1)
            self.assertEqual(r['sni'], [p0.HOST])

        def test_02_chunked_to_custody(self):
            self.assertEqual(self.call(scenario='chunked')['status'], 'COMPLETE')

        def test_03_optional_headers_absent(self):
            self.assertEqual(self.call(scenario='no_optional_headers')['status'], 'COMPLETE')

        def test_04_wrong_host_cert_rejected_and_logged(self):
            self.assertEqual(self.call(certificate='wrong')['status'], 'FAILED')

        def test_05_expired_cert_rejected_and_logged(self):
            self.assertEqual(self.call(certificate='expired')['status'], 'FAILED')

        def test_06_untrusted_ca_rejected_and_logged(self):
            self.assertEqual(self.call(trusted=False)['status'], 'FAILED')

        def test_07_redirect_not_followed_and_logged(self):
            self.assertEqual(self.call(scenario='redirect')['status'], 'FAILED')

        def test_08_redirect_location_on_200(self):
            self.assertEqual(self.call(scenario='location_200')['status'], 'FAILED')

        def test_09_gzip_content_encoding_rejected(self):
            self.assertEqual(self.call(scenario='gzip')['status'], 'FAILED')

        def test_10_duplicate_length_rejected(self):
            self.assertEqual(self.call(scenario='duplicate_length')['status'], 'FAILED')

        def test_11_te_cl_conflict_rejected(self):
            self.assertEqual(self.call(scenario='te_cl')['status'], 'FAILED')

        def test_12_short_response_not_custodied_as_success(self):
            self.assertEqual(self.call(scenario='short_body')['status'], 'FAILED')

        def test_13_timeout_not_custodied_as_success(self):
            self.assertEqual(self.call(scenario='stall', timeout=.35)['status'], 'FAILED')

        def test_14_body_cap_enforced_before_success(self):
            self.assertEqual(self.call(scenario='huge_body', cap=75)['status'], 'FAILED')

        def test_15_empty_response_not_success(self):
            self.assertEqual(self.call(scenario='empty')['status'], 'FAILED')

        def test_16_bad_mime_not_success(self):
            self.assertEqual(self.call(scenario='bad_mime')['status'], 'FAILED')

        def test_17_interruption_before_connect_orphan(self):
            with self.assertRaises(p2.SimulatedInterruption):
                self.bridge.attempt(self.root, interrupt='before_connect')
            self.assertEqual(p2.scan(self.root)['counts']['ORPHAN'], 1)

        def test_18_interruption_after_buffered_transport_orphan(self):
            with self.assertRaises(p2.SimulatedInterruption):
                self.bridge.attempt(self.root, interrupt='after_transport')
            self.assertEqual(p2.scan(self.root)['counts']['ORPHAN'], 1)

        def test_19_tampered_success_byte_fails_closed(self):
            r = self.call()
            (r['attempt']/'body.bin').write_bytes(b'EVIL'+p1.ZIP_BODY)
            self.assertEqual(p2.inspect_attempt(r['attempt'])['status'], 'INVALID')

        def test_20_tampered_failure_receipt_fails_closed(self):
            r = self.call(scenario='redirect')
            (r['attempt']/'failure.json').write_bytes(b'{"changed": true}\n')
            self.assertEqual(p2.inspect_attempt(r['attempt'])['status'], 'INVALID')

        def test_21_mixed_attempts_scanned_separately(self):
            self.call()
            self.call(scenario='redirect')
            with self.assertRaises(p2.SimulatedInterruption):
                self.bridge.attempt(self.root, interrupt='before_connect')
            self.assertEqual(p2.scan(self.root)['counts'],
                             {'COMPLETE':1,'FAILED':1,'ORPHAN':1,'INVALID':0})

        def test_22_original_public_acquire_stays_off(self):
            with self.assertRaises(PermissionError):
                p0.acquire_live()
            self.assertEqual(p2.scan(self.root)['records'], [])

        def test_23_fake_zip_has_no_scientific_validation(self):
            # Explicitly establish this is NOT a valid ZIP and isn't parsed by P2X.
            from zipfile import BadZipFile, ZipFile
            import io
            with self.assertRaises(BadZipFile):
                with ZipFile(io.BytesIO(p1.ZIP_BODY)) as z:
                    z.namelist()

    return unittest.defaultTestLoader.loadTestsFromTestCase(IntegratedBufferedLocalTLS)
