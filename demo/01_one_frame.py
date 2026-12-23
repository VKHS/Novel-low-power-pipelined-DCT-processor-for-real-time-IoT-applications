#!/usr/bin/env python3
"""One frame of eight samples on its way through the compact pipeline, clock by clock.

    python3 demo/01_one_frame.py
"""
import numpy as np

from demo_tools import Demo

from pdct import compact8, core8, folded
from pdct.core8 import Config
from pdct.reference import dct

d = Demo(__doc__)
cfg = Config(w=12, mode="paper")
frame = [52, 55, 61, 66, 70, 61, 64, 73]
p = compact8.Compact8(cfg)
print(f"input frame {frame}, W = {cfg.w}, {cfg.F} fraction bits, constants of the paper")
print()
print("clock  in  | stage 1 out  stage 2 out  stage 3 out | operand A  operand B  unit computes | out")
print("-" * 100)
out = []
for t in range(8 + compact8.LATENCY):
    x = frame[t] if t < 8 else 0
    s, c = p.s, p.s.C
    o1, o2, o3 = s.O1, s.O2, s.O3                           # register contents during this clock
    o, sa, sb = compact8.OPERANDS[c]
    src = {"IN": s.O3, "LN3": s.LN[3], "HA": s.HA, "HB": s.HB, "HC": s.HC, "HD": s.HD, None: None}
    a, b = src[sa], src[sb]
    k = folded.SCHEDULE[o][0]
    busy = 15 <= t < 23                                     # the eight clocks in which this frame's operands enter
    unit = (f"X{o} by COR.{k}" if k else f"X{o} passes") if busy else ""
    y, valid = p.step(x)
    f = lambda v: "" if v is None else f"{v / 2 ** cfg.F:9.3f}"          # noqa: E731
    show = lambda v, lo, hi: f(v) if lo <= t < hi else ""                # noqa: E731
    print(f"{t:4d} {x if t < 8 else '':>4} | {show(o1, 3, 11):>11}  {show(o2, 8, 16):>11}  {show(o3, 11, 19):>11} | "
          f"{f(a) if busy else '':>9}  {f(b) if busy else '':>9}  {unit:13s} | {f'X{len(out)} = {f(y).strip()}' if valid else ''}")
    if valid:
        out.append(y)
ref = core8.dct8_fixed(np.array(frame), cfg)
exact = dct(np.array(frame, float)) / np.sqrt(2)
print()
print("k        processor    exact DCT / sqrt 2")
for k in range(8):
    print(f"{k}     {out[k] / 2 ** cfg.F:12.3f}  {exact[k]:12.3f}")
d.check("the pipeline returns the words of the bit-accurate model", out == ref.tolist())
d.check("every output lies within 1.5 LSB + 0.4 % of the exact DCT", all(
    abs(v / 2 ** cfg.F - e) < 1.5 / 2 ** cfg.F + 0.004 * np.abs(exact).max() for v, e in zip(out, exact)))
d.check(f"X0 leaves {compact8.LATENCY} clocks after x0 entered", len(out) == 8)
d.finish()
