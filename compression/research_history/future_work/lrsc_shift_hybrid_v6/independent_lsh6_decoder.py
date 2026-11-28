"""Independent, stdlib-only decoder for fixed LRSC shifted-atom experiment LSH6.

A separate implementation of the LRSC real-space channel model. Does not
import NumPy, the source codec, or an encoder. No compression claim is implied.
"""
from __future__ import annotations

import math
import struct
import zlib
from functools import lru_cache

M = 99
K = 49
A = 0.5
THETA = 0.08
WITNESS = (0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49)
N_ATOMS = len(WITNESS) * M
HEADER = struct.Struct('<4sBBHHddfH')  # 32 bytes
ENTRY = struct.Struct('<He')             # uint16 atom ID, IEEE-754 binary16
CRC = struct.Struct('<I')


def _stencil(y: list[float]) -> list[float]:
    return [(y[(i-1) % M] + y[(i+1) % M])/2 - y[i] for i in range(M)]


@lru_cache(maxsize=1)
def normalized_spatial_atoms() -> tuple[tuple[float, ...], ...]:
    """Create normalized 11 spatial channel atoms from the stated definitions."""
    twopi = 2.0 * math.pi
    x = [1.0 + A*math.cos(twopi*K*i/M) for i in range(M)]
    shedding = [x[i] - min(x[(i-1)%M], x[i], x[(i+1)%M]) for i in range(M)]
    stress = [0.5*((x[i]-x[(i-1)%M])**2 + (x[i]-x[(i+1)%M])**2) for i in range(M)]
    mask = [1.0 if v > THETA else 0.0 for v in stress]
    if sum(mask) != 81:
        raise ValueError('Independent reference mask failed its expected count')
    atoms = []
    for r in WITNESS:
        jhat = sum(shedding[i]*math.cos(twopi*r*i/M) for i in range(M))/M
        weighted = [mask[i]*jhat*(1.0 if r == 0 else 2.0*math.cos(twopi*r*i/M)) for i in range(M)]
        spatial = [v/M for v in _stencil(weighted)]
        norm = math.sqrt(sum(v*v for v in spatial))
        if not math.isfinite(norm) or norm <= 0:
            raise ValueError('Invalid independent channel norm')
        atoms.append(tuple(v/norm for v in spatial))
    return tuple(atoms)


def decode_lsh6(data: bytes) -> list[float]:
    data = bytes(data)
    if len(data) < HEADER.size + CRC.size:
        raise ValueError('Truncated LSH6 file')
    magic, version, flags, m, k, amp, theta, dc, count = HEADER.unpack_from(data)
    if (magic, version, flags, m, k, amp, theta) != (b'LSH6', 1, 0, M, K, A, THETA):
        raise ValueError('Unknown LSH6 version or model parameters')
    if not math.isfinite(dc) or count > M:
        raise ValueError('Invalid DC or atom count')
    expected_size = HEADER.size + count*ENTRY.size + CRC.size
    if len(data) != expected_size:
        raise ValueError('LSH6 payload length mismatch')
    crc_expected = CRC.unpack_from(data, len(data) - CRC.size)[0]
    if crc_expected != (zlib.crc32(data[:-CRC.size]) & 0xffffffff):
        raise ValueError('LSH6 CRC mismatch')
    base = normalized_spatial_atoms()
    result = [float(dc)] * M
    prev = -1
    for idx in range(count):
        atom_id, coefficient = ENTRY.unpack_from(data, HEADER.size + idx*ENTRY.size)
        if atom_id <= prev or atom_id >= N_ATOMS or not math.isfinite(coefficient):
            raise ValueError('Noncanonical atom ID or coefficient')
        prev = atom_id
        base_index, shift = divmod(atom_id, M)
        atom = base[base_index]
        for i in range(M):
            result[i] += coefficient*atom[(i-shift)%M]
    if not all(map(math.isfinite, result)):
        raise ValueError('Nonfinite decoded data')
    return result
