#!/usr/bin/env bash
# Invoke with: bash /mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m4_prefreeze_runtime_revision_20261125/RUN_M4_RUNTIME_DIAGNOSTICS_CHILD.sh
# This script runs as a child of the caller's shell and returns to that prompt.
set -euo pipefail
M2B2_ROOT=/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m2b2
M3B_ROOT=/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m3b_real_regime
M4_ROOT=/mnt/d/2111/future_work/lrsc_operator_output_v3/p10_m4_prefreeze_runtime_revision_20261125
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export LD_LIBRARY_PATH="$M2B2_ROOT/native_build/zfp/lib:$M2B2_ROOT/native_build/fpzip/lib:$M2B2_ROOT/native_build/sz3/lib:$M2B2_ROOT/native_codecs/zfp/lib:$M2B2_ROOT/native_codecs/fpzip/lib:$M2B2_ROOT/native_codecs/sz3/lib:${LD_LIBRARY_PATH:-}"
PYTHON="$M3B_ROOT/venv_wsl/bin/python"
"$PYTHON" "$M4_ROOT/scripts/verify_wsl_runtime.py" "$M2B2_ROOT" "$M3B_ROOT" "$M4_ROOT"
