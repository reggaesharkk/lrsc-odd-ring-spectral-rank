"""Independent LRC1, FFT2, and R16B reference decoder.

Uses Python standard library only, including direct spatial
LRSC reconstruction rather than importing the encoder's FFT code.
"""
import math
import struct
import zlib
from functools import lru_cache

M = 99
TAU = 2 * math.pi


def stencil(values):
    return [
        (values[(i-1) % M] + values[(i+1) % M]) / 2
        - values[i]
        for i in range(M)
    ]


@lru_cache(maxsize=1)
def model():
    x = [1 + 0.5 * math.cos(TAU*49*i/M)
         for i in range(M)]

    j = [
        x[i] - min(x[(i-1) % M], x[i], x[(i+1) % M])
        for i in range(M)
    ]

    stress = [
        0.5 * (
            (x[i]-x[(i-1) % M])**2
            + (x[i]-x[(i+1) % M])**2
        )
        for i in range(M)
    ]

    mask = [float(s > 0.08) for s in stress]
    assert sum(mask) == 81

    target = [
        a/M for a in stencil(
            [mask[i]*j[i] for i in range(M)]
        )
    ]

    jhat = [
        sum(
            j[i]*math.cos(TAU*r*i/M)
            for i in range(M)
        ) / M
        for r in range(50)
    ]

    columns = []
    for r in range(50):
        w = [
            mask[i] * jhat[r] * (
                1 if r == 0 else
                2*math.cos(TAU*r*i/M)
            )
            for i in range(M)
        ]
        columns.append([a/M for a in stencil(w)])

    return target, columns


def decode(data):
    data = bytes(data)

    if len(data) < 12:
        raise ValueError("File too short")

    expected = struct.unpack("<I", data[-4:])[0]

    if zlib.crc32(data[:-4]) & 0xffffffff != expected:
        raise ValueError("Checksum mismatch")

    magic = data[:4]

    if magic == b"LRC1":
        fmt = "<4sBBHHdd"
        size = struct.calcsize(fmt)

        if len(data) < size+4:
            raise ValueError("Truncated LRC1")

        _, version, mode, m, k, a, theta = (
            struct.unpack_from(fmt, data)
        )

        if (version, m, k, a, theta) != (
            1, 99, 49, 0.5, 0.08
        ):
            raise ValueError("Unsupported model")

        payload = data[size:-4]

        if mode == 1:
            if payload:
                raise ValueError("Invalid model payload")
            return model()[0]

        if mode == 2:
            if len(payload) < 7:
                raise ValueError("Missing bitmap")

            bitmap = int.from_bytes(
                payload[:7], "little"
            )

            if bitmap >> 50:
                raise ValueError("Invalid bitmap")

            indices = [
                i for i in range(50)
                if bitmap & (1 << i)
            ]

            if not indices or len(payload) != (
                7 + 2*len(indices)
            ):
                raise ValueError("Invalid coefficient count")

            coefficients = struct.unpack(
                "<" + "e"*len(indices),
                payload[7:]
            )

            _, columns = model()

            return [
                sum(
                    coefficients[t]*columns[index][i]
                    for t, index in enumerate(indices)
                )
                for i in range(M)
            ]

        if mode == 4:
            payload = zlib.decompress(payload)
            mode = 3

        if mode == 3:
            if len(payload) != 4*M:
                raise ValueError("Invalid FP32 data")
            return list(struct.unpack("<99f", payload))

        if mode == 5:
            if len(payload) != 8*M:
                raise ValueError("Invalid FP64 data")
            return list(struct.unpack("<99d", payload))

        raise ValueError("Unknown LRC1 mode")

    if magic == b"FFT2":
        if len(data) < 17:
            raise ValueError("Truncated FFT2")

        _, count = struct.unpack_from("<4sH", data)

        if count != M:
            raise ValueError("Wrong signal length")

        bitmap = int.from_bytes(data[6:13], "little")

        if bitmap >> 50:
            raise ValueError("Invalid FFT bitmap")

        indices = [
            i for i in range(50)
            if bitmap & (1 << i)
        ]

        payload = data[13:-4]

        if len(payload) != 4*len(indices):
            raise ValueError("Invalid FFT payload")

        pairs = [
            struct.unpack_from("<ee", payload, 4*i)
            for i in range(len(indices))
        ]

        result = []

        for n in range(M):
            value = 0.0

            for r, (real, imag) in zip(indices, pairs):
                if r == 0:
                    value += real
                else:
                    angle = TAU*r*n/M
                    value += 2*(
                        real*math.cos(angle)
                        - imag*math.sin(angle)
                    )

            result.append(value)

        return result

    if magic == b"R16B":
        if len(data) < 12:
            raise ValueError("Truncated R16B")

        _, version, mode, count = (
            struct.unpack_from("<4sBBH", data)
        )

        if version != 1 or count != M:
            raise ValueError("Unsupported FP16 file")

        payload = data[8:-4]

        if mode == 2:
            payload = zlib.decompress(payload)
        elif mode != 1:
            raise ValueError("Unknown FP16 mode")

        if len(payload) != 2*M:
            raise ValueError("Invalid FP16 data length")

        return list(struct.unpack("<99e", payload))

    raise ValueError("Unknown format")
