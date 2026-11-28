#!/usr/bin/env bash
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
OUT="$HOME/lrsc_p2ac_verify/p2ac_l0_linux_result"
if [ ! -x "$PY" ]; then echo "Missing isolated P2AC Python venv: $PY" >&2; exit 1; fi
if [ -e "$OUT" ]; then echo "Output exists; refusing overwrite: $OUT" >&2; exit 1; fi
cd "$HERE"
"$PY" -B -m unittest discover -s tests -p 'test_p2ac.py' -v
"$PY" -B "$HERE/p2ac_cross_platform.py" --root "$ROOT" --out "$OUT"
echo 'P2AC-L0 LINUX CROSS-PLATFORM REPLAY COMPLETE; PREREGISTRATION OPEN'
