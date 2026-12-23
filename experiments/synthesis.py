#!/usr/bin/env python3
"""LUTs and flip-flops of the RTL, synthesised with Yosys for the 7-series of the paper's device.

Every design is synthesised out of context and flattened (``synth_xilinx -family xc7``), so the
numbers are cell counts of LUT1-LUT6, FDRE/FDSE, CARRY4 and LUT RAM.  The netlists that have a
vector set are simulated in Icarus Verilog with the cell models of Yosys and must reproduce
every word on the expected clock.  The baseline is a conventional even-odd DCT with four
multipliers (experiments/baseline), with and without DSP slices.

    python3 experiments/synthesis.py            # -> results/synthesis.json
    python3 experiments/synthesis.py --quick
"""
from __future__ import annotations

import json
import sys

from common import BUILD, ROOT, Rows, args, need, rtl, run, versions, write, yosys_share

MODES = ("paper", "fine")
VECTORS = {(0, 8): "p8_paper_w8", (0, 10): "p8_paper_w10", (0, 12): "p8_paper_w12", (0, 16): "p8_paper_w16",
           (1, 12): "p8_fine_w12", (1, 16): "p8_fine_w16"}
VECTORS_2D = {(0, 12): "d2_paper_w12", (1, 16): "d2_fine_w16"}


def synth(top: str, params: dict, sources=None, extra: str = "", tag: str = "") -> tuple[dict, str]:
    """Cell counts and the path of the netlist."""
    need("yosys")
    BUILD.mkdir(parents=True, exist_ok=True)
    tag = tag or "_".join([top] + [f"{k}{v}" for k, v in params.items()])
    stat, net = BUILD / f"{tag}.stat.json", BUILD / f"{tag}.net.v"
    src = " ".join(str(p) for p in (sources or rtl()))
    setp = " ".join(f"-set {k} {v}" for k, v in params.items())
    run(["yosys", "-q", "-p", f"read_verilog -I{ROOT / 'experiments/baseline'} {src}; chparam {setp} {top}; "
         f"synth_xilinx -family xc7 -flatten {extra} -top {top}; tee -q -o {stat} stat -json; write_verilog -noattr {net}"])
    d = json.loads(stat.read_text())["design"]["num_cells_by_type"]
    pick = lambda *pre: sum(v for k, v in d.items() if k.startswith(pre))          # noqa: E731
    return {"lut": pick("LUT"), "ff": pick("FD"), "carry4": d.get("CARRY4", 0), "lut_ram": pick("RAM"),
            "dsp": pick("DSP"), "muxf": pick("MUXF"),
            "lut_by_inputs": {str(i): d.get(f"LUT{i}", 0) for i in range(1, 7) if d.get(f"LUT{i}")}}, net


def netlist_passes(net, vectors: str, arch: int, pipe: int) -> bool:
    """The test bench of the RTL on the netlist, with the 7-series cell models of Yosys."""
    from run_rtl import simulate
    need("iverilog", "vvp")
    man = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    ok, msg = simulate(vectors, arch, pipe, BUILD / "netsim", man, sources=[net, yosys_share() / "xilinx/cells_sim.v"],
                       defines=("NETLIST",))
    if not ok:
        print("   netlist:", msg)
    return ok


