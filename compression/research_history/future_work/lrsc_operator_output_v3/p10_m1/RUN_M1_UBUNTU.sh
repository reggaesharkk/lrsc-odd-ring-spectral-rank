#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$root/run_m1.py" --output "${1:-$root/P10_M1_UBUNTU_EVIDENCE}"
