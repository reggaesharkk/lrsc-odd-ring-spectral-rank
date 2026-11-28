#!/usr/bin/env bash
set -euo pipefail
ROOT=/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m3b_real_regime
VENV="$ROOT/venv_wsl"
if [[ -e "$VENV" ]]; then echo "Refusing to overwrite existing venv: $VENV" >&2; exit 3; fi
mkdir -p "$ROOT/temp_wsl" "$ROOT/pip_cache_wsl"
export TMPDIR="$ROOT/temp_wsl"
export PIP_CACHE_DIR="$ROOT/pip_cache_wsl"
export CMAKE_BUILD_PARALLEL_LEVEL=1
export MAX_JOBS=1
python3 -m venv --system-site-packages "$VENV"
"$VENV/bin/python" -m pip install 'blosc2==4.3.3'
"$VENV/bin/python" - <<'PY'
import sys, numpy, blosc2
print('python=' + sys.version.split()[0])
print('numpy=' + numpy.__version__)
print('blosc2=' + blosc2.__version__)
x = bytes(range(256))
y = blosc2.compress(x, typesize=1, clevel=9, filter=blosc2.Filter.NOFILTER, codec=blosc2.Codec.ZSTD)
assert blosc2.decompress(y) == x
print('roundtrip=PASS')
PY