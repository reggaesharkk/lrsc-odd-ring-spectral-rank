#!/usr/bin/env bash
# A fresh subprocess; no 'exit' in user's interactive shell.
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
PACKAGE="$ROOT/future_work/lrsc_operator_output_v3/p2ac_i3_p5"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
OUT="$HOME/lrsc_p2ac_verify/p2ac_i3_p5_linux_development"
test -x "$PY" || { echo 'Missing dedicated Ubuntu Python' >&2; exit 1; }
test -d "$PACKAGE" || { echo 'Missing P5 extracted package' >&2; exit 1; }
test ! -e "$OUT" || { echo 'P5 output exists; refusing overwrite' >&2; exit 1; }
export PYTHONDONTWRITEBYTECODE=1
cd "$PACKAGE"
"$PY" -B -m unittest -v test_i3_p5_mechanism
"$PY" -B "$PACKAGE/i3_p5_development_runner.py" --root "$ROOT" --package "$PACKAGE" --out "$OUT"
echo 'P5 UBUNTU DEVELOPMENT STUDY COMPLETE - NO PROSPECTIVE ACQUISITION'
