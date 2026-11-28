#!/usr/bin/env bash
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
OUT="$HOME/lrsc_p2ac_verify/p2ac_i3_p1_linux_review"
if [[ ! -x "$PY" ]]; then echo "Missing Ubuntu Python: $PY" >&2; exit 2; fi
if [[ -e "$OUT" || -L "$OUT" ]]; then echo "I3-P1 output exists, refusing overwrite: $OUT" >&2; exit 2; fi
"$PY" -B "$HERE/i3_p1_gate.py" --root "$ROOT" --package "$HERE" --out "$OUT"
echo 'I3-P1 UBUNTU LOCAL TLS COMPLETE — NO PUBLIC ACQUISITION'
