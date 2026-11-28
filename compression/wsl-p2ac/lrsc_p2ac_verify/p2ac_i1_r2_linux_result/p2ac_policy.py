"""P2AC candidate exact-decimal source policy (offline, unfrozen).

P2X remains the sole ZIP/GZIP extractor and CRC/ZIP validator. CSV interpretation
is a new, explicitly versioned single-pass parser rather than P2X's float-first
parser; neither the P2X source nor P2R transform is modified. No network or files.
"""
from __future__ import annotations
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import io
import math
import re
import zipfile
import zlib

SOURCES = (
 'appliance_energy_374','bike_hourly_275','metro_traffic_492',
)
SENTINELS = frozenset((Decimal('-999'),Decimal('-99.99')))
N=99
SLOTS=32
ROWS_REQUIRED=N*SLOTS
MAX_ZIP_BYTES=50_000_000
MAX_CSV_BYTES=100_000_000
MAX_EXACT_INT=2**53-1
TOKEN_PATTERN=re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?\Z',re.ASCII)
POLICY_ID='P2AC_EXACT_DECIMAL_POLICY_DRAFT_V1_NOT_FINAL'


def parse_exact_int(token):
    """Return exact float for mathematically integral nonnegative CSV decimal.

    Values outside a float64 exact-integer safe range are invalid, not rounded.
    Malformed, missing, sentinel and fractional values exclude their fixed slot.
    """
    if not isinstance(token,str):return None
    token=token.strip()
    if not token or len(token)>128 or not TOKEN_PATTERN.fullmatch(token):return None
    try: d=Decimal(token)
    except (InvalidOperation,ValueError):return None
    if not d.is_finite() or d in SENTINELS or d < 0 or d > MAX_EXACT_INT:
        return None
    if d!=d.to_integral_value():return None
    result=float(int(d))
    if not math.isfinite(result) or Decimal(int(result))!=d:return None
    return result


def parse_fixed_windows_exact(csv_bytes,column):
    """Parse every row structurally; never move/drop/replace 32 fixed windows."""
    if type(csv_bytes) is not bytes or not 0 < len(csv_bytes) <= MAX_CSV_BYTES:
        raise ValueError('Invalid expanded CSV size')
    try:text=csv_bytes.decode('utf-8-sig',errors='strict')
    except UnicodeError as exc:raise ValueError('Invalid UTF-8') from exc
    if '\x00' in text:raise ValueError('NUL in CSV')
    csv.field_size_limit(1024*1024)
    rd=csv.reader(io.StringIO(text,newline=''),delimiter=',',strict=True)
    try:header=next(rd)
    except (StopIteration,csv.Error) as exc:raise ValueError('Missing/malformed header') from exc
    if not header or len(header)>256 or len(set(header))!=len(header) or column not in header:
        raise ValueError('Missing, duplicate, or invalid CSV headers')
    col=header.index(column)
    readings=[[] for _ in range(SLOTS)]
    invalid=[0]*SLOTS
    rows=0
    try:
        for row in rd:
            if rows>=300_000:raise ValueError('CSV row cap')
            if len(row)!=len(header):raise ValueError('Nonrectangular CSV')
            if rows<ROWS_REQUIRED:
                k=rows//N
                n=parse_exact_int(row[col])
                if n is None:invalid[k]+=1
                readings[k].append(n)
            rows+=1
    except csv.Error as exc:raise ValueError('Malformed CSV') from exc
    if rows<ROWS_REQUIRED:raise ValueError('Incomplete source: fewer than 3168 data rows')
    slots=[]
    for index in range(SLOTS):
        vals=readings[index]
        if len(vals)!=N:raise RuntimeError('Unallocated fixed slot')
        bad=invalid[index]
        slots.append({'slot':index,'start_row':index*N,'status':'EXCLUDED' if bad else 'VALID',
                      'observed_rows':N,'invalid_values':bad,'missing_rows':0,
                      'values':None if bad else tuple(vals)})
    return {'source_total_rows':rows,'slots':slots,
            'valid_slots':sum(s['status']=='VALID' for s in slots),
            'excluded_slots':sum(s['status']=='EXCLUDED' for s in slots)}


def ingest_exact(archive:bytes, source_id:str, *,p2x):
    if source_id not in SOURCES or tuple(p2x.SOURCES)!=SOURCES:
        raise ValueError('Invalid source order/identity')
    if type(archive) is not bytes or not 0<len(archive)<=MAX_ZIP_BYTES:
        raise ValueError('Invalid archive bytes or size')
    member,column,nested=p2x.SOURCES[source_id]
    try:
        payload,archive_hash=p2x.extract_expected_member(archive,source_id)
        csv_bytes=p2x.inflate_nested_gzip(payload) if nested else payload
    except (zipfile.BadZipFile,zlib.error,EOFError) as exc:
        raise ValueError('Corrupt ZIP/GZIP content') from exc
    if len(csv_bytes)>MAX_CSV_BYTES:raise ValueError('Expanded CSV size above policy cap')
    audit=parse_fixed_windows_exact(csv_bytes,column)
    return {**audit,'source':source_id,'archive_sha256':archive_hash,
        'member_name':member,'member_sha256':hashlib.sha256(payload).hexdigest(),
        'csv_sha256':hashlib.sha256(csv_bytes).hexdigest(),
        'policy_version':POLICY_ID,'sentinel_approval':False}
