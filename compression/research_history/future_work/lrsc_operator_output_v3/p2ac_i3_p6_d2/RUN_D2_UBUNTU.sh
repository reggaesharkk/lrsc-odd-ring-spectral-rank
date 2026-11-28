#!/usr/bin/env bash
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
OUT="$HOME/lrsc_p2ac_verify/p2ac_i3_p6_d2_linux_diagnostic"
[[ -x "$PY" ]] || { echo 'Missing Ubuntu verification Python' >&2; exit 2; }
[[ ! -e "$OUT" ]] || { echo 'P6 D2 output exists, refusing overwrite' >&2; exit 2; }
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
"$PY" -B "$HERE/d2_runner.py" \
 --development "$ROOT/results/lrsc_operator_output_v3/p2_development/development_outputs.npy" \
 --index "$ROOT/results/lrsc_operator_output_v3/p2_development/development_index.json" \
 --p6-cases "$ROOT/results/lrsc_operator_output_v3/p2ac_i3_p6_windows_development/P6_CASES.csv" \
 --p5-source "$ROOT/future_work/lrsc_operator_output_v3/p2ac_i3_p5/lrsc_p5_model.py" \
 --p6-source "$ROOT/future_work/lrsc_operator_output_v3/p2ac_i3_p6/p6_codec.py" \
 --out "$OUT"
"$PY" -B "$HERE/verify_d2_artifacts.py" --directory "$OUT"
printf '%s\n' 'P6-D2 UBUNTU DEVELOPMENT DIAGNOSTIC VERIFIED; LIVE DATA DISABLED'
