#!/usr/bin/env python3
"""C simulation of the HLS kernels against every vector set in vectors/manifest.json.

    python3 scripts/run_hls_csim.py                    # g++ with the stand-in headers (hls/csim_compat)
    python3 scripts/run_hls_csim.py --ap-include DIR   # official ap_int.h (HLS_arbitrary_Precision_Types/include)

Each set is compiled with its -D macros and run; the script exits non-zero if any test bench
fails.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default=os.environ.get("CXX", "g++"))
    ap.add_argument("--ap-include", default=None, help="directory with the official ap_int.h")
    ap.add_argument("--build", default=str(ROOT / "build" / "hls"))
    ap.add_argument("--only", default=None, help="comma-separated vector set names")
    a = ap.parse_args()
    if shutil.which(a.cxx) is None:
        print(f"{a.cxx} not found")
        return 2
    man = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    names = a.only.split(",") if a.only else list(man)
    build = Path(a.build)
    build.mkdir(parents=True, exist_ok=True)
    inc = ["-I", a.ap_include] if a.ap_include else []
    inc += ["-I", str(ROOT / "hls" / "src"), "-I", str(ROOT / "hls" / "csim_compat"), "-I", str(ROOT / "hls" / "tb")]
    failed = []
    for name in names:
        e = man[name]
        defs = [f"-DPDCT_W={e['w']}", f"-DPDCT_MODE={e['mode_id']}"]
        if e["kind"] == "dct16":
            tb, args = "tb_pdct16.cpp", []
        else:
            tb, args = "tb_pdct_stream.cpp", [str(e["first_out_clock"])]
            if e["kind"] == "dct2d8":
                defs.append("-DPDCT_2D")
        exe = build / name
        cmd = [a.cxx, "-std=c++14", "-O2", *defs, *inc, str(ROOT / "hls" / "src" / "pdct_top.cpp"),
               str(ROOT / "hls" / "tb" / tb), "-o", str(exe)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            print(f"COMPILE FAIL {name}\n{r.stderr[-3000:]}")
            failed.append(name)
            continue
        r = subprocess.run([str(exe), str(ROOT / "vectors"), name, *args], capture_output=True, text=True)
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("PASS", "FAIL"))]
        print(f"{name:14s}: {lines[-1] if lines else r.stdout[-800:]}")
        if r.returncode or not lines or not lines[-1].startswith("PASS"):
            failed.append(name)
    print("ALL PASS" if not failed else f"FAILED: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
