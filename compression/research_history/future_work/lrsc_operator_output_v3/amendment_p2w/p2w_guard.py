"""LRSC V3-P2W: offline diagnostics and *simulated* GET contract.

This module has no socket/HTTP operations or data-source file IO.
It does not authorize GET. An eventual acquisition implementation must be
independently reviewed, version-locked, and approved before its first request.
"""
from __future__ import annotations

import hashlib
import io
import re
import zipfile
from urllib.parse import urlsplit

SOURCES = {
    'appliance_energy_374': ('https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip', 'energydata_complete.csv'),
    'bike_hourly_275': ('https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip', 'hour.csv'),
    'metro_traffic_492': ('https://archive.ics.uci.edu/static/public/492/metro+interstate+traffic+volume.zip', 'Metro_Interstate_Traffic_Volume.csv.gz'),
}
MAX_BODY = 64 * 1024 * 1024
MAX_ARCHIVE_TOTAL = 256 * 1024 * 1024
MAX_MEMBER = 128 * 1024 * 1024
MAX_ENTRIES = 128
MAX_RATIO = 2000
MAX_HEADER = 16384
ACCEPTED_MIME = {'application/zip', 'application/x-zip-compressed', 'application/octet-stream', 'binary/octet-stream'}


def validate_url(source_id: str, actual_url: str) -> None:
    if source_id not in SOURCES or actual_url != SOURCES[source_id][0]:
        raise ValueError('Unexpected source or final URL: redirects are not authorized')
    p = urlsplit(actual_url)
    if p.scheme != 'https' or p.netloc != 'archive.ics.uci.edu' or p.query or p.fragment:
        raise ValueError('Expected exact original HTTPS UCI URL')


def parse_head(raw: bytes) -> dict:
    """Strictly parse one final HEAD response. Missing content metadata remains INDETERMINATE."""
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_HEADER:
        raise ValueError('Empty, oversized or nonbinary HEAD transcript')
    try:
        lines = raw.decode('ascii').splitlines()
    except UnicodeDecodeError as e:
        raise ValueError('Non-ASCII HTTP header') from e
    if not lines or not re.fullmatch(r'HTTP/1\.[01] 200(?: .*)?', lines[0]):
        raise ValueError('Not a single HTTP/1.x 200 HEAD response')
    headers = {}
    for line in lines[1:]:
        if not line: continue
        if line.startswith((' ', '\t')): raise ValueError('Obsolete header folding')
        if line.startswith('HTTP/'): raise ValueError('Multiple response status lines')
        m = re.fullmatch(r'([!#$%&\x27*+.^_`|~0-9A-Za-z-]+):[ \t]*(.*)', line)
        if not m: raise ValueError('Malformed header line')
        key = m.group(1).lower()
        if key in headers: raise ValueError('Duplicate HTTP header: '+key)
        headers[key] = m.group(2).strip()
    ctype = headers.get('content-type')
    length = headers.get('content-length')
    if length is not None and (not length.isascii() or not length.isdecimal()):
        raise ValueError('Malformed Content-Length')
    if length is not None and (int(length) <= 0 or int(length) > MAX_BODY):
        raise ValueError('HEAD declared length beyond approved cap')
    if ctype is not None and ctype.lower().split(';')[0].strip() not in ACCEPTED_MIME:
        raise ValueError('HEAD declared unacceptable MIME')
    if headers.get('content-encoding','identity').lower() not in ('identity',''):
        raise ValueError('Unexpected HTTP content encoding')
    if ctype is None or length is None:
        decision = 'INDETERMINATE_METADATA_MISSING'
    else:
        decision = 'HEAD_METADATA_PLAUSIBLE_NOT_ARCHIVE_VERIFIED'
    return {'http_status': 200, 'content_type': ctype, 'content_length': int(length) if length is not None else None,
            'head_decision': decision, 'body_read': False}


