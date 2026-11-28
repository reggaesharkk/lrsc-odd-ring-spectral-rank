"""P2U read-once acquisition contract primitives — OFFLINE ONLY.

NO urllib, requests, network, or executable acquisition entry point exists here.
A later separately reviewed and authorized transport may pass a complete stream
and finalized URL to these functions. This module must not touch prospective
measurements during P2U staging.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
import io
import json
import os
import re
import zipfile

EXPECTED_URLS=(
    'https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip',
    'https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip',
    'https://archive.ics.uci.edu/static/public/492/metro+interstate+traffic+volume.zip',
)
EXPECTED_DOIS=('10.24432/C5VC8G','10.24432/C5W894','10.24432/C5X60B')
REQUIRED = (
    ("appliance_energy_374", 374, "energydata_complete.csv", "Appliances", False),
    ("bike_hourly_275", 275, "hour.csv", "cnt", False),
    ("metro_traffic_492", 492, "Metro_Interstate_Traffic_Volume.csv.gz", "traffic_volume", True),
)


def validate_plan(plan):
    if plan.get('status')!='OFFLINE_REVIEW_ONLY_NO_HTTP_REQUESTS':
        raise ValueError('Not an offline review plan')
    sources=plan.get('sources')
    if not isinstance(sources,list) or len(sources)!=3:
        raise ValueError('Expected precisely three sources')
    if (plan.get('samples_per_slot'),plan.get('stride'),plan.get('source_slots_each'))!=(99,99,32):
        raise ValueError('Changed window allocation')
    if plan.get('start_indices') != [i*99 for i in range(32)]:
        raise ValueError('Changed fixed slot indices')
    if plan.get('relative_l2_tolerance')!=0.001:
        raise ValueError('Changed tolerance')
    limits=plan.get('archive_security_limits',{})
    for key in ('max_download_bytes','max_uncompressed_total_bytes','max_member_bytes',
                'max_archive_entries','max_compression_ratio'):
        if type(limits.get(key)) is not int or limits[key]<=0:raise ValueError('Unsafe limit '+key)
    for key in ('require_https','require_exact_member_match','reject_duplicate_members',
                'reject_traversal_or_absolute_members','reject_encrypted_members'):
        if limits.get(key) is not True:raise ValueError('Missing security requirement '+key)
    if limits.get('allow_external_redirects') is not False:
        raise ValueError('Redirects not fixed')
    for i,(src, (sid,did,member,column,gzip)) in enumerate(zip(sources,REQUIRED)):
        if (src.get('id'),src.get('uci_id'),src.get('zip_member'),
                src.get('numeric_column'),src.get('nested_gzip')) != (sid,did,member,column,gzip):
            raise ValueError('Source substitution or schema drift')
        link=src.get('proposed_archive_url')
        if link!=EXPECTED_URLS[i] or src.get('doi')!=EXPECTED_DOIS[i]:
            raise ValueError('Unapproved static UCI archive endpoint or DOI')
        validate_url(link, link)
        if src.get('content_sha256') is not None or src.get('archive_status')!='NOT_ACQUIRED':
            raise ValueError('Source data prematurely marked acquired')
    return True


def validate_url(planned, response_url):
    """Fail closed on non-HTTPS or a response redirected from the exact URL."""
    for url in (planned,response_url):
        if not isinstance(url,str) or any(ord(c)<33 for c in url):
            raise ValueError('Malformed URL')
        p=urlsplit(url)
        if (p.scheme!='https' or p.hostname!='archive.ics.uci.edu' or p.username or p.password
            or p.port is not None or p.query or p.fragment or not p.path.startswith('/static/public/')):
            raise ValueError('Unapproved origin or URL shape')
    if planned != response_url:
        raise ValueError('Redirect or unexpected response URL: independent review required')
    return True


def digest_response_chunks(chunks, *, max_bytes, declared_length=None):
    """Consume exactly once, without parsing or inspecting measurements.

    chunks is an injected iterable (mocked in P2U), not a network transport.
    """
    if type(max_bytes) is not int or max_bytes<1:raise ValueError('Bad download cap')
    if declared_length is not None:
        if type(declared_length) is not int or not 0<declared_length<=max_bytes:
            raise ValueError('Content-Length outside limits')
    result=bytearray()
    h=sha256()
    for chunk in chunks:
        if not isinstance(chunk,bytes) or not chunk:raise ValueError('Bad response chunk')
        if len(result)+len(chunk)>max_bytes:raise ValueError('Response body exceeds cap')
        h.update(chunk);result.extend(chunk)
    if not result or declared_length is not None and len(result)!=declared_length:
        raise ValueError('Truncated or empty archive body')
    return bytes(result),h.hexdigest()


def validate_archive_structure(raw, *, member, limits):
    """Metadata-only ZIP inspection; must be called only AFTER separate acquisition approval.

    Does not decompress/read the selected member (no accidental preview).
    """
    if not isinstance(raw,bytes) or not 0<len(raw)<=limits['max_download_bytes']:
        raise ValueError('Invalid archive size')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if not infos or len(infos)>limits['max_archive_entries']:
            raise ValueError('Invalid ZIP entry count')
        names=set();total=0
        for info in infos:
            raw_name=info.filename
            p=PurePosixPath(raw_name)
            if (not raw_name or raw_name.startswith(('/', '\\')) or '\\' in raw_name
                or ':' in raw_name or '..' in p.parts or p.is_absolute()):
                raise ValueError('Unsafe ZIP member path')
            if raw_name in names:raise ValueError('Duplicate ZIP member')
            names.add(raw_name)
            if info.flag_bits & 1:raise ValueError('Encrypted ZIP member')
            if ((info.external_attr >> 16) & 0o170000)==0o120000:
                raise ValueError('ZIP symbolic link rejected')
            total+=info.file_size
            if (total>limits['max_uncompressed_total_bytes']
                or info.file_size>limits['max_member_bytes']):
                raise ValueError('ZIP expansion above cap')
            if info.file_size>0 and info.compress_size==0:
                raise ValueError('Zero compressed size')
            if info.compress_size and info.file_size/info.compress_size>limits['max_compression_ratio']:
                raise ValueError('High ZIP expansion ratio')
        if member not in names:raise ValueError('Required exact member missing')
        if z.getinfo(member).is_dir():raise ValueError('Required member is a directory')
        return {'entries':len(infos),'member':member,'declared_member_bytes':z.getinfo(member).file_size}


def atomic_write_new(destination, blob):
    """Never overwrites an existing snapshot; no partial output on collision."""
    if not isinstance(blob,bytes) or not blob:raise ValueError('Empty snapshot')
    target=Path(destination)
    # target.parent must already exist; forbids implicitly creating destination trees
    fd=os.open(str(target), os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(blob);f.flush();os.fsync(f.fileno())
    except BaseException:
        try:target.unlink(missing_ok=True)
        finally:raise
    return {'path':str(target),'size':len(blob),'sha256':sha256(blob).hexdigest()}
