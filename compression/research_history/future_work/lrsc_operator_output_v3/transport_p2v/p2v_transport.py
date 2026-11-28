"""P2V low-level read-once provenance and metadata checks; no network entry point.

The only HTTP library usage is in optional, separately invoked HEAD implementation;
NO GET, POST, or response-body reads are provided. Offline P2V stage never calls it.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from urllib.error import HTTPError, URLError
from collections.abc import Mapping
from typing import Iterable
import json
import os

UCI_ORIGIN = 'archive.ics.uci.edu'
MAX_HEADERS_BYTES = 16384
MAX_DOWNLOAD = 67108864


def validate_url(expected: str, actual: str):
    """Require an exact immutable endpoint URL, no silent redirect or query."""
    if not isinstance(expected,str) or not isinstance(actual,str) or actual != expected:
        raise ValueError('Unapproved response URL / redirect')
    if any(ord(c)<33 or ord(c)>126 for c in actual):
        raise ValueError('URL contains control/non-ASCII characters')
    p=urlsplit(actual)
    if (p.scheme != 'https' or p.hostname!=UCI_ORIGIN or p.port is not None
        or p.username or p.password or p.query or p.fragment
        or not p.path.startswith('/static/public/') or not p.path.endswith('.zip')):
        raise ValueError('Unexpected HTTPS endpoint shape')
    return True


def checked_metadata(expected: str, *, actual_url: str, status: int, headers: Mapping,
                     request_method: str='HEAD') -> dict:
    validate_url(expected,actual_url)
    if request_method != 'HEAD': raise ValueError('Only HEAD accepted by metadata gate')
    if type(status) is not int or status != 200: raise ValueError('Non-200 metadata response')
    hdr={}
    for k,v in headers.items():
        if not isinstance(k,str) or not isinstance(v,str) or not k.isascii() or '\n' in v or '\r' in v:
            raise ValueError('Untrusted HTTP header')
        name=k.lower()
        if name in hdr: raise ValueError('Duplicate header names')
        hdr[name]=v.strip()
    if sum(len(k)+len(v) for k,v in hdr.items())>MAX_HEADERS_BYTES:
        raise ValueError('Oversize HTTP headers')
    ctype=hdr.get('content-type','').lower().split(';',1)[0].strip()
    # Some official endpoints use octet-stream. Refuse HTML content.
    if ctype not in ('application/zip','application/x-zip-compressed',
                     'application/octet-stream','binary/octet-stream'):
        raise ValueError('Not declared archive content-type')
    length=hdr.get('content-length')
    if length is not None:
        if not length.isdigit(): raise ValueError('Invalid Content-Length')
        declared=int(length)
        if not 0<declared<=MAX_DOWNLOAD:raise ValueError('Body exceeds archive cap')
    else: declared=None
    if hdr.get('content-encoding','identity').lower() not in ('identity',''):
        raise ValueError('Encoded HTTP response body not approved')
    return {'status':200,'request_method':'HEAD','url':expected,
            'declared_length':declared,'content_type':ctype,
            'etag':hdr.get('etag'), 'last_modified':hdr.get('last-modified'),
            'body_read':False,'archive_sha256':None}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def head_metadata_once(url: str, *, opener=None, timeout=12.0) -> dict:
    """Explicit opt-in HEAD only. Never reads response body or follows redirects."""
    validate_url(url,url)
    client=opener if opener is not None else build_opener(NoRedirect(),HTTPSHandler())
    request=Request(url,method='HEAD',headers={'Accept':'application/zip, application/octet-stream',
                                                'Accept-Encoding':'identity','User-Agent':'LRSC-P2V-HEAD-metadata-only/1'})
    with client.open(request,timeout=timeout) as response:
        # No response.read() or response.iter_content()
        return checked_metadata(url,actual_url=response.geturl(),status=response.status,
                                headers=dict(response.headers.items()))


def ingest_blob_once(chunks: Iterable[bytes], *, expected_length=None, cap=MAX_DOWNLOAD):
    """Offline injection fixture for a future authorized acquisition transport.

    This is not a downloader. Consumes supplied byte chunks exactly once.
    """
    if type(cap) is not int or cap<1:raise ValueError('Invalid cap')
    if expected_length is not None and (type(expected_length) is not int or not 0<expected_length<=cap):
        raise ValueError('Untrusted declared length')
    h=sha256();buf=bytearray()
    for chunk in chunks:
        if not isinstance(chunk,bytes) or not chunk:raise ValueError('Nonbytes/empty response chunk')
        if len(buf)+len(chunk)>cap:raise ValueError('Body cap exceeded')
        h.update(chunk);buf.extend(chunk)
    if not buf or expected_length is not None and len(buf)!=expected_length:
        raise ValueError('Empty/truncated body')
    return bytes(buf),h.hexdigest()


def atomic_seal(dest: Path, raw: bytes):
    """Exclusive new-file creation, never modifies earlier raw snapshots."""
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_DOWNLOAD:raise ValueError('Bad raw bytes')
    dest=Path(dest)
    fd=os.open(str(dest),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return {'sha256':sha256(raw).hexdigest(),'length':len(raw),'path':str(dest)}
