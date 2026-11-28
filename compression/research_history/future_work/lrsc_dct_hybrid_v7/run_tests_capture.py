"""Run unittest without PowerShell treating normal stderr progress as an error."""
import subprocess
import sys
from pathlib import Path

here=Path(__file__).resolve().parent
result=subprocess.run([sys.executable,'-m','unittest','discover','-s',str(here),'-p','test_v7.py','-v'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
print(result.stdout,end='')
sys.exit(result.returncode)
