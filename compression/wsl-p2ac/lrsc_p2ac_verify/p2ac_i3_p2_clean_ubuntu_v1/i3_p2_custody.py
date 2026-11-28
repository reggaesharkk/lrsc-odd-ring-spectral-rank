"""LRSC I3-P2: offline, injection-only, fail-closed evidence-custody candidate.

No network functionality. No automatic recovery of incomplete attempts. Not a
production immutability, authenticated provenance or hardware power-loss claim.

An attempt has independent exclusive start.json, optional body.bin, and exactly
one terminal success.json or failure.json. The terminal success record is written
*after* body bytes have been flushed and fsynced. Restart scans recompute body
SHA-256, require a valid complete receipt, and never silently promote orphans.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import uuid

MAX_BODY = 50_000_000
SOURCES = frozenset({'appliance_energy_374', 'bike_hourly_275', 'metro_traffic_492'})
ID_RE = re.compile(r'^[a-f0-9]{32}$')
TERMINAL = frozenset({'success.json', 'failure.json'})

class CustodyError(RuntimeError):
    pass

class SimulatedInterruption(BaseException):
    """Raised to model an abrupt process interruption, not a hardware power cut."""


def _canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True) + '\n').encode('ascii')


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _fsync_directory(path):
    """Best-effort directory durability hint; result is recorded, not certified."""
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


def _assert_safe_dir(path):
    # Reject obvious symlink ancestors; this is NOT TOCTOU-proof against another writer.
    p = Path(path).absolute()
    for a in (p, *p.parents):
        if a.is_symlink():
            raise CustodyError('symlink ancestor rejected')
    if not p.is_dir():
        raise CustodyError('trusted root must preexist')
    if os.name == 'posix':
        mode = p.stat().st_mode
        if mode & 0o022:
            raise CustodyError('group/world writable root rejected')
    return p


def _write_exclusive(path, data):
    """Create-only; never overwrite. Invalid/partial JSON on crash is rejected."""
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return _fsync_directory(path.parent)


def _read_json_exact(path):
    _reject_special(path)
    if path.stat().st_size > 65536:
        raise CustodyError('receipt size exceeds limit')
    data = path.read_bytes()
    try:
        value = json.loads(data)
    except (ValueError, UnicodeError) as exc:
        raise CustodyError('invalid receipt JSON') from exc
    if type(value) is not dict or data != _canonical(value):
        raise CustodyError('noncanonical receipt')
    return value, _sha(data)


def _reject_special(path):
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or path.is_symlink():
        raise CustodyError('nonregular evidence entry')
    return st


def begin(root, source_id, *, attempt_id=None):
    """First durable intent record, before any injected simulated acquisition."""
    root = _assert_safe_dir(root)
    if source_id not in SOURCES or type(source_id) is not str:
        raise CustodyError('invalid source identity')
    attempt_id = attempt_id or uuid.uuid4().hex
    if type(attempt_id) is not str or not ID_RE.fullmatch(attempt_id):
        raise CustodyError('invalid attempt identifier')
    attempts = root / 'attempts'
    if not attempts.exists():
        attempts.mkdir(mode=0o700)  # concurrent mkdir race => fail closed
        _fsync_directory(root)
    _assert_safe_dir(attempts)
    attempt = attempts / attempt_id
    attempt.mkdir(mode=0o700, exist_ok=False)
    _fsync_directory(attempts)
    intent = {'format': 'LRSC_I3_P2_INTENT_V1', 'attempt_id': attempt_id,
              'source_id': source_id, 'phase': 'OFFLINE_INJECTED_ONLY',
              'public_requests': 0, 'prospective_authorized': False}
    _write_exclusive(attempt / 'start.json', _canonical(intent))
    return attempt


def _validate_attempt(attempt):
    attempt = Path(attempt)
    if not attempt.is_dir() or attempt.is_symlink() or not ID_RE.fullmatch(attempt.name):
        raise CustodyError('invalid attempt directory')
    start, start_sha = _read_json_exact(attempt / 'start.json')
    if (set(start) != {'format', 'attempt_id', 'source_id', 'phase', 'public_requests', 'prospective_authorized'}
        or start['format'] != 'LRSC_I3_P2_INTENT_V1'
        or start['attempt_id'] != attempt.name or start['source_id'] not in SOURCES
        or start['phase'] != 'OFFLINE_INJECTED_ONLY'
        or type(start['public_requests']) is not int or start['public_requests'] != 0
        or start['prospective_authorized'] is not False):
        raise CustodyError('invalid start record')
    return start, start_sha


def write_offline_body(attempt, chunks, *, interrupt_at=None):
    """Write supplied byte chunks, never acquire over network.

    interrupt_at: after_start, during_body, after_body_fsync, after_success_open.
    Test-only process exit via caller can be inserted at these checkpoints.
    """
    attempt = Path(attempt)
    start, start_sha = _validate_attempt(attempt)
    if (attempt / 'success.json').exists() or (attempt / 'failure.json').exists():
        raise CustodyError('attempt already terminal')
    if interrupt_at == 'after_start':
        raise SimulatedInterruption('after_start')
    body_path = attempt / 'body.bin'
    digest = hashlib.sha256()
    size = 0
    with body_path.open('xb') as f:
        for piece in chunks:
            if type(piece) is not bytes:
                raise CustodyError('non-byte injected chunk')
            if size + len(piece) > MAX_BODY:
                raise CustodyError('body exceeds fixed cap')
            f.write(piece)
            digest.update(piece)
            size += len(piece)
            if interrupt_at == 'during_body':
                f.flush()
                os.fsync(f.fileno())
                raise SimulatedInterruption('during_body')
        if size == 0:
            raise CustodyError('empty body')
        f.flush()
        os.fsync(f.fileno())
    _fsync_directory(attempt)
    if interrupt_at == 'after_body_fsync':
        raise SimulatedInterruption('after_body_fsync')
    receipt = {'format': 'LRSC_I3_P2_SUCCESS_V1', 'attempt_id': attempt.name,
               'source_id': start['source_id'], 'start_sha256': start_sha,
               'body_sha256': digest.hexdigest(), 'body_bytes': size,
               'phase': 'OFFLINE_INJECTED_ONLY', 'public_requests': 0}
    # Crash before or during creation leaves no VALID terminal record.
    if interrupt_at == 'after_success_open':
        with (attempt / 'success.json').open('xb') as f:
            f.write(_canonical(receipt)[:11])
            f.flush()
            os.fsync(f.fileno())
        raise SimulatedInterruption('after_success_open')
    directory_synced = _write_exclusive(attempt / 'success.json', _canonical(receipt))
    return {'attempt_id': attempt.name, 'body_sha256': digest.hexdigest(),
            'bytes': size, 'directory_fsync_reported': directory_synced}


def fail_offline(attempt, reason):
    """Persist known failures; if interrupted midway, recovery marks orphan."""
    attempt = Path(attempt)
    start, start_sha = _validate_attempt(attempt)
    if (attempt / 'success.json').exists() or (attempt / 'failure.json').exists():
        raise CustodyError('attempt already terminal')
    if type(reason) is not str or not re.fullmatch(r'[A-Z_]{3,48}', reason):
        raise CustodyError('controlled failure code required')
    receipt = {'format': 'LRSC_I3_P2_FAILURE_V1', 'attempt_id': attempt.name,
               'source_id': start['source_id'], 'start_sha256': start_sha,
               'reason': reason, 'phase': 'OFFLINE_INJECTED_ONLY',
               'public_requests': 0}
    _write_exclusive(attempt / 'failure.json', _canonical(receipt))
    return receipt


def attempt_injected(root, source_id, chunks, *, simulate_header_failure=False):
    """Create intent before processing mock response; journal expected exceptions."""
    a = begin(root, source_id)
    try:
        if simulate_header_failure:
            raise CustodyError('simulated invalid response headers')
        write_offline_body(a, chunks)
    except (CustodyError, OSError, ValueError, TypeError) as exc:
        code = 'INJECTED_VALIDATION_REJECTED' if isinstance(exc, CustodyError) else 'INJECTED_IO_FAILURE'
        fail_offline(a, code)
        return {'attempt_id': a.name, 'status': 'FAILED', 'reason': code}
    return {'attempt_id': a.name, 'status': 'COMPLETE'}


def inspect_attempt(attempt):
    """Read-only, fail-closed classify; no auto-adoption of interrupted staging."""
    attempt = Path(attempt)
    try:
        start, start_sha = _validate_attempt(attempt)
        entries = {p.name for p in attempt.iterdir()}
        if entries - {'start.json', 'body.bin', 'success.json', 'failure.json'}:
            raise CustodyError('unexpected attempt entry')
        for p in attempt.iterdir():
            _reject_special(p)
        if {'success.json', 'failure.json'} <= entries:
            raise CustodyError('conflicting terminal records')
        if 'success.json' in entries:
            if 'body.bin' not in entries:
                raise CustodyError('success missing body')
            success, _ = _read_json_exact(attempt / 'success.json')
            if (set(success) != {'format', 'attempt_id', 'source_id', 'start_sha256',
                                 'body_sha256', 'body_bytes', 'phase', 'public_requests'}
                or success['format'] != 'LRSC_I3_P2_SUCCESS_V1'
                or success['attempt_id'] != attempt.name
                or success['source_id'] != start['source_id']
                or success['start_sha256'] != start_sha
                or success['phase'] != 'OFFLINE_INJECTED_ONLY'
                or type(success['public_requests']) is not int or success['public_requests'] != 0
                or type(success['body_bytes']) is not int
                or not (1 <= success['body_bytes'] <= MAX_BODY)):
                raise CustodyError('invalid success record')
            body = attempt / 'body.bin'
            if body.stat().st_size != success['body_bytes']:
                raise CustodyError('body length mismatch')
            digest = hashlib.sha256()
            with body.open('rb') as f:
                for piece in iter(lambda:f.read(65536), b''):
                    digest.update(piece)
            if digest.hexdigest() != success['body_sha256']:
                raise CustodyError('body digest mismatch')
            return {'id': attempt.name, 'status': 'COMPLETE', 'bytes': success['body_bytes'], 'source_id': start['source_id']}
        if 'failure.json' in entries:
            fail, _ = _read_json_exact(attempt / 'failure.json')
            if (set(fail) != {'format', 'attempt_id', 'source_id', 'start_sha256',
                              'reason', 'phase', 'public_requests'}
                or fail['format'] != 'LRSC_I3_P2_FAILURE_V1'
                or fail['attempt_id'] != attempt.name
                or fail['source_id'] != start['source_id']
                or fail['start_sha256'] != start_sha
                or fail['phase'] != 'OFFLINE_INJECTED_ONLY'
                or type(fail['public_requests']) is not int or fail['public_requests'] != 0
                or type(fail['reason']) is not str or not re.fullmatch(r'[A-Z_]{3,48}', fail['reason'])):
                raise CustodyError('invalid failure record')
            return {'id': attempt.name, 'status': 'FAILED', 'source_id': start['source_id'], 'reason': fail['reason']}
        return {'id': attempt.name, 'status': 'ORPHAN', 'source_id': start['source_id']}
    except (OSError, CustodyError, ValueError, TypeError, KeyError) as exc:
        return {'id': attempt.name, 'status': 'INVALID', 'reason': str(exc)[:120]}


def scan(root):
    root = _assert_safe_dir(root)
    attempts = root / 'attempts'
    if not attempts.exists():
        return {'counts': {'COMPLETE': 0, 'FAILED': 0, 'ORPHAN': 0, 'INVALID': 0}, 'records': []}
    _assert_safe_dir(attempts)
    records = []
    for a in sorted(attempts.iterdir()):
        if a.is_symlink() or not a.is_dir() or not ID_RE.fullmatch(a.name):
            records.append({'id': a.name, 'status':'INVALID', 'reason':'unexpected directory entry'})
        else:
            records.append(inspect_attempt(a))
    counts = {k: sum(r['status'] == k for r in records) for k in ('COMPLETE','FAILED','ORPHAN','INVALID')}
    return {'counts': counts, 'records': records}
