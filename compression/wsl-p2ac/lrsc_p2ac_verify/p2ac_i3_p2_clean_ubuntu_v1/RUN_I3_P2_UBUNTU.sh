#!/usr/bin/env bash
set -euo pipefail
ROOT="${1:-/mnt/d/2111}"
WORK="$ROOT/future_work/lrsc_operator_output_v3/p2ac_i3_p2"
OUT="$HOME/lrsc_p2ac_verify/p2ac_i3_p2_linux_review"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
if [[ ! -x "$PY" ]]; then echo "I3-P2 Python not found: $PY" >&2; exit 2; fi
"$PY" -B "$WORK/i3_p2_gate.py" --root "$ROOT" --package "$WORK" --out "$OUT"
echo "I3-P2 UBUNTU LOCAL OFFLINE CUSTODY REVIEW COMPLETE; PROSPECTIVE GET BLOCKED"
