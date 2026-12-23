#!/usr/bin/env python3
"""Clock frequency and area after placement and routing with open tools.

    Artix-7 XC7A50T-1 CSG324   Yosys + nextpnr-himbaechel (timing data of Project X-Ray); the
                               device family and speed grade of the paper's XC7A25T-1
    iCE40 UP5K, HX8K           Yosys + nextpnr-ice40: small low-power FPGAs
    ECP5 LFE5U-25F-6           Yosys + nextpnr-ecp5

Each design sits between registers (experiments/fpga/pnr_top.v) and is placed with several seeds;
the table gives the median, the lowest and the highest clock.  "LUT sites" counts the occupied
six-input LUT positions of the slices, the unit of the "Slice LUTs" line of Vivado; it includes
the route-through LUTs of the carry chains and about five LUTs of the wrapper.

nextpnr-himbaechel is built from source with experiments/fpga/nextpnr_carry_bypass.patch, which lets
the direct operand of a carry chain use the bypass input of the slice, as the device does.  The
variable NEXTPNR_HIMBAECHEL names the executable; without it the Artix-7 rows are skipped.

    python3 experiments/place_route.py            # -> results/place_route.json
    python3 experiments/place_route.py --quick
"""
from __future__ import annotations

import json
import os
import re
import shutil
import statistics
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from common import BUILD, ROOT, Rows, args, need, rtl, run, versions, write

FPGA = ROOT / "experiments" / "fpga"
NEXTPNR_XC7 = os.environ.get("NEXTPNR_HIMBAECHEL", "nextpnr-himbaechel")
MODES = ("paper", "fine")


def yosys(cmd: str, tag: str, params: dict, defines) -> str:
    out = BUILD / f"{tag}.json"
    src = " ".join(str(p) for p in [*rtl(), ROOT / "experiments/baseline/dct8_evenodd.v", FPGA / "pnr_top.v"])
    setp = " ".join(f"-set {k} {v}" for k, v in params.items())
    run(["yosys", "-q", "-p", f"read_verilog {' '.join('-D' + d for d in defines)} -I{ROOT / 'experiments/baseline'} {src}; "
         f"chparam {setp} pnr_top; {cmd} -top pnr_top; write_json {out}"])
    return str(out)


def fmax(log: str) -> float:
    return float(re.findall(r"Max frequency for clock[^:]*: ([0-9.]+) MHz", log)[-1])


def xc7(net: str, tag: str, seed: int) -> dict:
    placed = BUILD / f"{tag}_s{seed}.placed.json"
    r = run([NEXTPNR_XC7, "--device", "xc7a50tcsg324-1", "-o", f"xdc={FPGA / 'pins.xdc'}", "--json", net, "--router", "router2",
             "--freq", "330", "--seed", seed, "--timing-allow-fail", "--write", placed])
    cells = next(m for m in json.loads(placed.read_text())["modules"].values() if len(m["cells"]) > 20)["cells"]
    sites, slices, ff, dsp = defaultdict(int), set(), 0, 0
    for c in cells.values():
        bel = c["attributes"].get("NEXTPNR_BEL", "")
        dsp += "DSP48" in bel
        if "SLICE" not in bel:
            continue
        s, b = bel.rsplit(".", 1)
        slices.add(s)
        if "LUT" in b:
            sites[s, b[0]] += 1
        ff += "FF" in b
    placed.unlink()
    return {"mhz": fmax(r.stderr + r.stdout), "lut": len(sites), "ff": ff, "slices": len(slices), "dsp": dsp}


def lattice(tool: str, opts: list, net: str, seed: int) -> dict | None:
    try:
        r = run([tool, *opts, "--json", net, "--seed", seed, "--timing-allow-fail"], check=False, timeout=60)
    except subprocess.TimeoutExpired:                # the router keeps exchanging the same wires; others need 3 s
        return None
    log = r.stderr + r.stdout
    if "Max frequency" not in log:
        raise SystemExit(log[-1500:])
    used = re.search(r"(?:ICESTORM_LC|TRELLIS_COMB|TRELLIS_SLICE):\s*([0-9]+)/", log)
    ff = re.search(r"TRELLIS_FF:\s*([0-9]+)/", log)
    out = {"mhz": fmax(log), "lut": int(used.group(1))}
    if ff:
        out["ff"] = int(ff.group(1))
    return out


