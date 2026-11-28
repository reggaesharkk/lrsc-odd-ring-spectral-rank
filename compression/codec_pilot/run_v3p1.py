"""V3-P1 historical development pilot: actual byte streams, not a final study."""
import argparse
import csv
import hashlib
import json
import math
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
import zstandard as zstd

from v3p1_decoder import decode, HEADER, M

TOL = 0.001
THETA = 0.08
MODES = {0: 'zero', 1: 'sparse_output', 2: 'sparse_preimage',
         3: 'raw', 4: 'zstd', 5: 'zlib'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_to_output(x):
    left = np.roll(x, 1)
    right = np.roll(x, -1)
    j = x - np.minimum(np.minimum(left, x), right)
    stress = 0.5 * ((x-left)**2 + (x-right)**2)
    z = j * (stress > THETA)
    return 0.5 * (np.roll(z, 1) + np.roll(z, -1)) - z


def invert_from_y_only(y):
    q = np.arange(M)
    eigen = np.cos(2*np.pi*q/M) - 1
    coeff = np.zeros(M, dtype=complex)
    coeff[1:] = np.fft.fft(y)[1:] / eigen[1:]
    centered = np.fft.ifft(coeff).real
    z = centered - np.median(centered)
    return z


def encode(y, mode, width):
    if mode == 0:
        if np.any(y != 0) or width != 0:
            return None
        payload, count = b'', 0
    elif width not in (2, 4):
        raise ValueError('Invalid precision')
    else:
        values = invert_from_y_only(y) if mode == 2 else y
        if not np.isfinite(values).all():
            return None
        if width == 2 and float(np.max(np.abs(values))) > 65504:
            return None
        number_fmt = '<e' if width == 2 else '<f'
        if mode in (1, 2):
            threshold = 1e-10 * max(1, float(np.max(np.abs(values))))
            indices = np.flatnonzero(np.abs(values) > threshold)
            payload = bytearray()
            try:
                for i in indices:
                    payload.append(int(i))
                    payload.extend(struct.pack(number_fmt, float(values[i])))
            except (OverflowError, struct.error):
                return None
            payload, count = bytes(payload), len(indices)
        else:
            try:
                raw = struct.pack('<99' + ('e' if width == 2 else 'f'), *map(float, y))
            except (OverflowError, struct.error):
                return None
            count = M
            if mode == 3:
                payload = raw
            elif mode == 4:
                payload = zstd.ZstdCompressor(level=9).compress(raw)
            elif mode == 5:
                payload = zlib.compress(raw, level=9)
            else:
                raise ValueError('Invalid mode')
    body = HEADER.pack(b'LRO1', 1, mode, width, count) + payload
    return body + struct.pack('<I', zlib.crc32(body) & 0xffffffff)


def relative_error(x, y):
    norm = float(np.linalg.norm(x))
    diff = float(np.linalg.norm(x-y))
    return diff / norm if norm else (0.0 if diff == 0 else math.inf)


def main(root, out):
    root, out = Path(root), Path(out)
    if out.exists():
        raise RuntimeError('Output directory already exists; refusing overwrite')
    data_path = root/'results/phase2_v2/p1/development_windows_v2.npy'
    index_path = root/'results/phase2_v2/p1/development_index_v2.json'
    p0_path = root/'results/lrsc_operator_output_v3/p0/stencil_cases.csv'
    idx = json.loads(index_path.read_text(encoding='utf-8-sig'))
    if sha(data_path).lower() != idx['data_sha256'].lower():
        raise AssertionError('Frozen development data SHA256 mismatch')
    data = np.load(data_path, allow_pickle=False)
    with p0_path.open(encoding='utf-8-sig', newline='') as f:
        p0 = list(csv.DictReader(f))
    assert data.shape == (96, M) and len(p0) == len(idx['rows']) == 96
    out.mkdir(parents=True, exist_ok=False)
    streams = out/'winner_streams'
    streams.mkdir()
    rows = []
    for n, x in enumerate(data):
        meta, old = idx['rows'][n], p0[n]
        assert meta['index'] == n == int(old['index'])
        assert meta['family'] == old['family']
        y = source_to_output(x)
        nonzero = float(np.linalg.norm(y)) > 1e-12
        assert nonzero == (old['nonzero_target'].lower() == 'true')
        candidates = []
        for mode in MODES:
            for width in ((0,) if mode == 0 else (2, 4)):
                blob = encode(y, mode, width)
                if blob is None:
                    continue
                reconstructed = np.asarray(decode(blob), dtype=np.float64)
                err = relative_error(y, reconstructed)
                if not np.isfinite(err) or err > TOL:
                    continue
                damaged = bytearray(blob)
                damaged[-1] ^= 1
                try:
                    decode(damaged)
                except ValueError:
                    pass
                else:
                    raise AssertionError('Corruption accepted')
                candidates.append((len(blob), mode, width, err, blob))
        direct = [item for item in candidates if item[1] != 2]
        preimages = [item for item in candidates if item[1] == 2]
        if not direct:
            raise AssertionError(f'No passing direct baseline for window {n}')
        direct_best = min(direct)
        pre_best = min(preimages) if preimages else None
        winner = min(candidates)
        path = streams/f'{n:03d}.lro'
        with path.open('xb') as f:
            f.write(winner[4])
        if relative_error(y, np.asarray(decode(path.read_bytes()))) > TOL:
            raise AssertionError('Persisted winner failed independent decode')
        rows.append({
            'index': n, 'family': meta['family'], 'seed': meta['seed'],
            'step': meta['step'], 'nonzero_target': nonzero,
            'direct_baseline_bytes': direct_best[0],
            'preimage_bytes': pre_best[0] if pre_best else '',
            'best_with_preimage_bytes': winner[0],
            'additional_preimage_saving_bytes': direct_best[0] - winner[0],
            'winner_mode': MODES[winner[1]], 'winner_precision_bytes': winner[2],
            'winner_error': winner[3], 'winner_sha256': sha(path),
            'candidate_bytes': json.dumps({
                f'{MODES[item[1]]}_fp{item[2]*8}': item[0] for item in candidates
            }, sort_keys=True),
        })
    with (out/'p1_cases.csv').open('x', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    active = [r for r in rows if r['nonzero_target']]
    zero = [r for r in rows if not r['nonzero_target']]
    assert len(active) == 12 and len(zero) == 84
    report = {
        'status': 'V3_P1_HISTORICAL_BITSTREAM_PILOT_NOT_PROSPECTIVE',
        'historical_cases': 96, 'nonzero_outputs': len(active),
        'zero_outputs': len(zero), 'new_final_test_cases': 0,
        'tolerance': TOL, 'source_blind_preimage': True,
        'actual_full_bitstreams': True,
        'independent_decoder': 'v3p1_decoder.py',
        'nonzero_direct_total_bytes': sum(r['direct_baseline_bytes'] for r in active),
        'nonzero_with_preimage_total_bytes': sum(r['best_with_preimage_bytes'] for r in active),
        'nonzero_additional_preimage_savings_bytes': sum(r['additional_preimage_saving_bytes'] for r in active),
        'nonzero_preimage_strict_wins': sum(r['additional_preimage_saving_bytes'] > 0 for r in active),
        'zero_total_bytes': sum(r['best_with_preimage_bytes'] for r in zero),
        'nonzero_winner_counts': dict(Counter(r['winner_mode'] for r in active)),
        'historical_data_sha256': sha(data_path),
        'p0_cases_sha256': sha(p0_path),
        'encoder_runner_sha256': sha(Path(__file__)),
        'decoder_sha256': sha(Path(__file__).with_name('v3p1_decoder.py')),
        'limitations': [
            'Only 12 nonzero historical cases; these are not independent validation data',
            'No prospective nondegenerate data or final evaluation',
            'Sparse preimage coding is a generic Laplacian representation, not LRSC-exclusive',
            '99-sample fixed public size; codec codebook implementation not charged as deployment cost',
        ],
    }
    (out/'p1_summary.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    print('PASS: 96 PERSISTED REAL BITSTREAMS VERIFIED')
    print('FINAL HOLDOUT: NOT GENERATED')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    try:
        main(args.root, args.out)
    except Exception as exc:
        print(f'FAILED: {type(exc).__name__}: {exc}', file=sys.stderr)
        sys.exit(1)
