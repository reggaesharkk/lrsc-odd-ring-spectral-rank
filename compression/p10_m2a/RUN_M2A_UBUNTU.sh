#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
python3 -c "import numpy; print('NumPy',numpy.__version__)"
python3 "$root/run_m2a.py" --output "${1:-$root/P10_M2A_UBUNTU_EVIDENCE}"
