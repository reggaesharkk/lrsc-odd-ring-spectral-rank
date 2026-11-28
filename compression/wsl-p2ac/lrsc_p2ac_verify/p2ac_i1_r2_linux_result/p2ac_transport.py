"""P2AC candidate HTTPS capture implementation. NOT authorized for live use.

No CLI command invokes the HTTPS method; all shipped tests inject fake HTTP
responses or artificial ZIP bytes. Actual network use needs a separately
reviewed, signed and versioned authorization entrypoint (not included here).
"""
from __future__ import annotations
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import ssl
import tempfile
from urllib.parse import urlsplit

SOURCE_URLS={
 'appliance_energy_374':'https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip',
 'bike_hourly_275':'https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip',
 'metro_traffic_492':'https://archive.ics.uci.edu/static/public/492/metro+interstate+traffic+volume.zip',
}
BODY_CAP=50_000_000
ALLOWED_MIME={'application/zip','application/x-zip-compressed','application/octet-stream','binary/octet-stream'}


def validate_response_headers(source_id, status, headers, final_url):
    if source_id not in SOURCE_URLS or final_url!=SOURCE_URLS[source_id]:
        raise ValueError('Unexpected URL/redirect')
    if type(status) is not int or status!=200:raise ValueError('HTTP status not 200')
    def value(name):
        matches=[v for k,v in headers if k.lower()==name]
        if len(matches)>1:raise ValueError('Duplicate HTTP header: '+name)
        if not matches:return None
        if '\r' in matches[0] or '\n' in matches[0]:raise ValueError('Multiline header')
        return matches[0].strip()
    if value('location') is not None:raise ValueError('Redirect location forbidden')
    encoding=value('content-encoding')
    if encoding not in (None,'identity'):raise ValueError('Unexpected Content-Encoding')
    mime=value('content-type')
    if mime is not None and mime.split(';',1)[0].strip().lower() not in ALLOWED_MIME:
        raise ValueError('Unexpected Content-Type')
    length=value('content-length')
    if length is not None:
        if not length.isascii() or not length.isdecimal() or not 0<int(length)<=BODY_CAP:
            raise ValueError('Invalid declared Content-Length')
        length=int(length)
    transfer=value('transfer-encoding')
    if transfer is not None and transfer.lower()!='chunked':
        raise ValueError('Unsupported Transfer-Encoding')
    if transfer is not None and length is not None:
        raise ValueError('Content-Length and Transfer-Encoding both present')
    return {'declared_length':length,'declared_mime':mime,
            'declared_encoding':encoding,'transfer_encoding':transfer}


def iter_bounded(reader, *,cap=BODY_CAP):
    total=0
    while True:
        piece=reader.read(min(64*1024,cap-total+1))
        if not piece:break
        if type(piece) is not bytes or total+len(piece)>cap:
            raise ValueError('HTTP body malformed or exceeds cap')
        total+=len(piece)
        yield piece
    if total==0:raise ValueError('Empty body')


def capture_injected(source_id, response, root:Path, *,validate_archive):
    """Write-once, same-filesystem staging from response-like test object.

    The only accepted response body is consumed once; ZIP is re-read and fully
    validated before publishing the source directory. Parent must be trusted
    and not a symlink; local concurrent writers coordinate through mkdir lock.
    """
    if source_id not in SOURCE_URLS:raise ValueError('Unknown source ID')
    root=Path(root)
    if root.is_symlink():raise ValueError('Symlink root')
    root.mkdir(parents=True,exist_ok=True)
    dest=root/source_id
    if dest.exists() or dest.is_symlink():raise FileExistsError('Write-once source already exists')
    headers=response.getheaders()
    meta=validate_response_headers(source_id,response.status,headers,response.url)
    lock=root/('.lock-'+source_id)
    lock.mkdir(exist_ok=False)
    temp=None
    try:
        if dest.exists() or dest.is_symlink():raise FileExistsError('Existing source destination')
        temp=Path(tempfile.mkdtemp(prefix='.pending-',dir=root))
        archive=temp/'archive.zip'
        h=hashlib.sha256()
        total=0
        with archive.open('xb') as f:
            for piece in iter_bounded(response):
                f.write(piece);h.update(piece);total+=len(piece)
            f.flush();os.fsync(f.fileno())
        if meta['declared_length'] is not None and meta['declared_length']!=total:
            raise ValueError('Content-Length mismatch')
        raw=archive.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=h.hexdigest():raise RuntimeError('Archive readback hash drift')
        audit=validate_archive(raw,source_id)
        if audit['archive_sha256']!=h.hexdigest() or len(audit['slots'])!=32:
            raise RuntimeError('Archive validator inconsistency')
        record={
            'source_id':source_id,'url':SOURCE_URLS[source_id],
            'body_length':total,'sha256':h.hexdigest(),
            'member_sha256':audit['member_sha256'],'csv_sha256':audit['csv_sha256'],
            'valid_slots':audit['valid_slots'],'excluded_slots':audit['excluded_slots'],
            'headers':meta,'origin':'INJECTED_TEST_RESPONSE_ONLY',
            'live_network_used':False,'preregistration_frozen':False,
        }
        with (temp/'metadata.json').open('x',encoding='utf-8') as f:
            json.dump(record,f,indent=2,sort_keys=True)
            f.write('\n');f.flush();os.fsync(f.fileno())
        # mkdir lock serializes this tool's writers. NOT a guarantee against
        # malicious local filesystem races, system crashes, or power failures.
        if dest.exists() or dest.is_symlink():raise FileExistsError('Source appeared during capture')
        os.rename(temp,dest)
        temp=None
        return record
    finally:
        if temp is not None and temp.exists():shutil.rmtree(temp)
        lock.rmdir()


def reviewed_https_plan(source_id):
    """Describe a future strict transport connection. Does not open a socket.

    The final authorized revision must own real network activity and retry,
    request and failure-provenance rules; this package cannot issue GET.
    """
    if source_id not in SOURCE_URLS:raise ValueError('Unknown source')
    u=urlsplit(SOURCE_URLS[source_id])
    if (u.scheme,u.hostname,u.port,u.username,u.password,u.fragment) != (
        'https','archive.ics.uci.edu',None,None,None,''):
        raise ValueError('Pinned HTTPS authority changed')
    return {'method':'GET','host':u.hostname,'path':u.path,'timeout_seconds':30,
            'ssl_verification':'OS trust store + hostname via ssl.create_default_context',
            'redirects':False,'automatic_decompression':False,
            'body_cap_bytes':BODY_CAP, 'source':source_id,
            'network_execution':'DISABLED_IN_P2AC'}


def acquire_live(*args,**kwargs):
    """Fail-closed live acquisition entrypoint. Always raises before networking."""
    raise PermissionError('Live network acquisition requires a separately approved, versioned runner')
