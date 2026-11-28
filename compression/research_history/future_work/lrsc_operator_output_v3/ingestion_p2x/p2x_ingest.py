"""Offline-only P2X candidate ZIP/GZIP/CSV ingester.

Accepts caller-provided bytes only. Does not import networking, open prospective
source files or invoke any scientific codec. Not an authorized acquisition tool.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import math
from pathlib import PurePosixPath
import re
import struct
import zipfile
import zlib

SOURCES = {
    'appliance_energy_374': ('energydata_complete.csv', 'Appliances', False),
    'bike_hourly_275': ('hour.csv', 'cnt', False),
    'metro_traffic_492': ('Metro_Interstate_Traffic_Volume.csv.gz', 'traffic_volume', True),
}
MAX_ZIP_BODY=64*1024*1024
MAX_ENTRIES=128
MAX_ZIP_EXPANSION=256*1024*1024
MAX_SINGLE_MEMBER=128*1024*1024
MAX_RATIO=2000
MAX_CSV=128*1024*1024
MAX_FIELDS=256
MAX_FIELD=1*1024*1024
MAX_ROWS=300_000
N=99
SLOTS=32


def _safe_name(name):
    if not isinstance(name,str) or not name or '\\' in name or ':' in name or '\x00' in name:
        raise ValueError('unsafe ZIP name')
    p=PurePosixPath(name)
    if p.is_absolute() or name.startswith(('/', '\\')) or any(s in ('', '.', '..') for s in name.rstrip('/').split('/')):
        raise ValueError('ZIP traversal or noncanonical path')


def _limited_read(reader, maximum):
    chunks=[];count=0
    while True:
        chunk=reader.read(min(65536, maximum-count+1))
        if not chunk:break
        count+=len(chunk)
        if count>maximum:raise ValueError('decompressed content exceeds cap')
        chunks.append(chunk)
    return b''.join(chunks)


def extract_expected_member(zip_bytes, source_id):
    """Validate complete injected archive; return designated member bytes + raw digest.

    All members are read with bounded extraction and CRC checks, including members
    not selected, to guard against unsupported or corrupt archive contents.
    """
    if source_id not in SOURCES:raise ValueError('unapproved source')
    if not isinstance(zip_bytes,bytes) or not 0<len(zip_bytes)<=MAX_ZIP_BODY:
        raise ValueError('ZIP body missing or above cap')
    if not zip_bytes.startswith(b'PK\x03\x04'):
        raise ValueError('not ZIP local file signature')
    expected=SOURCES[source_id][0]
    raw_sha=hashlib.sha256(zip_bytes).hexdigest()
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        infos=z.infolist()
        if not infos or len(infos)>MAX_ENTRIES:raise ValueError('ZIP member count invalid')
        names=set();total=0;selected=None
        for info in infos:
            name=info.filename;_safe_name(name)
            if name in names:raise ValueError('duplicate ZIP member')
            names.add(name)
            if info.flag_bits & 1:raise ValueError('encrypted ZIP member')
            if (info.external_attr>>16)&0o170000==0o120000:
                raise ValueError('ZIP symlink')
            if info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
                raise ValueError('unsupported ZIP compression method')
            if info.file_size>MAX_SINGLE_MEMBER:raise ValueError('oversized member')
            total+=info.file_size
            if total>MAX_ZIP_EXPANSION:raise ValueError('expanded ZIP above limit')
            if info.file_size and (not info.compress_size or info.file_size/info.compress_size>MAX_RATIO):
                raise ValueError('ZIP ratio above limit')
            if name==expected:
                if info.is_dir():raise ValueError('target member is directory')
                selected=info
        if selected is None:raise ValueError('exact ZIP member missing')
        selected_bytes=None
        for info in infos:
            if info.is_dir():continue
            with z.open(info) as reader:
                b=_limited_read(reader,min(MAX_SINGLE_MEMBER,info.file_size))
            if len(b)!=info.file_size:raise ValueError('ZIP unexpected expanded size')
            if info==selected:selected_bytes=b
        if selected_bytes is None:raise ValueError('target missing')
    return selected_bytes,raw_sha


def inflate_nested_gzip(data):
    """Strict bounded GZIP; rejects trailing bytes and concatenated members."""
    if not isinstance(data,bytes) or len(data)<18 or data[:2]!=b'\x1f\x8b':
        raise ValueError('not GZIP')
    decoder=zlib.decompressobj(16+zlib.MAX_WBITS)
    out=bytearray()
    for i in range(0,len(data),32768):
        chunk=data[i:i+32768]
        while chunk:
            part=decoder.decompress(chunk,MAX_CSV-len(out)+1)
            out.extend(part)
            if len(out)>MAX_CSV:raise ValueError('GZIP expanded above CSV cap')
            chunk=decoder.unconsumed_tail
            if decoder.eof:
                if chunk or decoder.unused_data or i+len(data[i:i+32768])<len(data):
                    raise ValueError('GZIP trailing/concatenated data')
                break
        if decoder.eof:break
    if not decoder.eof:raise ValueError('truncated GZIP')
    return bytes(out)


def parse_fixed_windows(csv_bytes, numeric_column):
    """Decode all records in original CSV order; never drop or slide window rows.

    NaN/Infinity and malformed numeric values are a fixed-slot exclusion, not
    silent row drops. The target vectors are *not* generated in this function.
    """
    if not isinstance(csv_bytes,bytes) or not 0<len(csv_bytes)<=MAX_CSV:
        raise ValueError('invalid bounded CSV byte count')
    try:
        text=csv_bytes.decode('utf-8-sig',errors='strict')
    except UnicodeError as exc:raise ValueError('invalid UTF-8 source') from exc
    if '\x00' in text:raise ValueError('NUL in CSV')
    csv.field_size_limit(MAX_FIELD)
    try:
        reader=csv.reader(io.StringIO(text,newline=''),delimiter=',',strict=True)
        header=next(reader)
    except (StopIteration,csv.Error) as exc:raise ValueError('CSV header missing or malformed') from exc
    if not 0<len(header)<=MAX_FIELDS or len(header)!=len(set(header)):
        raise ValueError('empty/duplicate/oversized header')
    if numeric_column not in header:raise ValueError('required numeric column missing')
    col=header.index(numeric_column)
    windows=[[] for _ in range(SLOTS)]
    invalid_counts=[0]*SLOTS
    rows=0
    try:
        for row in reader:
            if rows>=MAX_ROWS:raise ValueError('CSV row count above cap')
            if len(row)!=len(header):raise ValueError('CSV column count mismatch')
            if rows<SLOTS*N:
                slot=rows//N
                cell=row[col].strip()
                try:
                    if not cell or len(cell)>128:raise ValueError('missing/oversized number')
                    value=float(cell)
                    if not math.isfinite(value):raise ValueError('nonfinite numeric value')
                except ValueError:
                    invalid_counts[slot]+=1
                    value=None
                windows[slot].append(value)
            rows+=1
    except (csv.Error,UnicodeError) as exc:raise ValueError('malformed CSV records') from exc
    fixed=[]
    for i in range(SLOTS):
        observed=len(windows[i]);missing=N-observed
        bad=invalid_counts[i]+missing
        if bad:
            fixed.append({'slot':i,'start_row':i*N,'status':'EXCLUDED',
                          'observed_rows':observed,'invalid_values':invalid_counts[i],
                          'missing_rows':missing,'values':None})
        else:
            fixed.append({'slot':i,'start_row':i*N,'status':'VALID',
                          'observed_rows':N,'invalid_values':0,'missing_rows':0,
                          'values':tuple(windows[i])})
    return {'source_total_rows':rows,'slots':fixed,
            'valid_slots':sum(w['status']=='VALID' for w in fixed),
            'excluded_slots':sum(w['status']=='EXCLUDED' for w in fixed)}


def ingest_injected_archive(archive,source_id):
    if source_id not in SOURCES:raise ValueError('unapproved source')
    member,column,nested=SOURCES[source_id]
    raw,archive_sha=extract_expected_member(archive,source_id)
    csv_bytes=inflate_nested_gzip(raw) if nested else raw
    report=parse_fixed_windows(csv_bytes,column)
    report.update({'source':source_id,'archive_sha256':archive_sha,
                   'member_name':member,'member_sha256':hashlib.sha256(raw).hexdigest(),
                   'csv_sha256':hashlib.sha256(csv_bytes).hexdigest()})
    return report