def _safe_header_pairs(headers):
    out={}
    for key,value in headers:
        if not isinstance(key,str) or not isinstance(value,str) or '\r' in value or '\n' in value:
            raise ValueError('Invalid header')
        name=key.lower()
        if name in out: raise ValueError('Duplicate header: '+name)
        out[name]=value.strip()
    if sum(len(k)+len(v) for k,v in out.items())>MAX_HEADER:
        raise ValueError('Excessive header bytes')
    return out


def simulated_bounded_get(source_id, *, actual_url, status, response_headers, body_chunks):
    """Pure injected-byte validation only; no transport, no file writes, no observations.

    Intended policy: absent Content-Type/Length may be tolerated *only after*
    independently reviewed, explicitly authorized GET, if full ZIP content and
    CRC validation pass. P2W does not perform or authorize that GET.
    """
    validate_url(source_id,actual_url)
    if type(status) is not int or status != 200:
        raise ValueError('GET HTTP status must be 200')
    headers = _safe_header_pairs(response_headers)
    if headers.get('content-encoding','identity').lower() not in ('identity',''):
        raise ValueError('Content-Encoding must be identity')
    mime=headers.get('content-type')
    if mime is not None and mime.lower().split(';')[0].strip() not in ACCEPTED_MIME:
        raise ValueError('Unexpected declared MIME')
    declared=headers.get('content-length')
    if declared is not None:
        if not declared.isascii() or not declared.isdecimal() or not 0<int(declared)<=MAX_BODY:
            raise ValueError('Bad declared body size')
        declared=int(declared)
    h=hashlib.sha256();body=bytearray()
    for chunk in body_chunks:
        if not isinstance(chunk,bytes) or not chunk:
            raise ValueError('Malformed response-body chunk')
        if len(body)+len(chunk)>MAX_BODY:
            raise ValueError('Unbounded response body')
        h.update(chunk);body.extend(chunk)
    if not body or declared is not None and len(body)!=declared:
        raise ValueError('Missing or truncated response body')
    # A ZIP signature alone is insufficient: require safe complete CRC-checked structure.
    if not body.startswith(b'PK\x03\x04'):
        raise ValueError('Response does not begin with ZIP local header')
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            infos=z.infolist()
            if not infos or len(infos)>MAX_ENTRIES: raise ValueError('Bad ZIP entries')
            seen=set();total=0
            for ent in infos:
                name=ent.filename
                if (not name or name.startswith(('/', '\\')) or '\\' in name or ':' in name
                    or '..' in name.split('/') or name in seen):
                    raise ValueError('Unsafe or duplicate ZIP member path')
                seen.add(name)
                if ent.flag_bits & 1: raise ValueError('Encrypted ZIP member')
                if (ent.external_attr >> 16)&0o170000 == 0o120000:
                    raise ValueError('ZIP symbolic link')
                total+=ent.file_size
                if total>MAX_ARCHIVE_TOTAL or ent.file_size>MAX_MEMBER:
                    raise ValueError('ZIP decompression cap exceeded')
                if ent.file_size>0 and ent.compress_size==0:
                    raise ValueError('Bad ZIP compressed size')
                if ent.compress_size and ent.file_size/ent.compress_size>MAX_RATIO:
                    raise ValueError('ZIP decompression ratio cap exceeded')
            member=SOURCES[source_id][1]
            if member not in seen or z.getinfo(member).is_dir():
                raise ValueError('Exact required ZIP member missing')
            # CRC verification is a rehearsal ONLY on injected synthetic bytes.
            if z.testzip() is not None:
                raise ValueError('ZIP CRC mismatch')
    except (zipfile.BadZipFile, EOFError, RuntimeError) as e:
        raise ValueError('Invalid or corrupt ZIP archive') from e
    return {'status': 'SIMULATED_ARCHIVE_VERIFIED_NOT_ACQUIRED', 'source':source_id,
            'bytes':len(body), 'raw_sha256':h.hexdigest(), 'expected_member':member,
            'content_type_present':mime is not None, 'content_length_present':declared is not None,
            'network_requests':0}
