#!/usr/bin/env bash
# Optional follow-up: Linux source replay after Windows succeeds.
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
WORK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON:-$HOME/.venvs/lrsc-2111/bin/python}"
OUT="$ROOT/results/lrsc_operator_output_v3/p2m_portable_ubuntu"
test -x "$PY"
test ! -e "$OUT"
"$PY" -B "$WORK/verify_package.py"
"$PY" -B "$WORK/run_tests.py"
"$PY" -B "$WORK/replay_development.py" --root "$ROOT" --out "$OUT"
echo "P2M PORTABLE UBUNTU REPLAY VERIFIED"
echo "Final holdouts: NOT EVALUATED"
echo "Results: $OUT"
