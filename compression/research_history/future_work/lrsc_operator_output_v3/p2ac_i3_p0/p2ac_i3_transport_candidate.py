"""P2AC-I3 offline-review transport candidate, NOT an approved live acquisition tool.

No CLI route performs networking. acquire_live ALWAYS rejects. The candidate direct
TLS connection constructor is deliberately isolated for independent security
review, not invoked by any bundled test. The offline custody method accepts an
injected response-like object only; it never opens a socket.
"""
from __future__ import annotations
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import socket
import ssl
import tempfile
import uuid
from urllib.parse import urlsplit

SOURCE_URLS = {
    "appliance_energy_374": "https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip",
    "bike_hourly_275": "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip",
    "metro_traffic_492": "https://archive.ics.uci.edu/static/public/492/metro+interstate+traffic+volume.zip",
}
HOST = "archive.ics.uci.edu"
BODY_CAP = 50_000_000
CHUNK = 65536
HEADER_CAP = 16384
ALLOWED_MIME = frozenset({"application/zip", "application/x-zip-compressed", "application/octet-stream", "binary/octet-stream"})

class TransportRejected(ValueError):
    pass

def pinned_target(source_id: str) -> tuple[str, str]:
    if type(source_id) is not str or source_id not in SOURCE_URLS:
        raise TransportRejected("Unrecognized source")
    url = SOURCE_URLS[source_id]
    p = urlsplit(url)
    if p.scheme != "https" or p.hostname != HOST or p.netloc != HOST or p.port is not None or p.query or p.fragment or not p.path.startswith("/static/public/"):
        raise TransportRejected("Unapproved HTTPS authority or path")
    return HOST, p.path

def validate_headers(status, headers):
    if type(status) is not int or status != 200:
        raise TransportRejected("Expected exact HTTP 200 (redirects forbidden)")
    if type(headers) is not list or len(headers) > 64:
        raise TransportRejected("Invalid header list")
    h = {}
    total_bytes = 0
    for k, v in headers:
        if type(k) is not str or type(v) is not str:
            raise TransportRejected("Invalid header types")
        if any(ch in k + v for ch in "\r\n\x00"):
            raise TransportRejected("Header injection")
        name = k.lower()
        if not name.isascii() or not name or not all(c.isalnum() or c == '-' for c in name):
            raise TransportRejected("Invalid header name")
        total_bytes += len(k.encode("utf-8")) + len(v.encode("utf-8")) + 4
        if total_bytes > HEADER_CAP:
            raise TransportRejected("Header byte cap exceeded")
        if name in h:
            raise TransportRejected("Duplicate header: " + name)
        h[name] = v.strip()
    if 'location' in h or 'content-range' in h or 'refresh' in h:
        raise TransportRejected("Redirect/range header forbidden")
    if h.get('content-encoding', 'identity').lower() != 'identity':
        raise TransportRejected("Automatic content decompression forbidden")
    if 'content-type' in h and h['content-type'].split(';', 1)[0].strip().lower() not in ALLOWED_MIME:
        raise TransportRejected("Unrecognized content type")
    declared = h.get('content-length')
    if declared is not None:
        if not declared.isascii() or not declared.isdecimal() or not 0 < int(declared) <= BODY_CAP:
            raise TransportRejected("Bad declared content length")
    transfer = h.get('transfer-encoding')
    if transfer is not None and transfer.lower() != 'chunked':
        raise TransportRejected("Unsupported transfer encoding")
    if transfer is not None and declared is not None:
        raise TransportRejected("Ambiguous content framing")
    return {"content_length": int(declared) if declared is not None else None,
            "content_type": h.get('content-type'), "content_encoding": h.get('content-encoding'),
            "transfer_encoding": transfer}

def iter_chunks(reader, *, cap=BODY_CAP):
    n = 0
    while True:
        chunk = reader.read(min(CHUNK, cap-n+1))
        if type(chunk) is not bytes:
            raise TransportRejected("Non-bytes HTTP read")
        if not chunk:
            break
        if len(chunk) + n > cap:
            raise TransportRejected("HTTP response body too large")
        n += len(chunk)
        yield chunk
    if not n:
        raise TransportRejected("Empty response body")

