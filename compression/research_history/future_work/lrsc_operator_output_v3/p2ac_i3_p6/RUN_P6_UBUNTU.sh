#!/usr/bin/env bash
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
WORK="$ROOT/future_work/lrsc_operator_output_v3/p2ac_i3_p6"
PY="${P6_PY:-$HOME/lrsc_p2ac_verify/.venv/bin/python}"
OUT="${P6_OUT:-$HOME/lrsc_p2ac_verify/p6_linux_development}"
if [[ ! -x "$PY" ]]; then
  echo "ERROR: Python 3.12 environment not found: $PY. Set P6_PY explicitly." >&2; exit 1
fi
if [[ ! -d "$WORK" ]];then echo 'ERROR: P6 package missing on D: mount' >&2; exit 1; fi
if [[ -e "$OUT" ]];then echo 'ERROR: Ubuntu P6 results already exist; refusing overwrite' >&2;exit 1;fi
export PYTHONDONTWRITEBYTECODE=1
"$PY" -B -m unittest discover -s "$WORK" -p 'test_p6_codec.py' -v
"$PY" -B "$WORK/p6_stage.py" --root "$ROOT" --package "$WORK" --out "$OUT"
echo "P6 UBUNTU DEVELOPMENT COMPLETE (NOT PREREGISTERED)"
echo "Evidence: $OUT"