def main() -> int:
    a = args(__doc__)
    need("yosys", "iverilog")
    tools = versions("yosys", "iverilog")
    rows, failed = Rows(a, "synthesis", ("design", "w", "mode", "pipe"), tools), 0

    def add(design, top, w, mode, arch, pipe, params, vectors=None, **kw):
        nonlocal failed
        if rows.known(design, w, MODES[mode] if mode is not None else None, pipe):
            failed += rows[-1]["netlist_simulation"] is False
            return
        cells, net = synth(top, params, **kw)
        sim = None if vectors is None else netlist_passes(net, vectors, arch, pipe)
        failed += sim is False
        rows.append({"design": design, "top": top, "w": w, "mode": MODES[mode] if mode is not None else None, "pipe": pipe, **cells,
                     "netlist_simulation": sim, "vector_set": vectors})
        print(f"{design:26s} W={w:2d} {MODES[mode] if mode is not None else '-':5s} PIPE={pipe}: {cells['lut']:5d} LUT {cells['ff']:4d} FF {cells['carry4']:3d} CARRY4"
              + (f" {cells['dsp']} DSP" if cells["dsp"] else "") + (f" {cells['lut_ram']} LUTRAM" if cells["lut_ram"] else "")
              + ("" if sim is None else f"   netlist {'passes' if sim else 'FAILS'} {vectors}"), flush=True)

    ws = [(0, 8)] if a.quick else [(0, 8), (0, 10), (0, 12), (0, 16), (1, 12), (1, 16)]
    for mode, w in ws:
        for arch, name in ((1, "compact"), (0, "fig5")):
            add(name, "pdct8_core", w, mode, arch, 0, {"W": w, "MODE": mode, "ARCH": arch, "PIPE": 0}, VECTORS[mode, w])
    for pipe in ((4,) if a.quick else (1, 2, 3, 4)):
        add("compact", "pdct8_core", 8, 0, 1, pipe, {"W": 8, "MODE": 0, "ARCH": 1, "PIPE": pipe}, VECTORS[0, 8])
    if not a.quick:
        add("compact", "pdct8_core", 16, 1, 1, 4, {"W": 16, "MODE": 1, "ARCH": 1, "PIPE": 4}, VECTORS[1, 16])
        for mode, w in VECTORS_2D:
            for arch, name in ((1, "compact"), (0, "fig5")):
                add(f"2-D {name}", "pdct8_2d", w, mode, arch, 0, {"W": w, "MODE": mode, "ARCH": arch, "PIPE": 0}, VECTORS_2D[mode, w])
        add("2-D compact", "pdct8_2d", 12, 0, 1, 4, {"W": 12, "MODE": 0, "ARCH": 1, "PIPE": 4}, VECTORS_2D[0, 12])
        for twod, name in ((0, "8-point"), (1, "2-D")):
            add(f"{name} with AXI4-Stream ports", "pdct_axis", 12, 0, 1, 0, {"TWOD": twod, "W": 12, "MODE": 0, "ARCH": 1, "PIPE": 0},
                sources=[*rtl(), ROOT / "rtl/axis/pdct_axis.v"])
        for w in (8, 12, 16):
            src = [ROOT / "experiments/baseline/dct8_evenodd.v"]
            for extra, name in (("-nodsp", "even-odd, LUT multipliers"), ("", "even-odd, DSP slices")):
                add(name, "dct8_evenodd", w, None, 0, 0, {"W": w, "CW": w}, sources=src, extra=extra,
                    tag=f"evenodd_w{w}{extra}")
        # the units on their own, W = 8, paper's constants
        for design, top, params in (("unit: rotation, Fig. 5", "pdct_rot", {}), ("unit: rotation, folded", "pdct_rotf", {}),
                                    ("unit: control store", "pdct8c_ctrl", {}), ("unit: stage 1, Fig. 5", "pdct8_stage1", {}),
                                    ("unit: stage 2, Fig. 5", "pdct8_stage2", {}), ("unit: stage 3, Fig. 5", "pdct8_stage3", {}),
                                    ("unit: stage 4, Fig. 5", "pdct8_stage4", {}), ("unit: stage 1, compact", "pdct8c_stage1", {}),
                                    ("unit: stage 2, compact", "pdct8c_stage2", {}), ("unit: stage 3, compact", "pdct8c_stage3", {}),
                                    ("unit: stage 4, compact", "pdct8c_stage4", {})):
            p = {"MODE": 0} if top in ("pdct8c_ctrl",) else ({"W": 8} if top in ("pdct8_stage1", "pdct8_stage2", "pdct8c_stage1", "pdct8c_stage3")
                                                              else {"W": 8, "MODE": 0})
            add(design, top, 8, 0, 0, 0, {**p, **params})
        add("with on-chip self-test", "pdct8_selftest", 8, 0, 1, 0, {"W": 8, "MODE": 0, "ARCH": 1, "PIPE": 0})
    write(a, "synthesis", {"tools": tools, "flow": "synth_xilinx -family xc7 -flatten, out of context", "rows": rows})
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
