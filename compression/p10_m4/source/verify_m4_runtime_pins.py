"""Run the fail-closed runtime verification without acquiring or decoding data."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from m4_runtime_pins import verify_fresh_runtime
from run_m4_staged import _native_wsl_command, _wsl_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT / "P10_M4_RUNTIME_PIN_CORRECTION_CHECK.json")
    args = parser.parse_args()
    args.evidence = args.evidence.resolve()
    if args.evidence.drive.upper() != "D:":
        raise SystemExit("runtime-pin evidence path must be on D:")
    wsl_root = _wsl_path(ROOT)
    wsl_python = _wsl_path(Path(r"D:\2111\future_work\lrsc_operator_output_v3\p10_m3b_real_regime\venv_wsl\bin\python"))
    command = _native_wsl_command(
        wsl_root, wsl_python, wsl_root + "/scripts/m4_runtime_pin_worker.py", [],
        tmpdir=wsl_root + "/temp",
    )
    result = verify_fresh_runtime(ROOT, command, args.evidence, timeout_seconds=900)
    print(f"{result['status']} {args.evidence}")


if __name__ == "__main__":
    main()