def resolved_public_endpoint(host, *, resolver=socket.getaddrinfo):
    """Resolve once and pin numeric connect address. Not a live-use certification.

    Reject the entire DNS answer if any address isn't public; callers must
    connect only to the returned numeric IP with TLS SNI for the pinned host.
    """
    if host != HOST:
        raise TransportRejected("Host mismatch")
    answers = resolver(host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    if not answers:
        raise TransportRejected("No DNS answers")
    pinned = []
    for family, socktype, proto, canon, sockaddr in answers:
        if family not in (socket.AF_INET, socket.AF_INET6) or socktype != socket.SOCK_STREAM:
            raise TransportRejected("Unsupported address family")
        address = ipaddress.ip_address(sockaddr[0])
        if not address.is_global or address.version != (4 if family == socket.AF_INET else 6):
            raise TransportRejected("Non-public DNS response")
        pinned.append((family, str(address)))
    return pinned[0]

class DirectPinnedHTTPSConnection(http.client.HTTPSConnection):
    """Candidate direct TCP+TLS path; no proxies or second DNS resolution.

    NOT exposed by package CLI and NOT approved for prospective GET.
    Native connection behavior, certificate policies and failure custody still
    require independent review on supported Windows/Linux versions.
    """
    def __init__(self, hostname: str, ip_family: int, numeric_ip: str, timeout=30):
        if hostname != HOST or not ipaddress.ip_address(numeric_ip).is_global:
            raise TransportRejected("Invalid pinned connection target")
        self._ip_family = ip_family
        self._numeric_ip = numeric_ip
        context = ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH)
        context.check_hostname = True
        context.verify_mode = ssl.CERT_REQUIRED
        super().__init__(hostname, port=443, timeout=timeout, context=context)

    def connect(self):
        sock = socket.socket(self._ip_family, socket.SOCK_STREAM, socket.IPPROTO_TCP)
        try:
            sock.settimeout(self.timeout)
            if self._ip_family == socket.AF_INET6:
                sock.connect((self._numeric_ip, 443, 0, 0))
            else:
                sock.connect((self._numeric_ip, 443))
            self.sock = self._context.wrap_socket(sock, server_hostname=HOST)
        except BaseException:
            sock.close()
            raise

def _check_root_ancestors(root: Path):
    root = root.absolute()
    for path in (root, *root.parents):
        if path.is_symlink():
            raise TransportRejected("Symlink in evidence-root ancestors")
    if not root.is_dir():
        raise TransportRejected("Evidence root must preexist")
    if os.name == 'posix':
        st = root.stat()
        if st.st_mode & 0o022:
            raise TransportRejected("Evidence root is group/world-writable")
    return root

def _fsync_dir_if_supported(path: Path):
    # POSIX supports directory fsync on some filesystems; the result is recorded
    # as advisory only. Windows power-loss durability NOT certified.
    if os.name != 'posix':
        return False
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return True
    except OSError:
        return False

def capture_injected_only(source_id: str, response, root: Path, *, validate_archive):
    """Offline injected-response custody. Preserves incomplete staging for review.

    root must be pre-created in trusted storage; each call creates a uniquely
    named new attempt dir and writes an independently hashed receipt. It does
    not claim hardware-enforced immutability or crash-consistent publication.
    """
    host, path = pinned_target(source_id)
    root = _check_root_ancestors(Path(root))
    attempt_name = '.pending-i3-' + uuid.uuid4().hex
    attempt = root / attempt_name
    attempt.mkdir(mode=0o700, exist_ok=False)
    archive = attempt / 'archive.zip'
    status = 'FAILED'
    digest = hashlib.sha256()
    count = 0
    receipt = {"phase":"I3_OFFLINE_INJECTED_ONLY", "source_id":source_id,
               "url":SOURCE_URLS[source_id], "network_requests":0,
               "preregistration_frozen":False, "authorization":False}
    try:
        meta = validate_headers(response.status, response.getheaders())
        if getattr(response, 'url', SOURCE_URLS[source_id]) != SOURCE_URLS[source_id]:
            raise TransportRejected("Mock final URL mismatch")
        with archive.open('xb') as file:
            for piece in iter_chunks(response):
                file.write(piece)
                digest.update(piece)
                count += len(piece)
            file.flush()
            os.fsync(file.fileno())
        if meta['content_length'] is not None and count != meta['content_length']:
            raise TransportRejected("Declared and received byte counts differ")
        # The actual extraction is performed by frozen P2X/P2AC policy source,
        # not by any new ZIP extractor in this transport candidate.
        evidence = validate_archive(archive.read_bytes(), source_id)
        if type(evidence) is not dict or evidence.get('archive_sha256') != digest.hexdigest():
            raise TransportRejected("Archive validation or hash mismatch")
        if type(evidence.get('slots')) is not list or len(evidence['slots']) != 32:
            raise TransportRejected("Expected exact 32 fixed slots")
        status = 'OFFLINE_VALIDATED'
        receipt.update({"received_bytes":count, "archive_sha256":digest.hexdigest(),
                        "status":status,"headers":meta,
                        "csv_sha256":evidence.get('csv_sha256'),
                        "validator":"EXTERNAL_FROZEN_P2X_P2AC_REQUIRES_SEPARATE_AUDIT"})
    except Exception as err:
        receipt.update({"status":status,"error_type":type(err).__name__,"error":str(err)[:512]})
        raise
    finally:
        # Failure attempts are retained rather than silently deleted.
        with (attempt / 'receipt.json').open('x', encoding='utf-8') as file:
            json.dump(receipt,file,sort_keys=True,indent=2)
            file.write('\n')
            file.flush()
            os.fsync(file.fileno())
        _fsync_dir_if_supported(attempt)
        _fsync_dir_if_supported(root)
    return {"attempt_directory":str(attempt), **receipt}

def acquire_live(*args, **kwargs):
    raise PermissionError("P2AC-I3: LIVE NETWORK ACQUISITION IS NOT AUTHORIZED OR CONNECTED")

if __name__ == '__main__':
    raise SystemExit('This is a review-only library; no live acquisition CLI exists.')
