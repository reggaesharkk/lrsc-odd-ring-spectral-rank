"""Independent decoder for Phase II transform and Zstd formats."""
import math
import struct
import zlib

N = 99
SQRT2 = math.sqrt(2.0)
HDR = struct.Struct("<4sBBHH")
ZHD = struct.Struct("<4sBBH")


def decode(blob):
    blob = bytes(blob)
    if len(blob) < 12:
        raise ValueError("Truncated file")

    crc = struct.unpack("<I", blob[-4:])[0]
    if zlib.crc32(blob[:-4]) & 0xffffffff != crc:
        raise ValueError("CRC mismatch")

    magic = blob[:4]

    if magic == b"P2Z1":
        if len(blob) < ZHD.size + 4:
            raise ValueError("Truncated Zstandard header")
        _, version, mode, count = ZHD.unpack_from(blob)
        if version != 1 or count != N or mode not in (4, 5):
            raise ValueError("Unsupported Zstandard header")

        import zstandard as zstd

        raw = zstd.ZstdDecompressor().decompress(
            blob[ZHD.size:-4],
            max_output_size=396
        )
        fmt = "<99e" if mode == 4 else "<99f"
        expected = 198 if mode == 4 else 396

        if len(raw) != expected:
            raise ValueError("Wrong decompressed size")

        values = list(struct.unpack(fmt, raw))
        if not all(math.isfinite(v) for v in values):
            raise ValueError("Nonfinite decoded value")
        return values

    if magic != b"P2T1":
        raise ValueError("Unknown format")

    if len(blob) < HDR.size + 4:
        raise ValueError("Truncated transform header")

    _, version, mode, count, k = HDR.unpack_from(blob)

    if version != 1 or count != N or mode not in (1, 2, 3):
        raise ValueError("Unsupported transform header")

    max_index = 50 if mode == 1 else (99 if mode == 2 else 128)
    width = 5 if mode == 1 else 3
    payload = blob[HDR.size:-4]

    if k > max_index or len(payload) != k * width:
        raise ValueError("Invalid coefficient count")

    coefficients = {}
    previous = -1

    for i in range(k):
        offset = i * width
        if mode == 1:
            index, real, imag = struct.unpack_from(
                "<Bee", payload, offset
            )
            value = complex(real, imag)
            finite = math.isfinite(real) and math.isfinite(imag)
        else:
            index, value = struct.unpack_from(
                "<Be", payload, offset
            )
            finite = math.isfinite(value)

        if not finite or index <= previous or index >= max_index:
            raise ValueError("Noncanonical or invalid coefficient")

        coefficients[index] = value
        previous = index

    if mode == 1:
        output = []
        for n in range(N):
            value = coefficients.get(0, 0j).real
            for f, c in coefficients.items():
                if f == 0:
                    continue
                angle = 2 * math.pi * f * n / N
                value += 2 * (
                    c.real * math.cos(angle)
                    - c.imag * math.sin(angle)
                )
            output.append(value)
        return output

    if mode == 2:
        output = []
        for n in range(N):
            value = 0.0
            for f, c in coefficients.items():
                scale = math.sqrt((1 if f == 0 else 2) / N)
                value += scale * c * math.cos(
                    math.pi * (n + 0.5) * f / N
                )
            output.append(value)
        return output

    # Haar transform on 128 entries. First 99 are signal samples.
    values = [coefficients.get(i, 0.0) for i in range(128)]

    length = 1
    while length < 128:
        reconstructed = [0.0] * (length * 2)
        for i in range(length):
            a = values[i]
            d = values[length + i]
            reconstructed[2*i] = (a + d) / SQRT2
            reconstructed[2*i+1] = (a - d) / SQRT2
        values[:2*length] = reconstructed
        length *= 2

    return values[:N]
