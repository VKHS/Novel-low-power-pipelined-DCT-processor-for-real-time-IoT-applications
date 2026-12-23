#!/usr/bin/env python3
"""RTL simulation with Icarus Verilog: every streaming vector set in vectors/manifest.json, the
on-chip self-test and the AXI4-Stream wrapper.

    python3 scripts/run_rtl.py                       # both architectures, pipeline depths 1-4 on two sets
    python3 scripts/run_rtl.py --quick               # five runs
    python3 scripts/run_rtl.py --only p8_paper_w12,d2_paper_w12 --arch 1 --pipe 0,4

Each set is compiled with its parameters; the self-checking test benches in sim/ compare
every output word bit for bit and the clock of the first output.  The script exits non-zero
unless every run prints PASS.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP = {"dct8": "tb_pdct8_core", "dct2d8": "tb_pdct8_2d"}
QUICK = [("p8_paper_w8", 1, 0), ("p8_paper_w12", 0, 0), ("d2_paper_w12", 1, 0)]
#: on-chip self-test: (W, MODE, ARCH, PIPE); every word length with both constant sets
SELFTEST = [(w, m, 1, 0) for w in range(8, 17) for m in (0, 1)] + [(8, 0, 0, 0), (11, 0, 0, 0), (16, 1, 0, 0), (12, 0, 1, 4), (13, 1, 1, 3)]
#: AXI4-Stream wrapper: (vector set, ARCH, PIPE, UNSIGNED)
STREAM = [("p8_paper_w12", 1, 0, 0), ("p8_paper_w8", 1, 4, 1), ("p8_fine_w16", 0, 0, 0), ("d2_paper_w12", 1, 0, 1), ("d2_fine_w16", 1, 2, 0)]


def first_output(name: str, latency: int) -> int:
    """Clock in which the first valid output appears: the (latency + 1)-th enabled clock."""
    bits = [int(ln, 16) >> 8 & 1 for ln in (ROOT / "vectors" / f"{name}_stim.hex").read_text().split()]
    count = 0
    for clk, b in enumerate(bits):
        count += b
        if count == latency + 1:
            return clk
    raise ValueError("stimulus too short")


def cases(names, man, archs, pipes):
    """(set, ARCH, PIPE): every set on both architectures, depths 1-4 on the listed sets."""
    out = []
    for n in names:
        for a in archs:
            out += [(n, a, p) for p in (pipes if a == 1 else [0])]
    return out


def bench(top: str, params: dict, exe: Path, sources, defines=(), plus=()) -> tuple[bool, str]:
    """Compile a test bench with Icarus Verilog, run it and return (passed, its last PASS or FAIL line)."""
    exe.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["iverilog", "-g2005", "-I", str(ROOT / "rtl"), "-s", top, "-o", str(exe)] + [f"-D{d}" for d in defines]
    for k, v in params.items():
        cmd += ["-P", f"{top}.{k}={v}"]
    r = subprocess.run(cmd + [str(p) for p in sources] + [str(ROOT / "sim" / f"{top}.v")], capture_output=True, text=True)
    if r.returncode:
        return False, "COMPILE FAIL\n" + r.stderr[-3000:]
    r = subprocess.run(["vvp", "-n", str(exe), *plus], capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("PASS", "FAIL"))]
    msg = lines[-1] if lines else r.stdout[-800:]
    return msg.startswith("PASS"), msg


def rtl_files() -> list[Path]:
    return sorted((ROOT / "rtl").glob("*.v"))


def files(name: str) -> list[str]:
    return [f"+stim={ROOT / 'vectors' / (name + '_stim.hex')}", f"+expect={ROOT / 'vectors' / (name + '_expect.hex')}"]


def simulate(name: str, arch: int, pipe: int, build: Path, man: dict, sources=None, defines=()) -> tuple[bool, str]:
    """One vector set through a processor; ``sources`` replaces rtl/*.v (netlists, mutated RTL)."""
    e = man[name]
    lat = e["latency"] + pipe * (2 if e["kind"] == "dct2d8" else 1)
    params = {"W": e["w"], "MODE": e["mode_id"], "N_STIM": e["clocks"], "N_EXP": e["outputs"],
              "FIRST_OUT": first_output(name, lat), "ARCH": arch, "PIPE": pipe}
    return bench(TOP[e["kind"]], params, build / f"{name}_a{arch}_p{pipe}.vvp", sources or rtl_files(), defines, files(name))


def selftest(w: int, mode: int, arch: int, pipe: int, build: Path) -> tuple[bool, str]:
    """The on-chip self-test: the core passes, a forced register bit is found, the ports work afterwards."""
    return bench("tb_pdct8_selftest", {"W": w, "MODE": mode, "ARCH": arch, "PIPE": pipe}, build / f"selftest_w{w}_m{mode}_a{arch}_p{pipe}.vvp", rtl_files())


def stream(name: str, arch: int, pipe: int, unsigned: int, build: Path, man: dict) -> tuple[bool, str]:
    """The AXI4-Stream wrapper: packets, stalls on both sides, short packets, a reset in between."""
    e = man[name]
    params = {"TWOD": int(e["kind"] == "dct2d8"), "W": e["w"], "MODE": e["mode_id"], "ARCH": arch, "PIPE": pipe, "UNSIGNED": unsigned,
              "N_STIM": e["clocks"], "N_EXP": e["outputs"]}
    return bench("tb_pdct_axis", params, build / f"axis_{name}_a{arch}_p{pipe}.vvp", rtl_files() + [ROOT / "rtl" / "axis" / "pdct_axis.v"], (), files(name))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="comma-separated vector set names")
    ap.add_argument("--arch", default="1,0", help="architectures: 1 compact, 0 as drawn in Fig. 5")
    ap.add_argument("--pipe", default=None, help="pipeline depths of ARCH 1, e.g. 0,1,2,3,4")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--build", default=str(ROOT / "build" / "rtl"))
    a = ap.parse_args()
    for tool in ("iverilog", "vvp"):
        if shutil.which(tool) is None:
            print(f"{tool} not found (install Icarus Verilog)")
            return 2
    man = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    names = a.only.split(",") if a.only else [n for n, e in man.items() if e["kind"] in TOP]
    archs = [int(v) for v in a.arch.split(",")]
    runs = cases(names, man, archs, [int(v) for v in a.pipe.split(",")] if a.pipe else [0])
    if a.quick:
        runs = QUICK
    elif not a.only and not a.pipe:
        runs += [(n, 1, p) for n in ("p8_paper_w8", "p8_fine_w16") for p in (1, 2, 3, 4)] + [("d2_paper_w12", 1, 4)]
    build = Path(a.build)
    jobs = [(f"{n} ARCH={x} PIPE={p}", n, lambda n=n, x=x, p=p: simulate(n, x, p, build, man)) for n, x, p in runs]
    if not a.only and not a.pipe:
        jobs += [("self-test W={} MODE={} ARCH={} PIPE={}".format(*c), "self-test", lambda c=c: selftest(*c, build)) for c in SELFTEST[:1 if a.quick else None]]
        jobs += [("AXI4-Stream {} ARCH={} PIPE={}".format(*c), c[0], lambda c=c: stream(*c, build, man)) for c in STREAM[:1 if a.quick else None]]
    failed = []
    for what, label, job in jobs:
        ok, msg = job()
        print(f"{label:14s}: {msg}", flush=True)
        if not ok:
            failed.append(what)
    print(f"ALL PASS ({len(jobs)} runs)" if not failed else f"FAILED: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
