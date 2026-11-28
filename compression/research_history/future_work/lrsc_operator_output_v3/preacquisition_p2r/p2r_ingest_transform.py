"""P2R deterministic ingestion and P2F-equivalent transform; NO NETWORK.

This module contains NO downloader and NO codec selector. Its only permitted
inputs are explicit local bytes supplied after the prospective protocol lock.
"""
from __future__ import annotations
import csv
import gzip
import io
import math
import zipfile
from collections import Counter
from dataclasses import dataclass

import numpy as np

N = 99
THETA = 0.08
MISSING = frozenset(('', 'na', 'nan', 'null', 'none', '?', '-999', '-99.99'))
MAX_CSV_BYTES = 100_000_000
MAX_ARCHIVE_BYTES = 50_000_000

@dataclass(frozen=True)
class Slot:
    index: int
    start_row: int
    invalid_count: int
    readings: tuple[float | None, ...]


def extract_csv_bytes(archived_bytes: bytes, filename: str, member: str) -> bytes:
    """Decode a ZIP/GZIP/plain CSV blob with strict size and member checks."""
    if not isinstance(archived_bytes, bytes) or len(archived_bytes) > MAX_ARCHIVE_BYTES:
        raise ValueError('Archive absent, not bytes, or larger than safety limit')
    if filename.endswith('.zip'):
        with zipfile.ZipFile(io.BytesIO(archived_bytes)) as z:
            matches = [i for i in z.infolist() if i.filename == member and not i.is_dir()]
            if len(matches) != 1 or matches[0].file_size > MAX_CSV_BYTES:
                raise ValueError('Missing/ambiguous/oversized ZIP CSV member')
            with z.open(matches[0]) as fh:
                data = fh.read(MAX_CSV_BYTES + 1)
    elif filename.endswith('.gz'):
        if member != filename[:-3]:
            raise ValueError('GZIP uncompressed filename mismatch')
        with gzip.GzipFile(fileobj=io.BytesIO(archived_bytes)) as fh:
            data = fh.read(MAX_CSV_BYTES + 1)
    elif filename.endswith('.csv'):
        if member != filename:
            raise ValueError('Plain CSV filename mismatch')
        data = archived_bytes
    else:
        raise ValueError('Unsupported archive format')
    # The UCI Metro ZIP may contain a .csv.gz member: decode both wrappers.
    if member.endswith('.gz'):
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as fh:
            data = fh.read(MAX_CSV_BYTES + 1)
    if len(data) > MAX_CSV_BYTES:
        raise ValueError('Decompressed CSV oversized')
    return data


def read_column(csv_bytes: bytes, column: str) -> list[float | None]:
    """Preserve row order and invalid positions; no interpolation or row deletion."""
    if len(csv_bytes) > MAX_CSV_BYTES:
        raise ValueError('Oversized CSV')
    text = csv_bytes.decode('utf-8-sig', errors='strict')
    rd = csv.DictReader(io.StringIO(text, newline=''), delimiter=',')
    names = rd.fieldnames
    if not names or len(set(names)) != len(names) or column not in names:
        raise ValueError('Absent/duplicate CSV headers')
    vals = []
    for row in rd:
        if None in row:
            raise ValueError('Unexpected extra CSV fields')
        raw = row.get(column)
        if raw is None:
            vals.append(None)
            continue
        s = raw.strip()
        if s.lower() in MISSING:
            vals.append(None)
            continue
        try:
            val = float(s)
        except (ValueError, OverflowError):
            val = math.nan
        vals.append(val if math.isfinite(val) else None)
    return vals


def fixed_slots(column: list[float | None], count: int = 32) -> list[Slot]:
    """Return precisely fixed slots; insufficient rows is an error, not shrinking N."""
    if len(column) < count*N:
        raise ValueError(f'Insufficient rows: {len(column)} < {count*N}')
    out = []
    for i in range(count):
        start = N*i
        window = tuple(column[start:start+N])
        invalid = sum(x is None for x in window)
        out.append(Slot(i, start, invalid, window))
    return out


def make_target(readings) -> np.ndarray:
    """Exact expression/order of P2F make_target: population std, 0.7 scaling."""
    samples = np.asarray(readings, dtype=np.float64)
    if samples.shape != (N,) or not np.isfinite(samples).all():
        raise ValueError('Requires 99 finite readings')
    sd = float(np.std(samples, ddof=0))
    x = np.zeros(N, dtype=np.float64) if sd == 0.0 else (
        0.7 * (samples - float(np.mean(samples))) / sd
    )
    left = np.roll(x, 1)
    right = np.roll(x, -1)
    j = x - np.minimum(np.minimum(left, x), right)
    stress = 0.5 * ((x-left)**2 + (x-right)**2)
    z = np.where(stress > THETA, j, 0.0)
    y = 0.5 * (np.roll(z, 1) + np.roll(z, -1)) - z
    if not np.isfinite(y).all():
        raise ValueError('Nonfinite output')
    return y
