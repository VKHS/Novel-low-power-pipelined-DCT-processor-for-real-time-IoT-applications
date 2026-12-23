#!/usr/bin/env python3
"""Exhaustive check of the rotation units: every pair of W-bit operands through every output.

The RTL of the folded unit (compact architecture, every pipeline depth) and of the unit of
Fig. 5 is compiled with Verilator and compared with a 64-bit integer reference written directly
from Figs. 5 and 6 (sim/verilator/rot_exhaustive.cpp).

    python3 experiments/rtl_exhaustive.py            # W = 8, 10, 12  -> results/rtl_exhaustive.json
    python3 experiments/rtl_exhaustive.py --quick    # W = 8, prints only
"""
from __future__ import annotations

import sys

from common import ROOT, args, run, verilate, write


def cases(quick: bool):
    out = [("folded", 8, m, p) for m in (0, 1) for p in ((0, 4) if quick else (0, 1, 2, 3, 4))]
    out += [("fig5", 8, m, 0) for m in (0, 1)]
    if not quick:
        out += [(u, w, m, 0) for w in (10, 12) for u in ("folded", "fig5") for m in (0, 1)]
    return out


def main() -> int:
    a = args(__doc__)
    rows, failed = [], 0
    for unit, w, mode, pipe in cases(a.quick):
        params = {"W": w, "MODE": mode, **({"PIPE": pipe} if unit == "folded" else {})}
        exe = verilate(f"rot_{unit}", [ROOT / "sim/verilator/rot_unit.v"], "rot_exhaustive.cpp", params,
                       defines=["FIG5"] if unit == "fig5" else [])
        r = run([exe, w, mode, pipe], check=False)
        pairs, outputs, bad = (int(v) for v in r.stdout.split())
        rows.append({"unit": unit, "w": w, "mode": ("paper", "fine")[mode], "pipe": pipe,
                     "operand_pairs": pairs, "outputs_compared": outputs, "mismatches": bad})
        failed += bad != 0 or pairs != 1 << (2 * w)
        print(f"{unit:6s} W={w:2d} {rows[-1]['mode']:5s} PIPE={pipe}: {pairs:,} operand pairs, "
              f"{outputs:,} outputs compared, {bad} mismatches", flush=True)
    write(a, "rtl_exhaustive", {"rows": rows, "total_outputs": sum(r["outputs_compared"] for r in rows)})
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
