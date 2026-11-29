#!/usr/bin/env python3
"""RTL simulation with Icarus Verilog against every streaming vector set in vectors/manifest.json.

    python3 scripts/run_rtl.py                       # all sets
    python3 scripts/run_rtl.py --only p8_paper_w12,d2_paper_w12

Each set is compiled with its parameters; the self-checking test benches in sim/ compare
every output word bit for bit and the clock of the first output.  The script exits non-zero
unless every run prints PASS.
"""
from __future__ import annotations

import argparse
import glob
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP = {"dct8": "tb_pdct8_core", "dct2d8": "tb_pdct8_2d"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="comma-separated vector set names")
    ap.add_argument("--build", default=str(ROOT / "build" / "rtl"))
    a = ap.parse_args()
    for tool in ("iverilog", "vvp"):
        if shutil.which(tool) is None:
            print(f"{tool} not found (install Icarus Verilog)")
            return 2
    man = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    names = a.only.split(",") if a.only else [n for n, e in man.items() if e["kind"] in TOP]
    build = Path(a.build)
    build.mkdir(parents=True, exist_ok=True)
    rtl = sorted(glob.glob(str(ROOT / "rtl" / "*.v")))
    failed = []
    for name in names:
        e = man[name]
        top = TOP[e["kind"]]
        params = {"W": e["w"], "MODE": e["mode_id"], "N_STIM": e["clocks"], "N_EXP": e["outputs"],
                  "FIRST_OUT": e["first_out_clock"]}
        exe = build / f"{name}.vvp"
        cmd = ["iverilog", "-g2005", "-I", str(ROOT / "rtl"), "-s", top, "-o", str(exe)]
        for k, v in params.items():
            cmd += ["-P", f"{top}.{k}={v}"]
        cmd += rtl + [str(ROOT / "sim" / f"{top}.v")]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            print(f"COMPILE FAIL {name}\n{r.stderr[-3000:]}")
            failed.append(name)
            continue
        r = subprocess.run(["vvp", "-n", str(exe),
                            f"+stim={ROOT / 'vectors' / (name + '_stim.hex')}",
                            f"+expect={ROOT / 'vectors' / (name + '_expect.hex')}"],
                           capture_output=True, text=True)
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("PASS", "FAIL"))]
        print(f"{name:14s}: {lines[-1] if lines else r.stdout[-800:]}")
        if not lines or not lines[-1].startswith("PASS"):
            failed.append(name)
    print("ALL PASS" if not failed else f"FAILED: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
