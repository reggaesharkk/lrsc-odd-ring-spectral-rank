#!/usr/bin/env bash
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
WORK="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
OUT="$HOME/lrsc_p2ac_verify/p2ac_i1_r2_linux_result"
if [[ ! -x "$PY" ]]; then echo "Missing verified Ubuntu Python: $PY" >&2; exit 1; fi
if [[ -e "$OUT" ]]; then echo "Existing Ubuntu output; refusing overwrite: $OUT" >&2; exit 1; fi
"$PY" -B "$WORK/p2ac_stage.py" --root "$ROOT" --out "$OUT"
echo 'P2AC-I1-R2 UBUNTU OFFLINE INTEGRATION COMPLETE'
