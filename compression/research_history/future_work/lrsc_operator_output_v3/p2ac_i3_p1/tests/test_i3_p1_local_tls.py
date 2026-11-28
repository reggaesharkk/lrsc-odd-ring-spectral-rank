from __future__ import annotations
import importlib.util
from http.client import IncompleteRead
import os
from pathlib import Path
import ssl
import sys
import unittest

here=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(here))
from i3_p1_local_tls_fixture import local_tls_server, exercise_original_candidate, ZIP_BODY

p0_dir=Path(os.environ['LRSC_I3_P0_VERIFIED_DIR'])
spec=importlib.util.spec_from_file_location('p2ac_i3_transport_candidate',p0_dir/'p2ac_i3_transport_candidate.py')
candidate=importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)

class LoopbackTLSIntegrationTests(unittest.TestCase):
    def run_case(self,scenario='ok',certificate='good',**kw):
        _,path=candidate.pinned_target('appliance_energy_374')
        with local_tls_server(scenario=scenario,certificate=certificate,expected_path=path) as server:
            result=exercise_original_candidate(candidate,server.server_port,**kw)
            return result,server.calls,server.sni

    def test_01_verified_local_tls_get(self):
        r,c,sni=self.run_case()
        self.assertEqual(r.data,ZIP_BODY)
        self.assertEqual(r.status,200)
        self.assertEqual(c,1)
        self.assertEqual(sni,['archive.ics.uci.edu'])

    def test_02_valid_sha256_of_received_bytes(self):
        import hashlib
        r,_,_=self.run_case()
        self.assertEqual(r.sha256,hashlib.sha256(ZIP_BODY).hexdigest())

    def test_03_wrong_hostname_cert_fails(self):
        with self.assertRaises(ssl.SSLCertVerificationError):
            self.run_case(certificate='wrong')

    def test_04_expired_cert_fails(self):
        with self.assertRaises(ssl.SSLCertVerificationError):
            self.run_case(certificate='expired')

    def test_05_untrusted_ca_fails(self):
        with self.assertRaises(ssl.SSLCertVerificationError):
            self.run_case(trusted=False)

    def test_06_redirect_rejected_no_follow(self):
        _,path=candidate.pinned_target('appliance_energy_374')
        with local_tls_server(scenario='redirect',expected_path=path) as server:
            with self.assertRaises(candidate.TransportRejected):
                exercise_original_candidate(candidate,server.server_port)
            self.assertEqual(server.calls,1)

    def test_07_location_even_on_200_rejected(self):
        with self.assertRaises(candidate.TransportRejected):
            self.run_case('location_200')

    def test_08_content_encoding_gzip_rejected(self):
        with self.assertRaises(candidate.TransportRejected):
            self.run_case('gzip')

    def test_09_duplicate_length_rejected(self):
        with self.assertRaises(candidate.TransportRejected):
            self.run_case('duplicate_length')

    def test_10_te_cl_conflict_rejected(self):
        with self.assertRaises(candidate.TransportRejected):
            self.run_case('te_cl')

    def test_11_partial_body_rejected(self):
        with self.assertRaises((candidate.TransportRejected,IncompleteRead)) as ctx:
            self.run_case('short_body')
        self.assertIsNotNone(ctx.exception)

    def test_12_body_stall_times_out(self):
        _,path=candidate.pinned_target('appliance_energy_374')
        with local_tls_server(scenario='stall',expected_path=path) as server:
            with self.assertRaises((TimeoutError,OSError)):
                exercise_original_candidate(candidate,server.server_port,timeout=.55)
            self.assertEqual(server.calls,1)
            self.assertEqual(server.sni,['archive.ics.uci.edu'])

    def test_13_chunked_body_accepted(self):
        r,_,_=self.run_case('chunked')
        self.assertEqual(r.data,ZIP_BODY)

    def test_14_missing_optional_headers_accepted(self):
        r,_,_=self.run_case('no_optional_headers')
        self.assertEqual(r.data,ZIP_BODY)

    def test_15_body_cap_enforced(self):
        with self.assertRaises(candidate.TransportRejected):
            self.run_case('huge_body',cap=75)

    def test_16_empty_body_rejected(self):
        with self.assertRaises(candidate.TransportRejected):
            self.run_case('empty')

    def test_17_wrong_mime_rejected(self):
        with self.assertRaises(candidate.TransportRejected):
            self.run_case('bad_mime')

    def test_18_proxy_env_ignored_by_direct_socket(self):
        prior=os.environ.get('HTTPS_PROXY')
        os.environ['HTTPS_PROXY']='http://127.0.0.1:1'
        try:
            r,_,_=self.run_case()
            self.assertEqual(r.data,ZIP_BODY)
        finally:
            if prior is None:os.environ.pop('HTTPS_PROXY',None)
            else:os.environ['HTTPS_PROXY']=prior

    def test_19_original_acquire_live_stays_disabled(self):
        with self.assertRaises(PermissionError):
            candidate.acquire_live()

    def test_20_reject_private_numeric_target(self):
        import socket
        with self.assertRaises(candidate.TransportRejected):
            candidate.DirectPinnedHTTPSConnection(candidate.HOST,socket.AF_INET,'127.0.0.1')

    def test_21_reject_unknown_source(self):
        with self.assertRaises(candidate.TransportRejected):
            candidate.pinned_target('unlisted_source')

    def test_22_test_socket_rejects_unexpected_egress(self):
        import socket
        from i3_p1_local_tls_fixture import SocketRedirect
        x=SocketRedirect(socket.socket(),1234)
        try:
            with self.assertRaises(AssertionError):x.connect(('8.8.8.8',443))
        finally:x.close()

if __name__=='__main__':unittest.main()
