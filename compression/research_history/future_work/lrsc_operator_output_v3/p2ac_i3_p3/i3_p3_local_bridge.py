"""I3-P3 BUFFERED LOOPBACK transport->custody bridge. NOT a downloader.

This module has no public-network entrypoint. The P1 helper reroutes P0's
candidate socket to 127.0.0.1 and injects a disposable test CA. The fake
'PK' body is NOT a valid archive and is NOT accepted as scientific data.
P2's custody source remains unchanged.
"""
from __future__ import annotations
import hashlib

SOURCE = 'appliance_energy_374'

class BufferOnlyLoopbackBridge:
    def __init__(self, p0, fixture, p2):
        self.p0, self.fixture, self.p2 = p0, fixture, p2

    def attempt(self, root, *, scenario='ok', certificate='good', trusted=True,
                cap=1024, timeout=.55, interrupt=None):
        # Journal intent BEFORE any (loopback-only) HTTPS handshake.
        attempt = self.p2.begin(root, SOURCE)
        try:
            if interrupt == 'before_connect':
                raise self.p2.SimulatedInterruption('I3-P3 preconnect')
            _, path = self.p0.pinned_target(SOURCE)
            with self.fixture.local_tls_server(
                    scenario=scenario, certificate=certificate, expected_path=path) as server:
                result = self.fixture.exercise_original_candidate(
                    self.p0, server.server_port, trusted=trusted, cap=cap,
                    timeout=timeout)
                calls = server.calls
                sni = list(server.sni)
            # Deliberately BUFFERED. This does not stream body bytes to custody
            # during a remote read or record complete network event metadata.
            if interrupt == 'after_transport':
                raise self.p2.SimulatedInterruption('I3-P3 after transport')
            receipt = self.p2.write_offline_body(attempt, [result.data])
            if receipt['body_sha256'] != hashlib.sha256(result.data).hexdigest():
                raise AssertionError('Custody digest disagrees with local TLS bytes')
            return {'status': 'COMPLETE', 'attempt': attempt, 'sha256': receipt['body_sha256'],
                    'received_bytes': len(result.data), 'sni': sni, 'server_calls': calls}
        except self.p2.SimulatedInterruption:
            # ORPHAN is deliberate; never auto-promote to success or failure.
            raise
        except (Exception,) as exc:
            # Test-only controlled failure code. Records that the local
            # handshake/HTTP reader failed; not a complete network log.
            self.p2.fail_offline(attempt, 'LOCAL_TRANSPORT_REJECTED')
            return {'status': 'FAILED', 'attempt': attempt,
                    'error_type': type(exc).__name__}