DEVICES = {
    "xc7a50t-1": ("synth_xilinx -family xc7 -flatten", lambda net, tag, s: xc7(net, tag, s)),
    "ice40up5k": ("synth_ice40 -abc9 -device u -flatten", lambda net, tag, s: lattice(
        "nextpnr-ice40", ["--up5k", "--package", "sg48", "--pcf-allow-unconstrained", "--freq", "40"], net, s)),
    "ice40hx8k": ("synth_ice40 -abc9 -device hx -flatten", lambda net, tag, s: lattice(
        "nextpnr-ice40", ["--hx8k", "--package", "ct256", "--pcf-allow-unconstrained", "--freq", "150"], net, s)),
    "ecp5-25f-6": ("synth_ecp5 -abc9 -flatten", lambda net, tag, s: lattice(
        "nextpnr-ecp5", ["--25k", "--package", "CABGA381", "--speed", "6", "--lpf-allow-unconstrained", "--freq", "250"], net, s)),
}


def main() -> int:
    a = args(__doc__)
    need("yosys")
    BUILD.mkdir(parents=True, exist_ok=True)
    C = [("fig5", 8, 0, 0), ("compact", 8, 0, 0), ("compact", 8, 0, 1), ("compact", 8, 0, 2), ("compact", 8, 0, 3), ("compact", 8, 0, 4)]
    jobs = [("xc7a50t-1", *c) for c in C] + [
        ("xc7a50t-1", "compact", 12, 0, 0), ("xc7a50t-1", "compact", 12, 0, 4), ("xc7a50t-1", "fig5", 16, 1, 0),
        ("xc7a50t-1", "compact", 16, 1, 0), ("xc7a50t-1", "compact", 16, 1, 4), ("xc7a50t-1", "even-odd", 8, 0, 0),
        ("xc7a50t-1", "even-odd DSP", 8, 0, 0), ("xc7a50t-1", "2-D compact", 12, 0, 4)]
    jobs += [(d, n, 8, 0, p) for d in ("ice40up5k", "ice40hx8k", "ecp5-25f-6") for n, p in (("fig5", 0), ("compact", 0), ("compact", 4))]
    seeds = range(1, 6)
    if a.quick:
        jobs, seeds = [("ice40up5k", "compact", 8, 0, 0)], (1,)
    tools = versions("yosys", *[t for t in ("nextpnr-ice40", "nextpnr-ecp5") if shutil.which(t)])
    if shutil.which(NEXTPNR_XC7) is not None:
        v = subprocess.run([NEXTPNR_XC7, "--version"], capture_output=True, text=True)
        tools["nextpnr-himbaechel"] = re.sub(r"\s+", " ", (v.stdout + v.stderr).strip().splitlines()[0]) + \
            " with experiments/fpga/nextpnr_carry_bypass.patch"
    rows = Rows(a, "place_route", ("device", "design", "w", "mode", "pipe"), tools)
    for dev, name, w, mode, pipe in jobs:
        if rows.known(dev, name, w, MODES[mode], pipe):
            continue
        tool = {"x": NEXTPNR_XC7, "i": "nextpnr-ice40", "e": "nextpnr-ecp5"}[dev[0]]
        if shutil.which(tool) is None:
            print(f"{dev}: {tool} not found, skipped")
            continue
        cmd, pnr = DEVICES[dev]
        defines = {"even": ["EVENODD"], "2-D ": ["TWOD"]}.get(name[:4], [])
        if name == "even-odd":
            cmd += " -nodsp"
        tag = re.sub(r"[^a-z0-9]+", "_", f"pnr {dev} {name} w{w} m{mode} p{pipe}".lower())
        net = yosys(cmd, tag, {"W": w, "MODE": mode, "ARCH": int("compact" in name), "PIPE": pipe}, defines)
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 1) as ex:
            res = list(ex.map(lambda s: pnr(net, tag, s), seeds))
        extra = max(seeds)
        while None in res:                           # a seed that did not route: the next one takes its place
            extra += 1
            res[res.index(None)] = pnr(net, tag, extra)
            if extra > 20:
                raise SystemExit(f"{dev} {name}: no route")
        mhz = sorted(r["mhz"] for r in res)
        med = res[[r["mhz"] for r in res].index(mhz[len(mhz) // 2])]
        rows.append({"device": dev, "design": name, "w": w, "mode": MODES[mode], "pipe": pipe, "seeds": len(mhz),
                     **({"seeds_not_routed": extra - max(seeds)} if extra > max(seeds) else {}),
                     "mhz_median": round(statistics.median(mhz), 1), "mhz_min": round(mhz[0], 1), "mhz_max": round(mhz[-1], 1),
                     **{k: v for k, v in med.items() if k != "mhz"}})
        r = rows[-1]
        print(f"{dev:11s} {name:13s} W={w:2d} {MODES[mode]:5s} PIPE={pipe}: {r['mhz_median']:6.1f} MHz ({r['mhz_min']:.1f} ... {r['mhz_max']:.1f}), "
              f"{r['lut']} LUT" + "".join(f", {r[k]} {k}" for k in ("ff", "slices", "dsp") if r.get(k)), flush=True)
    write(a, "place_route", {"tools": tools, "rows": rows})
    return 0


if __name__ == "__main__":
    sys.exit(main())
