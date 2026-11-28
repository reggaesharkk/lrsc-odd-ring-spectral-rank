"""V3-P2C reference decoder. No encoder import."""
import math
import struct
import zlib

N = 99
HEADER = struct.Struct("<4sBBH")


def decode(blob):
    blob = bytes(blob)

    if len(blob) < 13:
        raise ValueError("Truncated file")

    magic, version, mode, length = HEADER.unpack_from(blob)

    if (magic, version, length) != (b"L3C1", 1, N):
        raise ValueError("Invalid file header")

    if mode not in (0, 1):
        raise ValueError("Invalid mode")

    expected_crc = struct.unpack("<I", blob[-4:])[0]

    if (zlib.crc32(blob[:-4]) & 0xffffffff) != expected_crc:
        raise ValueError("CRC mismatch")

    payload = blob[8:-4]
    count = payload[0]

    if mode == 0:
        if len(payload) != 1 + 3*count:
            raise ValueError("Invalid index payload")

        positions = list(payload[1:1+count])

        if (positions != sorted(set(positions))
                or any(p >= N for p in positions)):
            raise ValueError("Invalid sparse positions")

        coefficient_data = payload[1+count:]

    else:
        if len(payload) < 1+2*count:
            raise ValueError("Invalid run header")

        positions = []
        runs = payload[1:1+2*count]

        for r in range(count):
            start = runs[2*r]
            width = runs[2*r+1]

            if start >= N or width == 0 or width > N:
                raise ValueError("Invalid run")

            positions.extend(
                (start+j) % N for j in range(width)
            )

        if len(set(positions)) != len(positions):
            raise ValueError("Overlapping runs")

        coefficient_data = payload[1+2*count:]

        if len(coefficient_data) != 2*len(positions):
            raise ValueError("Invalid coefficient length")

    if len(coefficient_data) != 2*len(positions):
        raise ValueError("Invalid coefficient payload")

    values = struct.unpack(
        "<" + str(len(positions)) + "e",
        coefficient_data
    )

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Nonfinite coefficient")

    z = [0.0]*N

    for position, value in zip(positions, values):
        z[position] = value

    return [
        0.5*(z[(i-1) % N]+z[(i+1) % N])-z[i]
        for i in range(N)
    ]
