"""Independent Phase II baseline decoder."""
import struct
import zlib

HEADER = struct.Struct("<4sBBH")


def decode(blob):
    blob = bytes(blob)

    if len(blob) < HEADER.size + 4:
        raise ValueError("Truncated file")

    magic, version, mode, count = HEADER.unpack_from(blob)

    if (magic, version, count) != (b"P2B0", 1, 99):
        raise ValueError("Invalid header")

    if mode not in (1, 2, 3, 4):
        raise ValueError("Unknown mode")

    expected = struct.unpack("<I", blob[-4:])[0]
    actual = zlib.crc32(blob[:-4]) & 0xffffffff

    if expected != actual:
        raise ValueError("Checksum mismatch")

    payload = blob[HEADER.size:-4]

    if mode in (3, 4):
        payload = zlib.decompress(payload)

    if mode in (1, 3):
        if len(payload) != 198:
            raise ValueError("Wrong FP16 payload length")
        values = struct.unpack("<99e", payload)
    else:
        if len(payload) != 396:
            raise ValueError("Wrong FP32 payload length")
        values = struct.unpack("<99f", payload)

    return values
