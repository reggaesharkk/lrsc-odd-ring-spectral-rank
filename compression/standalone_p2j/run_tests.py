"""Windows PowerShell-friendly combined stdout/stderr test driver."""
from pathlib import Path
import subprocess
import sys

result = subprocess.run([sys.executable,'-m','unittest','discover','-s',str(Path(__file__).parent),'-p','test_p2j.py','-v'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
print(result.stdout,end='')
sys.exit(result.returncode)
