#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export LD_LIBRARY_PATH="$ROOT/native_build/zfp/lib:$ROOT/native_build/fpzip/lib:$ROOT/native_build/sz3/lib:$ROOT/native_codecs/zfp/lib:$ROOT/native_codecs/fpzip/lib:$ROOT/native_codecs/sz3/lib:${LD_LIBRARY_PATH:-}"
python3 "$ROOT/benchmark_m2b2.py" --output "$ROOT"
