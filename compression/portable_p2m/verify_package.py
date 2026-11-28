"""Strict SHA256SUMS verification: rejects missing/unlisted/duplicate files."""
from __future__ import annotations
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
MANIFEST=ROOT/'SHA256SUMS.txt'


def main():
    hashes={}
    for line in MANIFEST.read_text(encoding='utf-8').splitlines():
        if not line or len(line)<67 or line[64:66]!='  ':
            raise RuntimeError('Invalid manifest entry')
        h=line[:64]
        name=line[66:]
        if len(h)!=64 or not all(c in '0123456789abcdef' for c in h):
            raise RuntimeError('Invalid SHA256 token')
        rel=Path(name)
        if rel.is_absolute() or '..' in rel.parts or '\\' in name or name in hashes:
            raise RuntimeError('Unsafe or duplicate manifest path')
        hashes[name]=h
    actual_files={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file()
                  and p.name != 'SHA256SUMS.txt' and '__pycache__' not in p.parts}
    if actual_files != set(hashes):
        raise RuntimeError('Missing or unexpected package files: '+str(sorted(actual_files ^ set(hashes))))
    for name,digest in hashes.items():
        content=(ROOT/name).read_bytes()
        if hashlib.sha256(content).hexdigest()!=digest:
            raise RuntimeError('Package source/fixture SHA256 mismatch: '+name)
    count=len(list((ROOT/'reference/winner_streams').glob('*.bin')))
    if count!=142:
        raise RuntimeError('Expected 142 P2J reference vectors')
    print(f'P2M PACKAGE HASHES VERIFIED: {len(hashes)}/{len(hashes)}; 142 reference bitstreams')


if __name__=='__main__':
    try:
        main()
    except Exception as e:
        print('P2M PACKAGE VERIFICATION FAILED:',e,file=sys.stderr)
        raise SystemExit(1)
