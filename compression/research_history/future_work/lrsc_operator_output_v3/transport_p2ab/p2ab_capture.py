"""NO NETWORK: bounded injected-byte transport and atomic write-once synthetic archive custody.

No sockets, HTTP client or archive fetch. This is a contract rehearsal.
A complete source bundle is published via one same-filesystem directory rename.
No promise of power-failure durability or server-origin authenticity.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

SOURCE_URLS = {
    'appliance_energy_374': 'https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip',
    'bike_hourly_275': 'https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip',
    'metro_traffic_492': 'https://archive.ics.uci.edu/static/public/492/metro+interstate+traffic+volume.zip',
}
BODY_CAP = 50_000_000  # strict P2Z cap, not MiB
ALLOWED_MIME = {'application/zip','application/x-zip-compressed','application/octet-stream','binary/octet-stream'}


def capture_mock(source_id, body_chunks, capture_root: Path, *, p2x, p2z, p2aa, p2ab,
                 observed_url=None, status=200, content_type=None,
                 content_length=None, content_encoding='identity'):
    """Accept simulated response metadata and caller-supplied synthetic ZIP chunks only.

    Rejects any source outside an exact URL allowlist, non-200 status, declared
    invalid encodings/MIME, oversize or truncated bodies, corrupt ZIP/CSV, and
    changed/missing slot structures. Does not contact that URL.
    """
    if source_id not in SOURCE_URLS:
        raise ValueError('Unknown source ID')
    if observed_url is None:
        observed_url = SOURCE_URLS[source_id]
    if observed_url != SOURCE_URLS[source_id]:
        raise ValueError('URL mismatch or redirect')
    if type(status) is not int or status != 200:
        raise ValueError('GET status is not 200')
    if content_encoding not in ('identity', None):
        raise ValueError('Unexpected Content-Encoding')
    if content_type is not None:
        if type(content_type) is not str or content_type.lower().split(';')[0].strip() not in ALLOWED_MIME:
            raise ValueError('Unapproved MIME')
    if content_length is not None and (type(content_length) is not int or not 0 < content_length <= BODY_CAP):
        raise ValueError('Bad Content-Length')
    parent = Path(capture_root)
    if parent.is_symlink():
        raise ValueError('Capture root may not be a symlink')
    parent.mkdir(parents=True, exist_ok=True)
    final = parent / source_id
    if final.exists() or final.is_symlink():
        raise FileExistsError('Existing write-once archive record; refusing overwrite')
    staging = Path(tempfile.mkdtemp(dir=parent, prefix='.p2ab-pending-'))
    count = 0
    digest = hashlib.sha256()
    try:
        raw = staging / 'archive.zip'
        with raw.open('xb') as output:
            for chunk in body_chunks:
                if type(chunk) is not bytes or not chunk:
                    raise ValueError('Malformed injected chunk')
                if count + len(chunk) > BODY_CAP:
                    raise ValueError('Archive body exceeds 50M byte cap')
                output.write(chunk)
                digest.update(chunk)
                count += len(chunk)
            output.flush()
            os.fsync(output.fileno())
        if count == 0 or content_length is not None and count != content_length:
            raise ValueError('Missing or truncated response body')
        archive = raw.read_bytes()
        if hashlib.sha256(archive).hexdigest() != digest.hexdigest():
            raise RuntimeError('Raw archive failed independent read-back hash')
        audit = p2ab.ingest_domain_v2(archive, source_id, p2x=p2x, p2z=p2z, p2aa=p2aa)
        if audit['archive_sha256'] != digest.hexdigest() or len(audit['slots']) != 32:
            raise RuntimeError('Source parse / raw hash mismatch')
        record = {
            'source_id': source_id, 'declared_url': SOURCE_URLS[source_id],
            'observed_url': observed_url, 'http_status_simulated': status,
            'content_type_declared': content_type,
            'content_length_declared': content_length,
            'body_bytes': count, 'archive_sha256': digest.hexdigest(),
            'member_name': audit['member_name'], 'member_sha256': audit['member_sha256'],
            'csv_sha256': audit['csv_sha256'],
            'valid_slots': audit['valid_slots'], 'excluded_slots': audit['excluded_slots'],
            'p2ab_new_excluded_slots': audit['p2ab_new_excluded_slots'],
            'policy_version': audit['domain_policy_version'],
            'provenance_class': 'ARTIFICIAL_INJECTED_BYTES_NOT_UCI_OBSERVATIONS',
            'network_requests': 0, 'server_authenticity_verified': False,
            'durable_source_download_certified': False,
        }
        with (staging/'metadata.json').open('x', encoding='utf-8', newline='\n') as output:
            json.dump(record,output,sort_keys=True,indent=2)
            output.write('\n')
            output.flush()
            os.fsync(output.fileno())
        # Same-filesystem directory rename publishes both files as one bundle.
        # Existing populated commit directory cannot be overwritten on supported systems.
        if final.exists() or final.is_symlink():
            raise FileExistsError('Destination appeared during write; refusing overwrite')
        os.rename(staging, final)
        return record
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def verify_capture(capture_root, source_id, *, p2x, p2z, p2aa, p2ab):
    if source_id not in SOURCE_URLS:
        raise ValueError('Unknown source')
    folder = Path(capture_root) / source_id
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('Missing or unsafe capture directory')
    raw, meta = folder/'archive.zip',folder/'metadata.json'
    if any(f.is_symlink() for f in (raw,meta)):
        raise ValueError('Symlink in capture')
    record = json.loads(meta.read_text('utf-8'))
    payload = raw.read_bytes()
    if not payload or hashlib.sha256(payload).hexdigest() != record['archive_sha256']:
        raise RuntimeError('Archive provenance SHA256 mismatch')
    if record['source_id'] != source_id or record['network_requests'] != 0:
        raise RuntimeError('Capture metadata/source mismatch')
    audit = p2ab.ingest_domain_v2(payload,source_id,p2x=p2x,p2z=p2z,p2aa=p2aa)
    for key, value in [('body_bytes',len(payload)),('archive_sha256',audit['archive_sha256']),
                       ('member_sha256',audit['member_sha256']),('csv_sha256',audit['csv_sha256']),
                       ('valid_slots',audit['valid_slots']),('excluded_slots',audit['excluded_slots'])]:
        if record[key] != value:
            raise RuntimeError('Captured metadata drift: '+key)
    return record, audit, payload
