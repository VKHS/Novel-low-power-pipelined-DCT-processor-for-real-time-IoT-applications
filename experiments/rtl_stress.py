#!/usr/bin/env python3
"""Random stress runs of the RTL: both architectures side by side against an integer reference.

Frames of six kinds, paused input (0 to 90 % of the clocks) and resets at random moments; the
valid flag, the word and the output index are checked in every clock (Verilator,
sim/verilator/stress.cpp; reference: sim/verilator/reference.h).

    python3 experiments/rtl_stress.py            # -> results/rtl_stress.json
    python3 experiments/rtl_stress.py --quick
"""
from __future__ import annotations

import json
import sys

from common import ROOT, args, run, verilate, write

CORE = [(8, 0, 0), (8, 0, 4), (10, 0, 0), (12, 0, 1), (12, 1, 0), (14, 1, 2), (16, 0, 3), (16, 1, 0), (16, 1, 4)]
TWOD = [(10, 0, 0), (12, 0, 0), (12, 0, 4), (16, 1, 0), (16, 1, 2)]


def main() -> int:
    a = args(__doc__)
    rows, failed = [], 0
    jobs = [("stress_core", c, 1_000_000) for c in CORE] + [("stress_2d", c, 100_000) for c in TWOD]
    if a.quick:
        jobs = [("stress_core", (8, 0, 0), 20_000), ("stress_core", (16, 1, 4), 20_000), ("stress_2d", (12, 0, 0), 2_000)]
    for i, (top, (w, mode, pipe), frames) in enumerate(jobs):
        exe = verilate(top, [ROOT / "sim/verilator/stress_tops.v"], "stress.cpp", {"W": w, "MODE": mode, "PIPE": pipe},
                       defines=["TWOD"] if top == "stress_2d" else [])
        r = json.loads(run([exe, w, mode, pipe, frames, 1000 + i], check=False).stdout)
        rows.append({"design": "pdct8_2d" if top == "stress_2d" else "pdct8_core", "w": w,
                     "mode": ("paper", "fine")[mode], "pipe": pipe, "seed": 1000 + i, **r})
        bad = r["word_mismatches"] + r["valid_mismatches"]
        failed += bad != 0
        print(f"{rows[-1]['design']:10s} W={w:2d} {rows[-1]['mode']:5s} PIPE={pipe}: {r['frames']:,} frames, {r['clocks']:,} clocks "
              f"({r['paused_clocks']:,} paused), {r['resets']} resets, {r['words_compared']:,} words, {bad} errors", flush=True)
    keys = ("frames", "clocks", "paused_clocks", "resets", "words_compared", "word_mismatches", "valid_mismatches")
    write(a, "rtl_stress", {"rows": rows, "total": {k: sum(r[k] for r in rows) for k in keys}})
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
