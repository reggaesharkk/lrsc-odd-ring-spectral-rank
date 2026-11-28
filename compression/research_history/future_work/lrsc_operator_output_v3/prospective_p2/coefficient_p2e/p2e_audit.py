"""V3-P2E: conditional coefficient predictability audit.

Existing P2C development streams only.
No new source data, full codec, or final evaluation.
"""
import csv
import hashlib
import json
import random
import struct
import zlib
from collections import defaultdict
from pathlib import Path

ROOT = Path(r"D:\2111")
P2C = ROOT / "results/lrsc_operator_output_v3/p2_candidate"
OUT = ROOT / "results/lrsc_operator_output_v3/p2e_coefficient_audit"

HEADER = struct.Struct("<4sBBH")
PERMUTATIONS = 128


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_run_stream(path):
    blob = path.read_bytes()

    if len(blob) < 13:
        raise ValueError("Truncated stream")

    magic, version, mode, length = HEADER.unpack_from(blob)

    if (magic, version, mode, length) != (
        b"L3C1", 1, 1, 99
    ):
        raise ValueError("Invalid run-format header")

    crc = struct.unpack("<I", blob[-4:])[0]

    if zlib.crc32(blob[:-4]) & 0xffffffff != crc:
        raise ValueError("CRC mismatch")

    payload = blob[8:-4]
    run_count = payload[0]
    run_bytes = payload[1:1+2*run_count]

    if len(run_bytes) != 2*run_count:
        raise ValueError("Truncated run metadata")

    widths = []
    positions = []

    for j in range(run_count):
        start = run_bytes[2*j]
        width = run_bytes[2*j+1]

        if start >= 99 or not 1 <= width <= 99:
            raise ValueError("Invalid run geometry")

        widths.append(width)
        positions.extend(
            (start+k) % 99 for k in range(width)
        )

    if len(set(positions)) != len(positions):
        raise ValueError("Overlapping runs")

    support = len(positions)
    value_bytes = payload[1+2*run_count:]

    if len(value_bytes) != 2*support:
        raise ValueError("Coefficient size mismatch")

    bits = struct.unpack(
        "<" + "H"*support, value_bytes
    )

    if len(blob) != 13+2*support+2*run_count:
        raise ValueError("Unexpected serialized size")

    return widths, bits, value_bytes


def xor_transform(bits, widths):
    encoded = []
    transitions = 0
    adjacent_pairs = 0
    offset = 0

    for width in widths:
        previous = None

        for value in bits[offset:offset+width]:
            if previous is None:
                encoded.append(value)
            else:
                delta = value ^ previous
                encoded.append(delta)
                transitions += delta.bit_count()
                adjacent_pairs += 1

            previous = value

        offset += width

    assert offset == len(bits)

    # Independent reverse operation for exact recovery.
    recovered = []
    offset = 0

    for width in widths:
        previous = 0

        for encoded_value in encoded[offset:offset+width]:
            value = encoded_value ^ previous
            recovered.append(value)
            previous = value

        offset += width

    assert tuple(recovered) == tuple(bits)

    blob = struct.pack(
        "<" + "H"*len(encoded), *encoded
    )

    return blob, transitions, adjacent_pairs


def main():
    cases_path = P2C/"p2c_cases.csv"

    with cases_path.open(
        newline="", encoding="utf-8-sig"
    ) as file:
        original = list(csv.DictReader(file))

    assert len(original) == 96

    results = []

    for row in original:
        if row["family"] == "lrsc_rough":
            continue

        index = int(row["index"])
        family = row["family"]

        assert family in (
            "lrsc_sparse", "generic_sparse"
        )

        path = P2C/"candidate_streams"/(
            f"{index:03d}_runs.l3c"
        )

        if sha(path).lower() != row["run_sha256"].lower():
            raise AssertionError("Original stream hash mismatch")

        widths, bits, original_bytes = read_run_stream(path)

        xor_bytes, actual_bits, pairs = xor_transform(
            bits, widths
        )

        generator = random.Random(20261121+index)

        null_bits = 0

        for _ in range(PERMUTATIONS):
            shuffled = list(bits)
            generator.shuffle(shuffled)

            _, permuted_bits, permuted_pairs = xor_transform(
                shuffled, widths
            )

            assert pairs == permuted_pairs
            null_bits += permuted_bits

        raw_payload_bytes = len(original_bytes)

        # Optimistic size estimate for a possible
        # future tagged XOR+zlib coefficient payload.
        # No P2E bitstream format exists yet.
        xor_zlib_bytes = (
            1 + len(zlib.compress(xor_bytes, level=9))
        )

        results.append({
            "index": index,
            "family": family,
            "support": len(bits),
            "runs": len(widths),
            "adjacent_pairs": pairs,
            "actual_transition_bits": actual_bits,
            "shuffled_mean_transition_bits": (
                null_bits/PERMUTATIONS
            ),
            "raw_coefficient_bytes": raw_payload_bytes,
            "optimistic_xor_zlib_bytes": xor_zlib_bytes,
            "potential_payload_saving": max(
                0, raw_payload_bytes-xor_zlib_bytes
            ),
        })

    assert len(results) == 64

    with (OUT/"p2e_cases.csv").open(
        "x", encoding="utf-8", newline=""
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(results[0])
        )
        writer.writeheader()
        writer.writerows(results)

    families = {}

    for family in (
        "lrsc_sparse", "generic_sparse"
    ):
        group = [
            r for r in results if r["family"] == family
        ]

        pairs = sum(r["adjacent_pairs"] for r in group)
        actual = sum(
            r["actual_transition_bits"] for r in group
        )
        null = sum(
            r["shuffled_mean_transition_bits"] for r in group
        )

        families[family] = {
            "cases": len(group),
            "support_values": sum(
                r["support"] for r in group
            ),
            "runs": sum(r["runs"] for r in group),
            "within_run_pairs": pairs,
            "actual_bits_per_pair": (
                actual/pairs if pairs else None
            ),
            "shuffled_bits_per_pair": (
                null/pairs if pairs else None
            ),
            "potential_xor_zlib_payload_wins": sum(
                r["potential_payload_saving"] > 0
                for r in group
            ),
            "optimistic_payload_savings_bytes": sum(
                r["potential_payload_saving"]
                for r in group
            ),
        }

    report = {
        "status": "V3_P2E_VALUE_DIAGNOSTIC_NOT_CODEC",
        "development_cases": len(results),
        "final_cases_evaluated": 0,
        "permutations_per_case": PERMUTATIONS,
        "source_sha256": sha(Path(__file__)),
        "p2c_cases_sha256": sha(cases_path),
        "families": families,
        "limitations": [
            "No new P2E bitstream or standalone decoder",
            "XOR+zlib sizes are optimistic payload estimates",
            "No additional mode-selection or dispatch cost",
            "Coefficient shuffling is a matched-order null, not an independent signal-generation experiment",
            "LRSC specificity cannot be concluded from this test"
        ],
    }

    (OUT/"p2e_summary.json").write_text(
        json.dumps(report, indent=2)+"\n",
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2))
    print("\nPASS: P2E COEFFICIENT AUDIT")
    print("Final holdout evaluated: 0")
    print("Codec candidate: NOT FROZEN")


if __name__ == "__main__":
    main()
