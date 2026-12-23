#!/usr/bin/env python3
"""Standard-cell area, clock and energy in the open SkyWater 130 nm library.

Flow: Yosys (sky130_fd_sc_hd, typical corner, 25 C, 1.8 V) -> gate-level simulation of 4,096
samples of a photograph in Icarus Verilog -> OpenSTA (timing, and power from the simulated
activity).  Every gate has a delay of 0.15 ns in the simulation, so glitches count.  The numbers
are for the synthesised netlist, before placement: no wires and an ideal clock.

    SKY130_LIB   path of sky130_fd_sc_hd__tt_025C_1v80.lib (OpenROAD-flow-scripts, flow/platforms/sky130hd/lib)
    STA          OpenSTA executable

    python3 experiments/asic.py            # -> results/asic.json
    python3 experiments/asic.py --quick
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

import numpy as np

from common import BUILD, ROOT, args, need, rtl, run, versions, write

HERE = ROOT / "experiments" / "asic"
STA = os.environ.get("STA", "sta")
LIB = os.environ.get("SKY130_LIB", "")
NAND2 = "sky130_fd_sc_hd__nand2_1"
WORK = BUILD / "asic"


def prepare() -> dict:
    """Library without special cells, functional cell models with a delay, NAND2 area."""
    WORK.mkdir(parents=True, exist_ok=True)
    text = Path(LIB).read_text()
    skip = r"(lpflow|probe|macro_sparecell|dlymetal|clkdlybuf|dlygate|edf|sedf|dlclkp|sdlclkp|dlx|dlr|ebuf|einv|_16\"|_12\")"
    text = re.sub(r"(cell \(\"(?=[^\"]*" + skip + r")[^\"]*\"\) \{)", r"\1\n        dont_use : true;", text)
    lib = WORK / "sky130.lib"
    lib.write_text(text)
    raw = WORK / "cells_raw.v"
    run(["yosys", "-q", "-p", f"read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch {lib}; write_verilog -noattr {raw}"])
    v = raw.read_text()
    v = re.sub(r"^(\s*)assign ", r"\1assign #0.15 ", v, flags=re.M)
    v = re.sub(r"<= (?=[^;]*;)", r"<= #0.15 ", v)
    (WORK / "cells.v").write_text("`timescale 1ns/1ps\n" + v)
    area = float(re.search(r"cell \(\"" + NAND2 + r"\"\) \{.*?\n\s*area\s*:\s*([0-9.]+)", text, re.S).group(1))
    return {"lib": lib, "nand2_um2": area}


def netlist(env, tag, top, params, sources, period_ns):
    net, stat = WORK / f"{tag}.v", WORK / f"{tag}.json"
    constr = WORK / "abc.constr"
    constr.write_text("set_driving_cell sky130_fd_sc_hd__buf_2\nset_load 10.0 [all_outputs]\n")
    setp = " ".join(f"-set {k} {v}" for k, v in params.items())
    run(["yosys", "-q", "-p", f"read_verilog -I{ROOT / 'experiments/baseline'} {' '.join(str(s) for s in sources)}; chparam {setp} {top}; "
         f"synth -flatten -top {top}; dfflibmap -liberty {env['lib']}; abc -liberty {env['lib']} -constr {constr} -D {int(1000 * period_ns)}; "
         f"opt_clean -purge; tee -q -o {stat} stat -liberty {env['lib']} -json; write_verilog -noattr {net}"])
    d = json.loads(stat.read_text())["design"]
    return net, {"area_um2": round(d["area"], 1), "cells": d["num_cells"],
                 "flip_flops": sum(v for k, v in d["num_cells_by_type"].items() if "__df" in k)}


def sta(env, net, top, period_ns, extra="") -> str:
    tcl = WORK / "run.tcl"
    tcl.write_text(f"read_liberty {env['lib']}\nread_verilog {net}\nlink_design {top}\ncreate_clock -name clk -period {period_ns} [get_ports clk]\n"
                   "set_input_delay 0.5 -clock clk [all_inputs -no_clocks]\nset_output_delay 0.5 -clock clk [all_outputs]\n"
                   "set_input_transition 0.1 [all_inputs -no_clocks]\nset_load 0.01 [all_outputs]\n" + extra + "\nexit\n")
    r = run([STA, "-no_splash", "-exit", tcl])
    return r.stdout


def min_period(env, net, top) -> float:
    """Period at which the slowest register-to-register path of the netlist just fits."""
    out = sta(env, net, top, 1.0, "report_checks -path_delay max -from [all_registers -clock_pins] -to [all_registers -data_pins] -digits 4")
    slack = float(re.findall(r"(-?[0-9.]+)\s+slack", out)[-1])
    return 1.0 - slack


def activity(kind: str, n: int = 4096) -> np.ndarray:
    if kind == "photo":
        from pdct import images
        img = np.asarray(images.load("camera"), dtype=np.int64)[160:, 64:64 + 256] - 128      # rows of blocks
        return img[: n // 256].reshape(-1)[:n]
    return np.random.default_rng(5).integers(-128, 128, n)


def power(env, net, top, period_ns, kind) -> dict:
    n = 4096
    d = activity(kind, n)
    (WORK / "activity.hex").write_text("\n".join(f"{int(v) & 255:02x}" for v in d) + "\n")
    run(["iverilog", "-g2005", f"-DDUT={top}", "-s", "tb", "-P", f"tb.PERIOD={period_ns}", "-o", WORK / "p.vvp", HERE / "tb_power.v", net,
         WORK / "cells.v"])
    r = run(["vvp", "-n", "p.vvp"], cwd=WORK)
    seen = int(re.search(r"outputs (\d+)", r.stdout).group(1))
    assert seen > n - 64, r.stdout
    out = sta(env, net, top, period_ns, f"read_vcd -scope tb/dut {WORK / 'activity.vcd'}\nreport_power -digits 6")
    m = re.search(r"^Total\s+(.*)$", out, re.M).group(1).split()
    rows = {k: [float(v) for v in re.search(rf"^{k}\s+(.*)$", out, re.M).group(1).split()[:4]] for k in ("Sequential", "Combinational", "Clock")}
    (WORK / "activity.vcd").unlink()
    return {"total_mw": round(1000 * float(m[3]), 4), "sequential_mw": round(1000 * rows["Sequential"][3], 4),
            "combinational_mw": round(1000 * (rows["Combinational"][3] + rows["Clock"][3]), 4), "leakage_nw": round(1e9 * float(m[2]), 2)}


def main() -> int:
    a = args(__doc__)
    need("yosys", "iverilog", "vvp")
    if not LIB or not Path(LIB).exists() or shutil.which(STA) is None:
        print("skipped: set SKY130_LIB and STA (see the head of this file)")
        return 77
    env = prepare()
    even = [ROOT / "experiments/baseline/dct8_evenodd.v"]
    cases = [("fig5", 8, 0, 0), ("compact", 8, 0, 0), ("compact", 8, 0, 4), ("even-odd", 8, None, 0), ("fig5", 16, 1, 0),
             ("compact", 16, 1, 0), ("compact", 16, 1, 4), ("even-odd", 16, None, 0)]
    if a.quick:
        cases = cases[:2]
    f_mhz = 100.0
    rows = []
    for name, w, mode, pipe in cases:
        top, params, src = ("dct8_evenodd", {"W": w, "CW": w}, even) if name == "even-odd" else (
            "pdct8_core", {"W": w, "MODE": mode, "ARCH": int(name == "compact"), "PIPE": pipe}, rtl())
        tag = f"{name.replace('-', '')}_w{w}_m{mode}_p{pipe}"
        fast, area_fast = netlist(env, tag + "_fast", top, params, src, 1.0)
        pmin = min_period(env, fast, top)
        net, area = netlist(env, tag, top, params, src, 1000.0 / f_mhz)
        row = {"design": name, "w": w, "mode": None if mode is None else ("paper", "fine")[mode], "pipe": pipe, **area,
               "gate_equivalents": round(area["area_um2"] / env["nand2_um2"]), "slack_at_100mhz_ns": round(1000 / f_mhz - min_period(env, net, top), 2),
               "fast": {**area_fast, "gate_equivalents": round(area_fast["area_um2"] / env["nand2_um2"]), "mhz": round(1000 / pmin, 1)}}
        for kind in ("photo", "random"):
            p = power(env, net, top, 1000.0 / f_mhz, kind)
            row[f"power_{kind}"] = {**p, "pj_per_sample": round(p["total_mw"] / f_mhz * 1000, 3)}
        rows.append(row)
        print(f"{name:9s} W={w:2d} PIPE={pipe}: {row['gate_equivalents']:6,} GE, {area['flip_flops']} FF; {row['power_photo']['pj_per_sample']:.2f} pJ/sample (photo), "
              f"{row['power_random']['pj_per_sample']:.2f} (random); fast netlist {row['fast']['mhz']:.0f} MHz, {row['fast']['gate_equivalents']:,} GE", flush=True)
    write(a, "asic", {"tools": versions("yosys", "iverilog", "sta"), "library": "sky130_fd_sc_hd, tt, 25 C, 1.80 V", "nand2_um2": env["nand2_um2"],
                      "power_clock_mhz": f_mhz, "gate_delay_ns": 0.15, "samples": 4096, "rows": rows})
    return 0


if __name__ == "__main__":
    sys.exit(main())
