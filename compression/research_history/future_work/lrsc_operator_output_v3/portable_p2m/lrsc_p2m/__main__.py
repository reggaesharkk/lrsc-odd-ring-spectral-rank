"""Basic standalone CLI. Input and output are NumPy .npy vectors (99 float64)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np
from .encoder import Encoder
from .decoder import decode


def main() -> int:
    parser = argparse.ArgumentParser(description='P2M generic 99-sample operator-output codec')
    sub = parser.add_subparsers(dest='action', required=True)
    for cmd in ('encode', 'decode'):
        p = sub.add_parser(cmd)
        p.add_argument('input', type=Path)
        p.add_argument('output', type=Path)
    args = parser.parse_args()
    if not args.output.parent.is_dir() or args.output.exists():
        parser.error('Output parent missing or output already exists; refusing overwrite')
    if args.action == 'encode':
        with args.input.open('rb') as f:
            source = np.load(f, allow_pickle=False)
        selection = Encoder().encode(source)
        with args.output.open('xb') as f:
            f.write(selection.blob)
        print(json.dumps({'mode': selection.mode,
                          'serialized_bytes': len(selection.blob),
                          'relative_l2': selection.error}))
    else:
        decoded = np.asarray(decode(args.input.read_bytes()), dtype='<f8')
        with args.output.open('xb') as f:
            np.save(f, decoded, allow_pickle=False)
        print(json.dumps({'decoded_samples': len(decoded), 'dtype': 'float64'}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
