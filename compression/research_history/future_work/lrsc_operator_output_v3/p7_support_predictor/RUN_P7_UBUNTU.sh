#!/usr/bin/env bash
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
P="$ROOT/future_work/lrsc_operator_output_v3/p7_support_predictor"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
OUT="$HOME/lrsc_p2ac_verify/p7_support_predictor_ubuntu"
test -f "$P/p7_runner.py" && test -x "$PY" && test ! -e "$OUT"
export PYTHONDONTWRITEBYTECODE=1
cd "$P"
"$PY" -B -m unittest test_p7_codec -v
"$PY" -B "$P/p7_runner.py" --root "$ROOT" --package "$P" --out "$OUT"
echo 'P7 UBUNTU DEVELOPMENT SUPPORT STUDY PASSED; NO PROSPECTIVE DATA'
