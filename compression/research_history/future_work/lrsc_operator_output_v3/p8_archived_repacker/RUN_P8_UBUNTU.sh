#!/usr/bin/env bash
set -euo pipefail
root="${1:-/mnt/d/2111}"
package="$root/future_work/lrsc_operator_output_v3/p8_archived_repacker"
out="$HOME/lrsc_p2ac_verify/p8_linux_archive_repack"
py="$HOME/lrsc_p2ac_verify/.venv/bin/python"
test -x "$py" || { echo 'Missing Ubuntu venv' >&2; exit 1; }
test -f "$package/p8_archive_repack.py" || { echo 'Missing P8 extracted package' >&2; exit 1; }
test ! -e "$out" || { echo 'Existing result; refusing overwrite' >&2; exit 1; }
export PYTHONDONTWRITEBYTECODE=1
"$py" -B -m unittest discover -s "$package" -p 'test_p8_archive_repack.py' -v
"$py" -B "$package/p8_archive_repack.py" --package "$package" --out "$out"
echo 'P8 UBUNTU ARCHIVED STREAM REPACKING VERIFIED - NO PROSPECTIVE DATA'
