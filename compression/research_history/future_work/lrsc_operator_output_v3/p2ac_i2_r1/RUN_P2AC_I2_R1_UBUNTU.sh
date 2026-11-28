#!/usr/bin/env bash
# This is a standalone bash process; it does not set -e in your interactive shell.
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
WORK="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
R2="$ROOT/future_work/lrsc_operator_output_v3/p2ac_i1_r2"
WIN="$ROOT/results/lrsc_operator_output_v3/p2ac_i1_r2_integrated_offline"
LIN="$HOME/lrsc_p2ac_verify/p2ac_i1_r2_linux_result"
OUT="$HOME/lrsc_p2ac_verify/p2ac_i2_r1_audit_result"
[ -x "$PY" ] || { echo 'Pinned Python missing.' >&2; exit 1; }
[ -d "$R2" ] && [ -d "$WIN" ] && [ -d "$LIN" ] || { echo 'R2 workspace or one result directory is missing.' >&2; exit 1; }
[ ! -e "$OUT" ] || { echo "I2-R1 output exists; refusing overwrite: $OUT" >&2; exit 1; }
"$PY" -c 'import sys;assert sys.version_info[:3]==(3,12,10),sys.version;print("Auditor Python:",sys.version.split()[0])'
mkdir -p "$HOME/lrsc_p2ac_verify"
LOG="$(mktemp "$HOME/lrsc_p2ac_verify/.i2r1-tests.XXXXXXXX")"
# No network or acquisition-related library is imported by this auditor.
PYTHONDONTWRITEBYTECODE=1 "$PY" -B -m unittest discover -s "$WORK/tests" -p 'test_*.py' -v 2>&1 | tee "$LOG"
"$PY" -B "$WORK/p2ac_i2_readonly_audit.py" \
  --root "$ROOT" \
  --r2-work "$R2" \
  --windows-result "$WIN" \
  --ubuntu-result "$LIN" \
  --output "$OUT" \
  --test-log "$LOG"
rm -f "$LOG"
echo "P2AC-I2-R1 OFFLINE EVIDENCE AUDIT COMPLETE: $OUT"
echo 'PRODUCTION ACQUISITION REMAINS BLOCKED'
