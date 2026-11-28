#!/usr/bin/env bash
# Child bash process only. Does not modify historical evidence.
set -euo pipefail
package='/mnt/d/2111/future_work/lrsc_operator_output_v3/p2ac_i3_p3'
out="$HOME/lrsc_p2ac_verify/p2ac_i3_p3_linux_review"
py="$HOME/lrsc_p2ac_verify/.venv/bin/python"
test -x "$py"
test -f "$package/i3_p3_gate.py"
test ! -e "$out"
export PYTHONDONTWRITEBYTECODE=1
"$py" -B "$package/i3_p3_gate.py" --package "$package" --out "$out"
echo 'I3-P3 UBUNTU BUFFERED LOCAL INTEGRATION PASSED'
