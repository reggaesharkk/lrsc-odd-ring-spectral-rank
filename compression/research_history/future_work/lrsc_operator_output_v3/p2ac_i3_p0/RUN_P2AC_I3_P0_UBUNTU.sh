#!/usr/bin/env bash
# Invoke with 'bash script.sh /mnt/d/2111'. Do not source.
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
OUT="$HOME/lrsc_p2ac_verify/p2ac_i3_p0_linux_review"
if [[ ! -x "$PY" ]]; then echo "Python not found: $PY" >&2; exit 2; fi
if [[ -e "$OUT" || -L "$OUT" ]]; then echo "I3 output already exists; refusing overwrite: $OUT" >&2; exit 2; fi
"$PY" -B "$HERE/p2ac_i3_offline_gate.py" --package "$HERE" --root "$ROOT" --out "$OUT"
printf '%s\n' 'I3-P0 UBUNTU OFFLINE REVIEW COMPLETE. PROSPECTIVE GET BLOCKED.'
