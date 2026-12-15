"""Project check: run the unit tests."""
import subprocess
import sys

code = subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests"])
print("CHECKS PASSED" if code == 0 else "CHECKS FAILED")
sys.exit(code)
