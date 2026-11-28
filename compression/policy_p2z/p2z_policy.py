"""LRSC V3/P2Z versioned *draft* policy for injected artificial archive bytes.

NO filesystem source acquisition, network, I/O or scientific codec selection.
The sole CSV interpreter is hash-verified P2X; the caller supplies its module.
The mathematical transform remains the unmodified P2R make_target function.
This is NOT a complete prospective runner or approval for downloading data.
"""
from __future__ import annotations
import hashlib

ZIP_BYTE_CAP = 50_000_000
CSV_BYTE_CAP = 100_000_000
SOURCE_ROWS_MINIMUM = 32 * 99
WINDOW_SIZE = 99
SLOT_COUNT = 32
# Exact numerical equivalents are intentionally grouped, irrespective of string spelling.
SENTINEL_VALUES = frozenset((-999.0, -99.99))
SOURCE_IDS = ('appliance_energy_374', 'bike_hourly_275', 'metro_traffic_492')


def ingest_policy(archive: bytes, source_id: str, *, p2x):
    """Produce P2X-style slot audit with additional fail-closed preregistration rules.

    All inputs are caller-injected immutable bytes. P2X alone extracts, inflates,
    interprets CSV records and returns fixed slots; no parallel P2R CSV parser.
    Exact number-token spellings are deliberately not retained by P2X, so sentinel
    accounting covers sentinel values in originally P2X-valid slots only. An
    already-excluded slot stays excluded regardless of additional token content.
    """
    if source_id not in SOURCE_IDS or tuple(p2x.SOURCES) != SOURCE_IDS:
        raise ValueError('Unapproved or reordered source family/pinned P2X mapping')
    if type(archive) is not bytes or not 0 < len(archive) <= ZIP_BYTE_CAP:
        raise ValueError('P2Z effective archive size limit')

    member, column, nested_gzip = p2x.SOURCES[source_id]
    member_bytes, archive_sha = p2x.extract_expected_member(archive, source_id)
    csv_bytes = p2x.inflate_nested_gzip(member_bytes) if nested_gzip else member_bytes
    if len(csv_bytes) > CSV_BYTE_CAP:
        raise ValueError('P2Z effective expanded CSV limit')
    audit = p2x.parse_fixed_windows(csv_bytes, column)
    if audit['source_total_rows'] < SOURCE_ROWS_MINIMUM:
        raise ValueError('Source fails preregistered 3,168-row minimum')
    if len(audit['slots']) != SLOT_COUNT:
        raise RuntimeError('Missing canonical fixed positions')

    filtered = []
    sentinel_excluded_slots = 0
    sentinel_values_in_otherwise_valid = 0
    for pos, row in enumerate(audit['slots']):
        if row['slot'] != pos or row['start_row'] != pos * WINDOW_SIZE:
            raise RuntimeError('P2X fixed positions drifted')
        slot = dict(row)
        slot['sentinel_values'] = 0
        if slot['status'] == 'VALID':
            values = slot['values']
            if not isinstance(values, tuple) or len(values) != WINDOW_SIZE:
                raise RuntimeError('Wrong P2X valid-vector shape')
            count = sum(value in SENTINEL_VALUES for value in values)
            if count:
                slot.update(status='EXCLUDED', values=None,
                            invalid_values=slot['invalid_values'] + count,
                            sentinel_values=count)
                sentinel_excluded_slots += 1
                sentinel_values_in_otherwise_valid += count
        elif slot['status'] != 'EXCLUDED' or slot['values'] is not None:
            raise RuntimeError('Unexpected P2X exclusion status')
        filtered.append(slot)
    valid = sum(row['status'] == 'VALID' for row in filtered)
    excluded = SLOT_COUNT - valid
    result = {**audit,
        'source': source_id, 'archive_sha256': archive_sha,
        'member_name': member,
        'member_sha256': hashlib.sha256(member_bytes).hexdigest(),
        'csv_sha256': hashlib.sha256(csv_bytes).hexdigest(),
        'valid_slots': valid, 'excluded_slots': excluded,
        'slots': filtered, 'policy_version': 'P2Z_POLICY_DRAFT_v1',
        'sentinel_excluded_slots': sentinel_excluded_slots,
        'sentinel_values_in_otherwise_valid': sentinel_values_in_otherwise_valid,
        'effective_archive_limit_bytes': ZIP_BYTE_CAP,
        'effective_csv_limit_bytes': CSV_BYTE_CAP,
        'min_source_data_rows': SOURCE_ROWS_MINIMUM}
    if valid + excluded != SLOT_COUNT:
        raise RuntimeError('P2Z source coverage mismatch')
    return result
