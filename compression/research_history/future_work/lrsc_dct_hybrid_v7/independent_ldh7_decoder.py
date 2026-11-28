"""Reference LDH7 decoder (Python standard library only).

Separate from the encoder, without NumPy, the project code, or files on D:.
Fixed experiment M=99, k=49, A=0.5, theta=0.08. No formal certification.
"""
from __future__ import annotations

import math
import struct
import zlib
from functools import lru_cache

N = 99
K = 49
A = 0.5
THETA = 0.08
WITNESS = (0, 1, 3, 42, 43, 44, 45, 46, 47, 48, 49)
MAGIC = b"LDH7"
HEADER = struct.Struct('<4sBBHHddfBB')  # 32 bytes, includes model even for DCT-only
DCT_ENTRY = struct.Struct('<Be')  # frequency 1..98, FP16 amplitude
LRSC_ENTRY = struct.Struct('<He')  # atom index 0..1088, FP16 amplitude
CRC = struct.Struct('<I')
DCT_ONLY_HEADER = struct.Struct('<4sBBfB')  # 11 bytes: DCT7, version, n=99, DC, count


@lru_cache(maxsize=1)
def spatial_lrsc_atoms() -> tuple[tuple[float, ...], ...]:
    """Regenerate normalized LRSC witness atoms from direct real-space formulas."""
    tau = 2 * math.pi
    x = [1 + A * math.cos(tau * K * i / N) for i in range(N)]
    j = [x[i] - min(x[(i-1) % N], x[i], x[(i+1) % N]) for i in range(N)]
    s = [0.5 * ((x[i] - x[(i-1) % N])**2 + (x[i] - x[(i+1) % N])**2) for i in range(N)]
    mask = [1.0 if p > THETA else 0.0 for p in s]
    if sum(mask) != 81:
        raise ValueError("Unexpected reference mask")
    atoms = []
    for freq in WITNESS:
        j_hat = sum(j[i] * math.cos(tau * freq * i / N) for i in range(N)) / N
        w = [mask[i] * j_hat * (1 if freq == 0 else 2 * math.cos(tau * freq * i / N)) for i in range(N)]
        d = [((w[(i-1) % N] + w[(i+1) % N])/2 - w[i])/N for i in range(N)]
        norm = math.sqrt(sum(x*x for x in d))
        if not math.isfinite(norm) or norm <= 0:
            raise ValueError("Invalid reference atom")
        atoms.append(tuple(v/norm for v in d))
    return tuple(atoms)


def decode_ldh7(data: bytes) -> list[float]:
    data = bytes(data)
    if len(data) < HEADER.size + CRC.size:
        raise ValueError("Truncated file")
    magic, version, flags, n, k, amp, theta, dc, nd, nl = HEADER.unpack_from(data)
    if (magic, version, flags, n, k, amp, theta) != (MAGIC, 1, 0, N, K, A, THETA):
        raise ValueError("Unknown model or format")
    if not math.isfinite(dc) or nd > N-1 or nl > 48:
        raise ValueError("Invalid counts/DC")
    expected_length = HEADER.size + nd * DCT_ENTRY.size + nl * LRSC_ENTRY.size + CRC.size
    if len(data) != expected_length:
        raise ValueError("Length mismatch")
    if (zlib.crc32(data[:-4]) & 0xffffffff) != CRC.unpack_from(data, len(data)-4)[0]:
        raise ValueError("CRC32 mismatch")
    result = [float(dc)] * N
    off = HEADER.size
    prev = 0
    for _ in range(nd):
        freq, amp16 = DCT_ENTRY.unpack_from(data, off)
        off += DCT_ENTRY.size
        if freq <= prev or freq >= N or not math.isfinite(amp16):
            raise ValueError("Noncanonical DCT coefficient")
        prev = freq
        alpha = math.sqrt(2/N)
        for i in range(N):
            result[i] += amp16 * alpha * math.cos(math.pi * freq * (i+0.5)/N)
    prev = -1
    base = spatial_lrsc_atoms() if nl else ()
    for _ in range(nl):
        atom_id, amp16 = LRSC_ENTRY.unpack_from(data, off)
        off += LRSC_ENTRY.size
        if atom_id <= prev or atom_id >= len(WITNESS)*N or not math.isfinite(amp16):
            raise ValueError("Noncanonical LRSC coefficient")
        prev = atom_id
        base_idx, shift = divmod(atom_id, N)
        atom = base[base_idx]
        for i in range(N):
            result[i] += amp16 * atom[(i-shift) % N]
    if not all(map(math.isfinite, result)):
        raise ValueError("Nonfinite decoded result")
    return result


def decode_dct7(data: bytes) -> list[float]:
    """Independent compact DCT-only decoder: no unnecessary LRSC parameters."""
    data = bytes(data)
    if len(data) < DCT_ONLY_HEADER.size + CRC.size:
        raise ValueError("Truncated DCT7")
    magic, version, count, dc, nd = DCT_ONLY_HEADER.unpack_from(data)
    if (magic, version, count) != (b"DCT7", 1, N):
        raise ValueError("Invalid DCT7 header")
    if not math.isfinite(dc) or nd >= N:
        raise ValueError("Invalid DCT7 coefficient count/DC")
    if len(data) != DCT_ONLY_HEADER.size + nd * DCT_ENTRY.size + CRC.size:
        raise ValueError("Wrong DCT7 payload size")
    if (zlib.crc32(data[:-4]) & 0xffffffff) != CRC.unpack_from(data, len(data)-4)[0]:
        raise ValueError("DCT7 CRC32 mismatch")
    out = [float(dc)] * N
    prev = 0
    for row in range(nd):
        freq, coeff = DCT_ENTRY.unpack_from(data, DCT_ONLY_HEADER.size + row*DCT_ENTRY.size)
        if freq <= prev or freq >= N or not math.isfinite(coeff):
            raise ValueError("Noncanonical DCT7 coefficient")
        prev=freq
        alpha=math.sqrt(2/N)
        for i in range(N):
            out[i] += coeff*alpha*math.cos(math.pi*freq*(i+0.5)/N)
    return out
