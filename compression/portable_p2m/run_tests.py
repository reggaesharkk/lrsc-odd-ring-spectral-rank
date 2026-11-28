"""Run P2M portability tests, print all results to stdout (PowerShell safe)."""
from __future__ import annotations
import io
import sys
import unittest
from pathlib import Path

def main() -> int:
    root=Path(__file__).resolve().parent
    sys.path.insert(0,str(root))
    suite=unittest.defaultTestLoader.discover(str(root/'tests'),pattern='test_*.py')
    count=suite.countTestCases()
    output=io.StringIO()
    result=unittest.TextTestRunner(stream=output,verbosity=2).run(suite)
    print(output.getvalue(),end='')
    print(f'P2M TEST GATE: {result.testsRun}/{count}; failures={len(result.failures)}; errors={len(result.errors)}')
    return 0 if result.wasSuccessful() and count>=24 else 1

if __name__=='__main__':
    raise SystemExit(main())
