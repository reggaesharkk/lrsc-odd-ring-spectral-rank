"""P2AC-I3-P1: localhost-only TLS test fixture for the frozen I3-P0 candidate.

The test harness intercepts only 1.1.1.1:443 sockets constructed by I3-P0,
rerouting them to ephemeral 127.0.0.1 ports. Without this interception the
P1 harness refuses to construct a client. The production acquisition stub in
I3-P0 is untouched; the test CA is intentionally NOT trusted by the OS.
"""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import socket
import ssl
import threading
import time
from unittest.mock import patch

FIXTURES=Path(__file__).resolve().parent/'fixtures'
ZIP_BODY=b'PK\x03\x04LRSC-I3-P1-TEST-ONLY-FAKE-ARCHIVE-TRANSPORT-BYTES'

class LocalHandler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*args):
        return
    def do_GET(self):
        self.server.calls+=1
        if self.path != self.server.expected_path:
            self.send_error(404)
            return
        spec=self.server.scenario
        body=ZIP_BODY
        self.close_connection=True
        if spec=='redirect':
            self.send_response(302)
            self.send_header('Location','https://example.org/no')
            self.send_header('Content-Length','0')
            self.end_headers()
        elif spec=='location_200':
            self.send_response(200)
            self.send_header('Location','https://example.org/no')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        elif spec=='gzip':
            self.send_response(200)
            self.send_header('Content-Encoding','gzip')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        elif spec=='duplicate_length':
            self.send_response(200)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        elif spec=='te_cl':
            self.send_response(200)
            self.send_header('Transfer-Encoding','chunked')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        elif spec=='short_body':
            self.send_response(200)
            self.send_header('Content-Length',str(len(body)+20))
            self.end_headers();self.wfile.write(body)
        elif spec=='stall':
            self.send_response(200)
            self.send_header('Content-Length',str(len(body)+20))
            self.end_headers();self.wfile.write(body[:4]);self.wfile.flush()
            time.sleep(1.35)
        elif spec=='chunked':
            self.send_response(200)
            self.send_header('Transfer-Encoding','chunked')
            self.send_header('Content-Type','application/zip')
            self.end_headers()
            for part in (body[:8],body[8:]):
                self.wfile.write(f'{len(part):x}\r\n'.encode('ascii')+part+b'\r\n')
            self.wfile.write(b'0\r\n\r\n')
        elif spec=='no_optional_headers':
            self.send_response(200)
            self.end_headers();self.wfile.write(body)
        elif spec=='huge_body':
            body=body*3
            self.send_response(200)
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        elif spec=='empty':
            self.send_response(200)
            self.send_header('Content-Length','0')
            self.end_headers()
        elif spec=='bad_mime':
            self.send_response(200)
            self.send_header('Content-Type','text/html')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        else:
            self.send_response(200)
            self.send_header('Content-Type','application/zip')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)

@contextmanager
def local_tls_server(*,scenario='ok', certificate='good', expected_path):
    if scenario not in ('ok','redirect','location_200','gzip','duplicate_length','te_cl',
                        'short_body','stall','chunked','no_optional_headers',
                        'huge_body','empty','bad_mime'):
        raise ValueError('Unknown scenario')
    if certificate not in ('good','wrong','expired'):
        raise ValueError('Unknown certificate fixture')
    server=HTTPServer(('127.0.0.1',0), LocalHandler)
    server.calls=0
    server.scenario=scenario
    server.expected_path=expected_path
    server.sni=[]
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(certfile=str(FIXTURES/f'I3_P1_{certificate}_cert.pem'),
                        keyfile=str(FIXTURES/f'I3_P1_{certificate}_INSECURE_TEST_KEY.pem'))
    def record_sni(sock,hostname,ctx):
        server.sni.append(hostname)
    ctx.set_servername_callback(record_sni)
    server.socket=ctx.wrap_socket(server.socket,server_side=True)
    t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.01},daemon=True)
    t.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=2)

class SocketRedirect:
    def __init__(self,sock,local_port):
        self._sock=sock
        self._local_port=local_port
    def connect(self,address):
        if address != ('1.1.1.1',443):
            raise AssertionError(f'Public/network egress forbidden by P1 fixture: {address}')
        return self._sock.connect(('127.0.0.1',self._local_port))
    def __getattr__(self,attr):
        return getattr(self._sock,attr)

class TLSObserved:
    def __init__(self, data,headers,status):
        self.data=data;self.headers=headers;self.status=status
        self.sha256=hashlib.sha256(data).hexdigest()

def exercise_original_candidate(candidate,local_port,*,trusted=True,timeout=.3,cap=1024):
    """Use the actual I3-P0 DirectPinnedHTTPSConnection and header/body rules.

    The only socket it may create is redirected to a local HTTPS test server.
    Test-only CA injection does not change the OS or persisted trust stores.
    """
    if type(local_port) is not int or not 0 < local_port < 65536:
        raise ValueError('Invalid test port')
    real_socket=socket.socket
    real_default=ssl.create_default_context
    def socket_factory(*args,**kwargs):
        # Server-side accept() adopts an existing fd; never wrap those sockets.
        if 'fileno' in kwargs:
            return real_socket(*args,**kwargs)
        if args[:3] != (socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP):
            raise AssertionError('Unexpected test socket type')
        return SocketRedirect(real_socket(*args,**kwargs),local_port)
    def ctx_factory(*args,**kwargs):
        context=real_default(*args,**kwargs)
        if trusted:
            context.load_verify_locations(cafile=str(FIXTURES/'I3_P1_TEST_CA.pem'))
        return context
    host,path=candidate.pinned_target('appliance_energy_374')
    with patch.object(candidate.socket,'socket',side_effect=socket_factory), \
         patch.object(candidate.ssl,'create_default_context',side_effect=ctx_factory):
        conn=candidate.DirectPinnedHTTPSConnection(host,socket.AF_INET,'1.1.1.1',timeout=timeout)
        try:
            conn.request('GET',path,headers={
                'Accept':'application/octet-stream','Accept-Encoding':'identity',
                'Connection':'close','User-Agent':'LRSC-I3-P1-LOCAL-ONLY'})
            response=conn.getresponse()
            headers=response.getheaders()
            meta=candidate.validate_headers(response.status,headers)
            body=b''.join(candidate.iter_chunks(response,cap=cap))
            if meta['content_length'] is not None and meta['content_length']!=len(body):
                raise candidate.TransportRejected('Declared length vs received body mismatch')
            return TLSObserved(body,meta,response.status)
        finally:
            conn.close()
