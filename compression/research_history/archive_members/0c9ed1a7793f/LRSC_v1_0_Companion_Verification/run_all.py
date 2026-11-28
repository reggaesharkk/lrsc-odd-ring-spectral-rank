"""
Companion item 4: single entry point that runs the full independent verification and
prints one combined console log (this is what verify_output_companion_v1_0.txt
captures verbatim).

Run: python3 run_all.py
"""
import subprocess
import sys

SCRIPTS = [
    "direct_residual_reproduction.py",
    "exhaustive_search_K1_6.py",
    "local_search_K7_11.py",
]

if __name__ == "__main__":
    for s in SCRIPTS:
        print(f"\n##### running {s} #####\n")
        subprocess.run([sys.executable, s], check=True)
