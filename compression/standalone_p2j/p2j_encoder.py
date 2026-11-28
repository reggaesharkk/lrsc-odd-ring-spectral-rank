"""P2J v1 locked two-candidate policy, using hashed frozen P2B/P2C encoders.

This module does not implement a new sparse encoder. It delegates exclusively
P2C index mode 0 to frozen P2C and dense/fallback framing to frozen P2B.
Candidate acceptance uses only output y plus an independent P2J decoder.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np
from p2j_metric import relative_l2, TOL, N
from p2j_decoder import decode


@dataclass(frozen=True)
class Selection:
    blob: bytes
    mode: str
    error: float
    priority: int


class Encoder:
    # Numeric tie order recovers P2H's lexicographic P2B-before-P2C behavior.
    MODES = {'P2B:dense_fp16_zlib': 0, 'P2C:index': 1,
             'P2B:dense_fp32_raw': 2, 'P2B:dense_fp64_raw': 3}

    def __init__(self, root: Path):
        root = Path(root)
        base = root/'future_work/lrsc_operator_output_v3/prospective_p2/baseline_p2b'
        sparse = root/'future_work/lrsc_operator_output_v3/prospective_p2/candidate_p2c'
        summaries = root/'results/lrsc_operator_output_v3'
        b = json.loads((summaries/'p2_baselines/p2b_summary.json').read_text(encoding='utf-8-sig'))
        c = json.loads((summaries/'p2_candidate/p2c_summary.json').read_text(encoding='utf-8-sig'))
        if b['new_final_cases_evaluated'] != 0 or c['final_cases_evaluated'] != 0:
            raise RuntimeError('Unexpected historical final-test scope')
        self.identity = []
        for path, hash_expected in (
            (base/'v3p2b_benchmark.py', b['source_sha256']),
            (base/'v3p2b_decoder.py', b['decoder_sha256']),
            (sparse/'p2c_benchmark.py', c['source_sha256']),
            (sparse/'p2c_decoder.py', c['decoder_sha256']),
        ):
            if not path.is_file():
                raise RuntimeError('Missing frozen source: ' + str(path))
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest.lower() != hash_expected.lower():
                raise RuntimeError('Frozen source SHA256 mismatch: ' + str(path))
            self.identity.append(dict(path=str(path), sha256=digest))
        # Keep older source files byte-for-byte untouched (including pycache).
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(base))
        sys.path.insert(0, str(sparse))
        import v3p2b_benchmark as p2b
        import p2c_benchmark as p2c
        self.p2b = p2b
        self.p2c = p2c

    def _validate(self, y: np.ndarray, blob: bytes | None, label: str) -> Selection | None:
        if blob is None:
            return None
        try:
            blob = bytes(blob)
            if label.startswith('P2C:') and not blob.startswith(b'L3C1'):
                return None
            if label.startswith('P2B:') and not blob.startswith(b'P2B1'):
                return None
            reconstructed = decode(blob)
            error = relative_l2(y, reconstructed)
        except (ValueError, TypeError, OverflowError, struct.error):
            return None
        if not math.isfinite(error) or error > TOL:
            return None
        return Selection(blob, label, error, self.MODES[label])

    def _dense(self, y: np.ndarray, precision: int, compression: int, name: str) -> Selection | None:
        try:
            payload = self.p2b.pack_float(y, precision)
            blob = self.p2b.make_blob(0, precision, compression, payload)
        except (OverflowError, ValueError, struct.error, FloatingPointError):
            return None
        return self._validate(y, blob, name)

    def encode(self, values) -> Selection:
        y = np.asarray(values, dtype=np.float64)
        if y.shape != (N,) or not bool(np.isfinite(y).all()):
            raise ValueError('P2J requires 99 finite FP64 samples')
        # A: EXACT P2C mode 0. Never substitute P2B sparse-preimage mode.
        try:
            sparse = self.p2c.encode(y, 0)
        except (OverflowError, ValueError, struct.error, FloatingPointError):
            sparse = None
        candidates = []
        a = self._validate(y, sparse, 'P2C:index')
        if a is not None:
            candidates.append(a)
        b = self._dense(y, 2, 1, 'P2B:dense_fp16_zlib')
        if b is not None:
            candidates.append(b)
        if candidates:
            return min(candidates, key=lambda x:(len(x.blob), x.priority))
        c = self._dense(y, 4, 0, 'P2B:dense_fp32_raw')
        if c is not None:
            return c
        d = self._dense(y, 8, 0, 'P2B:dense_fp64_raw')
        if d is None:
            raise RuntimeError('Even exact FP64 fallback failed; refusing output')
        # Bit-preservation includes the sign of zeros and subnormal samples.
        packed_input = self.p2b.pack_float(y, 8)
        if d.blob[10:-4] != packed_input:
            raise RuntimeError('Raw64 bit preservation failed')
        return d
