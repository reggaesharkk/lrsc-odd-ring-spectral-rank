#!/usr/bin/env bash
set -euo pipefail
P="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$HOME/lrsc_p2ac_verify/.venv/bin/python"
OUT="$HOME/lrsc_p2ac_verify/p2ac_i3_p4_linux_science"
export PYTHONDONTWRITEBYTECODE=1
if [ -e "$OUT" ]; then echo 'Existing result path; refusing overwrite'; return 1 2>/dev/null || exit 1; fi
"$PY" -B "$P/test_i3_p4_science.py"
"$PY" -B "$P/i3_p4_science.py" --package "$P" --out "$OUT"
echo "I3-P4 UBUNTU SCIENTIFIC ATTRIBUTION REVIEW PASSED; $OUT"
