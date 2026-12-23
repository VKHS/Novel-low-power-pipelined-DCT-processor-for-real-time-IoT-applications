#!/usr/bin/env python3
"""Verilator lint of every top module over the parameter sets that change the structure; any warning
is an error.

    python3 scripts/lint_rtl.py
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OFF = ["-Wno-DECLFILENAME", "-Wno-WIDTHEXPAND", "-Wno-UNUSEDSIGNAL"]
CORE = [{}, {"W": 8}, {"W": 16, "MODE": 1}, {"ARCH": 0}, {"W": 8, "ARCH": 0}, {"W": 16, "MODE": 1, "ARCH": 0}, {"PIPE": 4}, {"W": 16, "MODE": 1, "PIPE": 2}]
TOPS = {"pdct8_core": CORE, "pdct8_2d": CORE, "pdct8_selftest": [{**p, "W": p.get("W", 8)} for p in CORE],
        "pdct_axis": [{**p, "TWOD": t} for p in CORE for t in (0, 1)]}

if shutil.which("verilator") is None:
    print("skipped: Verilator is not installed")
    sys.exit(77)
files = [str(p) for p in sorted((ROOT / "rtl").glob("*.v"))] + [str(ROOT / "rtl" / "axis" / "pdct_axis.v")]
bad = n = 0
for top, sets in TOPS.items():
    for params in sets:
        r = subprocess.run(["verilator", "--lint-only", "-Wall", *OFF, "--top-module", top, *(f"-G{k}={v}" for k, v in params.items()), *files],
                           capture_output=True, text=True)
        n += 1
        if r.returncode or "%Warning" in r.stderr:
            bad += 1
            print(f"{top} {params}\n{r.stderr[:2000]}")
print(f"lint: {n} configurations, {bad} with warnings")
sys.exit(1 if bad else 0)
