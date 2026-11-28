"""Independent Phase II P3B decoder."""
import math
import struct
import zlib

import zstandard as zstd

N = 99
HDR = struct.Struct("<4sBBH")
THRESHOLD = 0.06


def transport(values, gated):
    u = list(values)
    flux = []

    for i in range(N):
        delta = u[i] - u[(i+1) % N]
        enabled = (
            abs(delta) > THRESHOLD
            if gated else True
        )
        flux.append(delta if enabled else 0.0)

    output = []

    for i in range(N):
        left = u[(i-1) % N]
        right = u[(i+1) % N]

        value = (
            u[i]
            - 0.08*(flux[i]-flux[(i-1) % N])
            + 0.01*(left-2*u[i]+right)
        )
        output.append(value)

    return output


def decode(blob):
    blob = bytes(blob)

    if len(blob) < HDR.size + 4:
        raise ValueError("Truncated file")

    magic, version, mode, count = HDR.unpack_from(blob)

    if (magic, version, count) != (b"P3B1", 1, N):
        raise ValueError("Unsupported header")

    if mode not in (0, 1, 2):
        raise ValueError("Invalid mode")

    expected = struct.unpack("<I", blob[-4:])[0]

    if (zlib.crc32(blob[:-4]) & 0xffffffff) != expected:
        raise ValueError("Checksum mismatch")

    payload = zstd.ZstdDecompressor().decompress(
        blob[HDR.size:-4],
        max_output_size=2*N
    )

    if len(payload) != 2*N:
        raise ValueError("Invalid latent length")

    latent = struct.unpack("<99e", payload)

    if not all(math.isfinite(x) for x in latent):
        raise ValueError("Nonfinite latent value")

    if mode == 0:
        result = list(latent)
    else:
        result = transport(latent, gated=(mode == 2))

    if not all(math.isfinite(x) for x in result):
        raise ValueError("Nonfinite reconstruction")

    return result
