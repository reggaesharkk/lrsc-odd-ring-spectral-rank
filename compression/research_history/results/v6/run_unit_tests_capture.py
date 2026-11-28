import subprocess
import sys

command = [
    sys.executable,
    "-m", "unittest",
    "discover",
    "-s", r"D:\2111\future_work\lrsc_shift_hybrid_v6",
    "-p", "test_v6.py",
    "-v",
]

result = subprocess.run(
    command,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

sys.stdout.write(result.stdout)
sys.exit(result.returncode)
