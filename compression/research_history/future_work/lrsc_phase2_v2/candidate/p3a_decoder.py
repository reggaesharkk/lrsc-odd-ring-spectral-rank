"""Independent P3A reference decoder.

Standard-library binary parsing; uses Zstandard only
to decompress the residual byte stream.
"""
import math
import struct
import zlib

import zstandard as zstd

HEADER = struct.Struct("<4sBBH")
N = 99
THRESHOLD = 0.06


def decode(blob):
    blob = bytes(blob)

    if len(blob) < 16:
        raise ValueError("Truncated file")

    magic, version, mode, count = HEADER.unpack_from(blob)

    if magic != b"P3L1" or version != 1:
        raise ValueError("Invalid format")

    if mode not in (0, 1) or count != N:
        raise ValueError("Invalid mode or signal length")

    expected_crc = struct.unpack("<I", blob[-4:])[0]

    if (zlib.crc32(blob[:-4]) & 0xffffffff) != expected_crc:
        raise ValueError("Checksum mismatch")

    prefix = blob[8:12]
    compressed = blob[12:-4]

    residual = zstd.ZstdDecompressor().decompress(
        compressed,
        max_output_size=194
    )

    if len(residual) != 194:
        raise ValueError("Incorrect residual length")

    values = list(struct.unpack("<2e", prefix))
    residuals = struct.unpack("<97H", residual)

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Invalid initial samples")

    for encoded_residual in residuals:
        a, b = values[-1], values[-2]

        # mode 0: always linear
        # mode 1: threshold-gated linear/hold
        linear = (
            mode == 0 or abs(a-b) > THRESHOLD
        )

        predictor = 2*a-b if linear else a

        predictor_bits = struct.unpack(
            "<H", struct.pack("<e", predictor)
        )[0]

        sample_bits = predictor_bits ^ encoded_residual

        sample = struct.unpack(
            "<e", struct.pack("<H", sample_bits)
        )[0]

        if not math.isfinite(sample):
            raise ValueError("Nonfinite reconstruction")

        values.append(sample)

    if len(values) != N:
        raise ValueError("Incorrect output length")

    return values
