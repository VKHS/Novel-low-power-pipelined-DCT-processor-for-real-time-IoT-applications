#!/usr/bin/env python3
"""Runs every demo and prints which passed.

    python3 demo/run_all.py            # all
    python3 demo/run_all.py 1 4        # some of them
"""
import subprocess
import sys
import time
from pathlib import Path

here = Path(__file__).resolve().parent
demos = sorted(here.glob("[0-9][0-9]_*.py"))
if len(sys.argv) > 1:
    demos = [p for p in demos if int(p.name[:2]) in {int(v) for v in sys.argv[1:]}]
rows = []
for p in demos:
    t = time.time()
    r = subprocess.run([sys.executable, str(p)], capture_output=True, text=True)
    state = {0: "PASS", 77: "SKIP"}.get(r.returncode, "FAIL")
    rows.append((state, p.name, time.time() - t))
    print(f"{state}  {p.name:24s} {rows[-1][2]:6.1f} s", flush=True)
    if state == "FAIL":
        print(r.stdout[-2500:] + r.stderr[-2500:])
sys.exit(any(s == "FAIL" for s, _, _ in rows))
