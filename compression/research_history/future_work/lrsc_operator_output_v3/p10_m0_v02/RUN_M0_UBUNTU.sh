#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
out="${1:-$root/P10_M0_UBUNTU_EVIDENCE}"
python3 "$root/run_m0.py" --output "$out"
echo 'P10-M0 UBUNTU PREFLIGHT PASSED'
