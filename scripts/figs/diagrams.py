"""Block diagrams: register-level pipeline, rotation unit, 2-D processor, 16-point processor and
the verification flow.  Every register, line length, tap and phase comes from the models
(``pdct.pipeline8``, ``pdct.pipeline2d``, ``pdct.rotator``, ``pdct.core16``)."""
from __future__ import annotations

import numpy as np
from matplotlib.patches import Circle, Polygon

from pdct import pipeline2d, pipeline8, rotator

from . import style as S

# ------------------------------------------------------------------ primitives
REG_W, REG_H = 0.56, 0.42


def reg(ax, x, y, text, w=REG_W, h=REG_H, fs=7.6, fill=S.IO_FILL, edge=S.INK2, sub=None):
    """Register centred at (x, y), with the clock wedge of a flip-flop."""
    if sub:
        h = max(h, 0.62)
    S.box(ax, x - w / 2, y - h / 2, w, h, "", fill=fill, edge=edge, lw=1.0, radius=0.03)
    S.label(ax, x, y + (0.1 if sub else 0), text, fs=fs, color=S.INK, bold=True)
    if sub:
        S.label(ax, x, y - 0.1, sub, fs=6.2, color=S.INK2)
    ax.add_patch(Polygon([(x - 0.07, y - h / 2), (x + 0.07, y - h / 2), (x, y - h / 2 + 0.09)],
                         closed=True, facecolor="none", edgecolor=S.INK2, lw=0.7, zorder=4))


def line_reg(ax, x0, y, n, cell=0.2, h=0.36, text=None, taps=(), fs=7.4):
    """Shift line of ``n`` registers starting at x0 (data enters on the left)."""
    for i in range(n):
        S.box(ax, x0 + i * cell, y - h / 2, cell, h, "", fill=S.MEM_FILL, edge=S.MEM_EDGE, lw=0.8,
              radius=0.0, style="rect")
    for t in taps:
        xt = x0 + (t - 0.5) * cell
        S.label(ax, xt, y - h / 2 - 0.12, str(t), fs=6.2, color=S.MEM_EDGE)
    if text:
        S.label(ax, x0 + n * cell / 2, y + h / 2 + 0.16, text, fs=fs, color=S.INK)
    return x0 + n * cell


def bf(ax, x, y, r=0.2, text="±"):
    ax.add_patch(Circle((x, y), r, facecolor=S.BF_FILL, edgecolor=S.BF_EDGE, lw=1.2, zorder=4))
    S.label(ax, x, y, text, fs=10, color=S.BF_EDGE, bold=True)


def mux(ax, x, y, h=0.8, w=0.26, text=None):
    """Multiplexer: trapezoid with the wide side on the left, centred at (x, y)."""
    ax.add_patch(Polygon([(x - w / 2, y - h / 2), (x - w / 2, y + h / 2), (x + w / 2, y + h / 2 - 0.12),
                          (x + w / 2, y - h / 2 + 0.12)], closed=True, facecolor=S.CTL_FILL,
                         edgecolor=S.CTL_EDGE, lw=1.0, zorder=4))
    if text:
        S.label(ax, x, y, text, fs=6.4, color=S.INK2, rotation=90)


def ctl(ax, x, y, text, w=0.62, h=0.34):
    S.box(ax, x - w / 2, y - h / 2, w, h, text, fill=S.CTL_FILL, edge=S.CTL_EDGE, fs=7, lw=0.9, radius=0.04)


def wire(ax, pts, color=S.INK, lw=1.0, ls="-", arrow=True, ms=7):
    S.path(ax, pts, color=color, lw=lw, ls=ls, arrow_end=arrow, ms=ms)


def panel(ax, x0, x1, y0, y1, title, sub, fill="#fbfbfb"):
    S.box(ax, x0, y0, x1 - x0, y1 - y0, "", fill=fill, edge="#dedede", lw=0.9, radius=0.1, z=0)
    S.label(ax, x0 + 0.15, y1 - 0.22, title, fs=9.5, color=S.INK, bold=True, ha="left")
    S.label(ax, x0 + 0.15, y1 - 0.48, sub, fs=7.2, color=S.INK2, ha="left")


# ------------------------------------------------------------------ pipeline architecture
def vmux(ax, x, y, w=0.7, h=0.5):
    """Multiplexer with its inputs on top (wide side) and its output below, centred at (x, y)."""
    ax.add_patch(Polygon([(x - w / 2, y + h / 2), (x + w / 2, y + h / 2), (x + w / 2 - 0.13, y - h / 2),
                          (x - w / 2 + 0.13, y - h / 2)], closed=True, facecolor=S.CTL_FILL,
                         edgecolor=S.CTL_EDGE, lw=1.0, zorder=4))


def architecture(out) -> None:
    fig, ax = S.canvas(21.3, 7.6, scale=0.82)
    lat = {s["stage"]: s for s in _stage_rows()}
    Y = 4.0                                              # level of the main data path
    sub = dict(fs=7.2, color=S.INK2, ha="left")
    # ---------------------------------------------------------------- stage 1
    panel(ax, 0.75, 5.0, 1.25, 6.95, f"Stage 1 · {lat[1]['latency']} clocks", "pairs (x0, x7), (x1, x2), (x3, x4), (x5, x6)")
    S.label(ax, 0.05, Y + 0.28, "x(n)", fs=8.5, color=S.INK, ha="left", bold=True)
    S.label(ax, 0.05, Y - 0.24, "8 bit", fs=6.8, ha="left")
    wire(ax, [(0.05, Y), (0.95, Y)])
    S.box(ax, 0.95, Y - 0.25, 0.6, 0.5, "align", fill=S.IO_FILL, edge=S.INK2, fs=7.2, lw=0.9, radius=0.04)
    S.label(ax, 1.25, Y - 0.42, "\u226a W\u22129", fs=6.4)
    wire(ax, [(1.55, Y), (2.75, Y)])
    S.dot(ax, 1.75, Y)
    xe = line_reg(ax, 1.95, 5.75, 7, text="L7: x0 waits for x7")
    wire(ax, [(1.75, Y), (1.75, 5.75), (1.95, 5.75)])
    vmux(ax, 2.95, 4.85)
    wire(ax, [(xe, 5.75), (3.5, 5.75), (3.5, 5.38), (3.15, 5.38), (3.15, 5.1)], ms=6)
    wire(ax, [(2.95, 4.6), (2.95, Y + 0.2)], ms=6)
    bf(ax, 2.95, Y)
    reg(ax, 2.3, 2.55, "R1")
    wire(ax, [(1.75, Y), (1.75, 2.55), (2.02, 2.55)], ms=6)
    wire(ax, [(2.95, Y - 0.2), (2.95, 3.25), (2.3, 3.25), (2.3, 2.76)], ms=6)
    S.label(ax, 2.62, 3.37, "a \u2212 x", fs=6.4)
    wire(ax, [(2.58, 2.55), (2.65, 2.55), (2.65, 5.38), (2.75, 5.38), (2.75, 5.1)], ms=6)
    S.dot(ax, 3.35, Y)
    reg(ax, 3.75, 2.95, "R2", sub="x0 + x7", w=0.62)
    wire(ax, [(3.35, Y), (3.35, 2.95), (3.47, 2.95)], ms=6)
    mux(ax, 4.35, Y, h=1.3)
    wire(ax, [(3.15, Y), (4.22, Y)])
    S.label(ax, 3.75, Y + 0.14, "a + x", fs=6.4)
    wire(ax, [(4.03, 2.95), (4.1, 2.95), (4.1, 3.62), (4.22, 3.62)], ms=6)
    wire(ax, [(2.65, 2.55), (2.65, 1.95), (4.16, 1.95), (4.16, 3.43), (4.22, 3.43)], ms=6)
    S.dot(ax, 2.65, 2.55)
    reg(ax, 4.72, Y, "O1", w=0.42)
    wire(ax, [(4.48, Y), (4.51, Y)], arrow=False)
    ctl(ax, 1.4, 1.65, "ph1")
    # ---------------------------------------------------------------- stage 2
    panel(ax, 5.2, 8.5, 1.25, 6.95, f"Stage 2 · {lat[2]['latency']} clocks", "safe scaling, pairs four apart")
    wire(ax, [(4.93, Y), (5.45, Y)])
    S.box(ax, 5.45, Y - 0.25, 0.55, 0.5, "\u00f72", fill=S.HL_FILL, edge=S.HL_EDGE, fs=9, lw=1.0, radius=0.04)
    wire(ax, [(6.0, Y), (6.75, Y)])
    S.label(ax, 6.35, Y + 0.14, "y", fs=6.8)
    bf(ax, 6.95, Y)
    xe = line_reg(ax, 6.3, 5.7, 4, cell=0.25, text="F4: four clocks")
    wire(ax, [(6.95, Y + 0.2), (6.95, 4.9), (6.1, 4.9), (6.1, 5.7), (6.3, 5.7)], ms=6)
    wire(ax, [(xe, 5.7), (7.45, 5.7), (7.45, 4.6), (7.05, 4.6), (7.05, Y + 0.18)], ms=6)
    S.label(ax, 7.6, 5.15, "a\u2082", fs=7.2, color=S.INK2)
    mux(ax, 7.65, Y, h=0.9)
    wire(ax, [(7.15, Y), (7.52, Y)])
    reg(ax, 8.12, Y, "O2", w=0.42)
    wire(ax, [(7.78, Y), (7.91, Y)], arrow=False)
    S.label(ax, 6.85, 3.35, "phases 0\u20133, 7: F4 \u2190 y, O2 \u2190 a\u2082\nphases 4\u20136: F4 \u2190 a\u2082 \u2212 y, O2 \u2190 a\u2082 + y",
            fs=6.5, color=S.INK2, va="top")
    S.label(ax, 6.85, 2.65, "\u00f72 = (z \u226b 1) | (z & 1)", fs=6.5, color=S.HL_EDGE, va="top")
    ctl(ax, 5.85, 1.65, "ph2")
    # ---------------------------------------------------------------- stage 3
    panel(ax, 8.7, 12.15, 1.25, 6.95, f"Stage 3 · {lat[3]['latency']} clocks", "\u221a2/2 on x\u20334 and x\u20337, pairs two apart")
    wire(ax, [(8.33, Y), (8.9, Y)])
    S.box(ax, 8.9, Y - 0.3, 0.82, 0.6, "\u00f72 or\n\u00d70.1011\u2082", fill=S.HL_FILL, edge=S.HL_EDGE, fs=7, lw=1.0, radius=0.04)
    wire(ax, [(9.72, Y), (10.35, Y)])
    S.dot(ax, 9.95, Y)
    xe = line_reg(ax, 10.0, 5.7, 2, cell=0.25, text="L2: two clocks")
    wire(ax, [(9.95, Y), (9.95, 5.7), (10.0, 5.7)])
    bf(ax, 10.55, Y)
    wire(ax, [(xe, 5.7), (10.7, 5.7), (10.7, 4.85), (10.6, 4.85), (10.6, Y + 0.19)], ms=6)
    reg(ax, 10.55, 2.75, "Q1")
    reg(ax, 11.25, 2.75, "Q2")
    wire(ax, [(10.55, Y - 0.2), (10.55, 2.96)], ms=6)
    wire(ax, [(10.55, 3.35), (11.25, 3.35), (11.25, 2.96)], ms=6)
    mux(ax, 11.45, Y, h=1.0)
    wire(ax, [(10.75, Y), (11.32, Y)])
    reg(ax, 11.86, Y, "O3", w=0.42)
    wire(ax, [(11.58, Y), (11.65, Y)], arrow=False)
    S.label(ax, 9.3, 3.25, "\u00d70.1011\u2082 at phases 3, 7\nexact product,\nround half to odd", fs=6.5, color=S.INK2, va="top")
    ctl(ax, 9.3, 1.65, "ph3")
    # ---------------------------------------------------------------- stage 4
    panel(ax, 12.35, 20.45, 1.25, 6.95, f"Stage 4 \u00b7 {lat[4]['latency']} clocks", "one rotation unit shared by COR.1, COR.2, COR.3")
    wire(ax, [(12.07, Y), (12.55, Y)], arrow=False)
    S.dot(ax, 12.55, Y)
    cell, x0, yd = 0.22, 12.7, 5.3
    line_reg(ax, x0, yd, 9, cell=cell, taps=(1, 4, 7, 9))
    S.label(ax, x0, yd + 0.36, "DL: input line", fs=7.4, color=S.INK, ha="left")
    tap = lambda t: x0 + (t - 0.5) * cell                                        # noqa: E731
    wire(ax, [(12.55, Y), (12.55, yd), (x0, yd)])
    mux(ax, 13.8, 4.45, h=0.6)
    wire(ax, [(tap(1), yd - 0.3), (tap(1), 4.58), (13.67, 4.58)], arrow=False)
    wire(ax, [(tap(4), yd - 0.3), (tap(4), 4.38), (13.67, 4.38)], arrow=False)
    S.label(ax, 13.8, 4.0, "tap 1 or 4", fs=6.2, color=S.INK2)
    S.box(ax, 14.1, 2.45, 3.85, 2.45, "", fill="#fff8f3", edge=S.MR_EDGE, lw=1.0, radius=0.08, z=1)
    S.label(ax, 16.02, 4.68, "phases 4, 5, 7 start COR.2, COR.1, COR.3", fs=6.8, color=S.MR_EDGE)
    wire(ax, [(12.55, Y), (12.55, 3.5), (14.22, 3.5)], ms=6)
    S.label(ax, 13.35, 3.62, "re: x\u2034 now", fs=6.3, color=S.INK2)
    wire(ax, [(13.93, 4.45), (14.08, 4.45), (14.08, 4.12), (14.22, 4.12)], ms=5)
    S.label(ax, 14.16, 4.27, "im", fs=6.3, color=S.INK2, ha="left")
    S.box(ax, 14.22, 3.2, 0.62, 1.15, "RSU\n\u00d7U\u2096", fill=S.MR_FILL, edge=S.MR_EDGE, fs=7, lw=1.0, radius=0.04)
    reg(ax, 15.12, 3.78, "PA", w=0.46, h=0.75)
    S.box(ax, 15.45, 3.2, 0.82, 1.15, "a\u2096 + jb\u2096\nrotation", fill=S.MR_FILL, edge=S.MR_EDGE, fs=7, lw=1.0, radius=0.04)
    reg(ax, 16.55, 3.78, "PB", w=0.46, h=0.75)
    S.box(ax, 16.88, 3.2, 0.72, 1.15, "RSD\n\u00d7D\u2096\nround", fill=S.MR_FILL, edge=S.MR_EDGE, fs=7, lw=1.0, radius=0.04)
    for xa, xb in ((14.84, 14.89), (15.35, 15.45), (16.27, 16.32), (16.78, 16.88)):
        wire(ax, [(xa, 3.78), (xb, 3.78)], ms=5)
    S.label(ax, 15.12, 3.28, "kA", fs=6.3, color=S.INK2)
    S.label(ax, 16.55, 3.28, "kB", fs=6.3, color=S.INK2)
    S.label(ax, 16.02, 2.7, "re and im in parallel; k selects the shift-add terms", fs=6.4, color=S.INK2)
    reg(ax, 18.25, 3.78, "PC", w=0.46, h=0.75)
    wire(ax, [(17.6, 3.78), (18.02, 3.78)], ms=6)
    # output ordering: RE and IM lines and the output multiplexer
    S.box(ax, 18.75, 2.35, 1.05, 2.7, "", fill=S.IO_FILL, edge=S.INK2, lw=1.0, radius=0.06)
    line_reg(ax, 18.9, 4.2, 2, cell=0.2, h=0.26)
    S.label(ax, 19.27, 4.55, "RE \u00d72", fs=6.4, color=S.MEM_EDGE)
    line_reg(ax, 18.85, 3.35, 6, cell=0.13, h=0.26)
    S.label(ax, 19.27, 3.7, "IM \u00d76", fs=6.4, color=S.MEM_EDGE)
    mux(ax, 19.62, 2.85, h=0.6, w=0.2)
    S.label(ax, 19.12, 2.62, "output\nmux", fs=6.2, color=S.INK2)
    wire(ax, [(18.48, 3.95), (18.75, 3.95)], ms=5)
    wire(ax, [(18.48, 3.6), (18.75, 3.6)], ms=5)
    S.label(ax, 18.62, 4.08, "re", fs=6, color=S.INK2)
    S.label(ax, 18.62, 3.47, "im", fs=6, color=S.INK2)
    wire(ax, [(tap(7), yd + 0.18), (tap(7), 5.95), (19.05, 5.95), (19.05, 5.05)], ms=5)
    wire(ax, [(tap(9), yd + 0.18), (tap(9), 6.12), (19.5, 6.12), (19.5, 5.05)], ms=5)
    S.label(ax, 16.6, 6.25, "taps 7 and 9: X0 and X4, which need no rotation", fs=6.6, color=S.INK2)
    reg(ax, 20.12, Y, "OUT", w=0.5)
    wire(ax, [(19.72, 2.85), (19.95, 2.85), (19.95, Y - 0.35), (20.12, Y - 0.35), (20.12, Y - 0.21)], ms=5)
    wire(ax, [(20.37, Y), (20.75, Y)], ms=6)
    S.label(ax, 20.6, Y + 0.25, "X(k)", fs=8.5, color=S.INK, ha="left", bold=True)
    ctl(ax, 13.0, 1.65, "ph4")
    # ---------------------------------------------------------------- control
    for xc in (1.4, 5.85, 9.3, 13.0):
        ax.plot([xc, xc], [1.48, 1.0], color=S.CTL_EDGE, lw=0.9, ls=(0, (3, 2)))
    ax.plot([1.4, 13.0], [1.0, 1.0], color=S.CTL_EDGE, lw=0.9, ls=(0, (3, 2)))
    ax.plot([1.4, 1.4], [1.0, 0.75], color=S.CTL_EDGE, lw=0.9, ls=(0, (3, 2)))
    S.box(ax, 0.75, 0.25, 19.7, 0.5, "", fill=S.CTL_FILL, edge=S.CTL_EDGE, lw=0.9, radius=0.06)
    S.label(ax, 0.95, 0.5, "in_valid is the clock enable of every register and of the four 3-bit stage controllers "
            f"(phase of stage s = (t \u2212 {', '.join(str(pipeline8.OFFSET[s]) for s in (1, 2, 3, 4))}) mod 8 for s = 1, 2, 3, 4); "
            f"out_valid after {pipeline8.LATENCY} enabled clocks; the input may pause on any clock", fs=7.4, color=S.INK, ha="left")
    ax.set_xlim(-0.1, 21.2)
    ax.set_ylim(0.1, 7.15)
    S.save(fig, out)


def _stage_rows():
    from pdct import analysis
    return analysis.stage_timing()


# ------------------------------------------------------------------ rotation unit
def rotation_unit(out, ev) -> None:
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(15.5, 8.3))
    gs = fig.add_gridspec(2, 3, height_ratios=[0.78, 1.0], width_ratios=[1.25, 1, 1], hspace=0.3, wspace=0.32)
    ax = fig.add_subplot(gs[0, :])
    ax.set_xlim(0, 17.6)
    ax.set_ylim(0.05, 4.0)
    ax.set_aspect("equal")
    ax.axis("off")
    S.panel_label(ax, "a", x=0.0, y=0.98)
    mode = rotator.MODES["paper"]
    minus = lambda t: t.replace("-", "\u2212")                                      # noqa: E731
    S.label(ax, 0.05, 3.0, "w = x\u2034 now\n(real part)", fs=7.6, color=S.INK, ha="left")
    S.label(ax, 0.05, 1.5, "DL tap\n(imaginary part)", fs=7.6, color=S.INK, ha="left")
    wire(ax, [(1.3, 3.0), (1.75, 3.0)])
    wire(ax, [(1.3, 1.5), (1.75, 1.5)])
    S.box(ax, 1.75, 0.85, 2.75, 2.8, "", fill=S.MR_FILL, edge=S.MR_EDGE, lw=1.1, radius=0.06)
    S.label(ax, 3.12, 3.38, "RSU: P = U\u2096 p, Q = U\u2096 q", fs=8.2, color=S.INK, bold=True)
    for k, y in ((1, 2.8), (2, 2.25), (3, 1.7)):
        S.label(ax, 3.12, y, f"U{k} = " + _terms(mode.rotations[k].rsu), fs=7.2, color=S.INK2)
    S.label(ax, 3.12, 1.1, f"exact, G = {mode.G} guard bits", fs=6.8, color=S.INK2)
    wire(ax, [(4.5, 2.25), (4.85, 2.25)])
    reg(ax, 5.13, 2.25, "PA", w=0.55, h=1.4)
    wire(ax, [(5.41, 2.25), (5.75, 2.25)])
    S.box(ax, 5.75, 0.85, 3.3, 2.8, "", fill=S.MR_FILL, edge=S.MR_EDGE, lw=1.1, radius=0.06)
    S.label(ax, 7.4, 3.38, "Gaussian-integer rotation", fs=8.2, color=S.INK, bold=True)
    S.label(ax, 7.4, 2.98, "R = a\u2096P \u2212 b\u2096Q,   I = b\u2096P + a\u2096Q", fs=7.4, color=S.INK)
    for k, y in ((1, 2.45), (2, 1.95), (3, 1.45)):
        r = mode.rotations[k]
        sg = "+" if r.b >= 0 else "\u2212"
        S.label(ax, 7.4, y, minus(f"COR.{k}: {r.a} {sg} j{abs(r.b)}   (angle {np.degrees(np.arctan2(r.b, r.a)):+.3f}\u00b0)"),
                fs=7.2, color=S.INK2)
    S.label(ax, 7.4, 1.05, "shift-add, no multiplier", fs=6.8, color=S.INK2)
    wire(ax, [(9.05, 2.25), (9.4, 2.25)])
    reg(ax, 9.68, 2.25, "PB", w=0.55, h=1.4)
    wire(ax, [(9.96, 2.25), (10.3, 2.25)])
    S.box(ax, 10.3, 0.85, 4.0, 2.8, "", fill=S.MR_FILL, edge=S.MR_EDGE, lw=1.1, radius=0.06)
    S.label(ax, 12.3, 3.38, "RSD: D\u2096 R and D\u2096 I, round half to even", fs=8.2, color=S.INK, bold=True)
    for k, y in ((1, 2.8), (2, 2.25), (3, 1.7)):
        r = mode.rotations[k]
        im = "" if r.rsd_im == r.rsd_re else "   (imaginary: \u2212D)"
        S.label(ax, 12.3, y, f"D{k} = " + _terms(r.rsd_re) + im, fs=7.2, color=S.INK2)
    S.label(ax, 12.3, 1.1, f"E = {mode.E} guard bits; the signs of X7, X2, X6 included", fs=6.8, color=S.INK2)
    wire(ax, [(14.3, 2.25), (14.65, 2.25)])
    reg(ax, 14.93, 2.25, "PC", w=0.55, h=1.4)
    wire(ax, [(15.21, 2.7), (15.6, 2.7)])
    wire(ax, [(15.21, 1.8), (15.6, 1.8)])
    S.label(ax, 15.7, 2.95, "COR.1 \u2192 X1, X7\nCOR.2 \u2192 X2, X6\nCOR.3 \u2192 X3, X5", fs=7.2, color=S.INK, ha="left", va="top")
    S.label(ax, 15.7, 1.55, "to the RE and IM\nlines, output mux", fs=6.8, color=S.INK2, ha="left", va="top")
    S.label(ax, 8.8, 0.38, "a rotation enters on each clock it is needed (3 of 8 clocks); its index k travels with the data in kA, kB",
            fs=7.4, color=S.INK2)
    # ---------------------------------------------------------- (b) gain errors: Fig. 6 as drawn vs used
    axb = fig.add_subplot(gs[1, 0])
    S.panel_label(axb, "b")
    note = {r["k"]: r for r in ev["constants"]["fig6_note"]}
    rows = {m: {r["k"]: r for r in ev["constants"][m]["rotations"]} for m in ("paper", "fine")}
    ks = [1, 2, 3]
    yb = np.arange(3)
    h = 0.26
    vals = [("Fig. 6 as drawn", [100 * note[k]["relative_error"] for k in ks], S.QUOTED),
            ("this repository, paper's constants", [100 * rows["paper"][k]["gain_err"] for k in ks], S.S1),
            ("fine constants", [100 * rows["fine"][k]["gain_err"] for k in ks], S.S2)]
    for i, (name, v, c) in enumerate(vals):
        axb.barh(yb + (i - 1) * h, v, height=h * 0.9, color=c, label=name, zorder=3)
        for y, val in zip(yb + (i - 1) * h, v):
            axb.text(val + (0.6 if val >= 0 else -0.6), y, f"{val:+.3f} %".replace("-", "−"), va="center",
                     ha="left" if val >= 0 else "right", fontsize=7, color=S.INK)
    axb.set_yticks(yb, [f"COR.{k}" for k in ks])
    axb.invert_yaxis()
    axb.axvline(0, color=S.AXIS, lw=0.8)
    axb.set_xlim(-30, 30)
    axb.set_xlabel("gain error of the rotation (%)")
    axb.set_title("Radius scale-down: Fig. 6 against the constants used", loc="left")
    axb.legend(loc="upper left", fontsize=7)
    axb.grid(axis="y", visible=False)
    # ---------------------------------------------------------- (c) angle errors
    axc = fig.add_subplot(gs[1, 1])
    S.panel_label(axc, "c")
    for m, mk in (("paper", "o"), ("fine", "s")):
        r8 = ev["constants"][m]["rotations"]
        r16 = [r for r in ev["constants"][m]["sixteen"] if r["unit"] == "A"]
        xs = [r["angle_deg"] for r in r8] + [r["angle_deg"] for r in r16]
        ys = [abs(r["angle_err_rad"]) for r in r8] + [abs(r["angle_err_rad"]) for r in r16]
        axc.scatter(xs, ys, s=46, color=S.MODE_COLOR[m], marker=mk, edgecolor=S.SURFACE, linewidth=1.2, zorder=3,
                    label=S.MODE_LABEL[m])
        for r in r8 + r16:
            axc.annotate(r["name"], (r["angle_deg"], abs(r["angle_err_rad"])), textcoords="offset points",
                         xytext=(5, 3), fontsize=6.4, color=S.INK2)
    axc.set_yscale("log")
    axc.set_xlabel("rotation angle (degrees)")
    axc.set_ylabel("|angle error| (rad)")
    axc.set_title("Angle errors, 8- and 16-point rotations", loc="left")
    axc.legend(loc="center left", fontsize=7)
    # ---------------------------------------------------------- (d) shift-add cost
    axd = fig.add_subplot(gs[1, 2])
    S.panel_label(axd, "d")
    labels, wb = [], 0.36
    for i, m in enumerate(("paper", "fine")):
        rr = ev["constants"][m]["rotations"]
        tot = [r["rsu_terms"] + r["rot_terms"] + r["rsd_terms"] for r in rr]
        axd.bar(np.arange(3) + (i - 0.5) * wb, tot, width=wb * 0.9, color=S.MODE_COLOR[m], label=S.MODE_LABEL[m], zorder=3)
        for x, t, r in zip(np.arange(3) + (i - 0.5) * wb, tot, rr):
            axd.text(x, t + 0.3, f"{r['rsu_terms']}+{r['rot_terms']}+{r['rsd_terms']}", ha="center", fontsize=6.6, color=S.INK)
    axd.set_xticks(np.arange(3), ["COR.1", "COR.2", "COR.3"])
    axd.set_ylabel("shift-add terms (RSU + rotation + RSD)")
    axd.set_title("Cost of each rotation", loc="left")
    axd.set_ylim(0, 17)
    axd.legend(loc="upper center", fontsize=7, ncol=2)
    axd.grid(axis="x", visible=False)
    S.save(fig, out)


def _terms(terms) -> str:
    sup = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")
    out = []
    for i, (sh, sg) in enumerate(terms):
        t = "1" if sh == 0 else "2" + f"-{sh}".translate(sup)
        out.append((("−" if sg < 0 else "") if i == 0 else (" − " if sg < 0 else " + ")) + t)
    return "".join(out)


# ------------------------------------------------------------------ 2-D processor
def processor_2d(out) -> None:
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(15.5, 7.6))
    gs = fig.add_gridspec(2, 3, height_ratios=[0.72, 1], width_ratios=[1, 1, 1.6], hspace=0.22, wspace=0.28)
    ax = fig.add_subplot(gs[0, :])
    ax.set_xlim(0, 18.6)
    ax.set_ylim(0.05, 3.65)
    ax.set_aspect("equal")
    ax.axis("off")
    S.panel_label(ax, "a", x=0.0, y=0.98)
    y = 1.95
    S.label(ax, 0.05, y + 0.42, "pixels, raster\norder per block", fs=7.4, color=S.INK, ha="left")
    wire(ax, [(0.05, y - 0.2), (1.6, y - 0.2), (1.6, y), (1.85, y)])
    S.label(ax, 0.85, y - 0.45, "8 bit, one per clock", fs=6.8)
    S.box(ax, 1.85, y - 0.75, 3.1, 1.5, "", fill=S.BF_FILL, edge=S.BF_EDGE, lw=1.1, radius=0.08)
    S.label(ax, 3.4, y + 0.38, "row processor", fs=8.6, color=S.INK, bold=True)
    S.label(ax, 3.4, y - 0.02, "8-point pipeline, B_IN = 8", fs=7.2, color=S.INK2)
    S.label(ax, 3.4, y - 0.36, f"latency {pipeline8.LATENCY}", fs=7.2, color=S.INK2)
    wire(ax, [(4.95, y), (5.75, y)])
    S.label(ax, 5.35, y + 0.22, "W bit", fs=6.8)
    S.box(ax, 5.75, y - 1.1, 5.3, 2.2, "", fill=S.MEM_FILL, edge=S.MEM_EDGE, lw=1.1, radius=0.08)
    S.label(ax, 8.4, y + 0.8, "transpose memory: 64 words, one port", fs=8.4, color=S.INK, bold=True)
    S.label(ax, 8.4, y + 0.45, "each clock: read the old word, write the new one, same address", fs=7.0, color=S.INK2)
    S.label(ax, 8.4, y + 0.08, "address = i  (even blocks)", fs=7.2, color=S.INK)
    S.label(ax, 8.4, y - 0.24, "address = {i[2:0], i[5:3]}  (odd blocks)", fs=7.2, color=S.INK)
    S.label(ax, 8.4, y - 0.62, "the row order of one block is the column order of the next", fs=6.8, color=S.INK2)
    wire(ax, [(11.05, y), (11.85, y)])
    S.label(ax, 11.45, y + 0.22, "MR", fs=6.8)
    S.box(ax, 11.85, y - 0.75, 3.2, 1.5, "", fill=S.BF_FILL, edge=S.BF_EDGE, lw=1.1, radius=0.08)
    S.label(ax, 13.45, y + 0.38, "column processor", fs=8.6, color=S.INK, bold=True)
    S.label(ax, 13.45, y - 0.02, "8-point pipeline, B_IN = 9", fs=7.2, color=S.INK2)
    S.label(ax, 13.45, y - 0.36, "input rounded by one bit", fs=7.2, color=S.INK2)
    wire(ax, [(15.05, y), (15.85, y)])
    S.label(ax, 15.95, y + 0.22, "X(u, v): v outer,\nu inner; one per clock", fs=7.6, color=S.INK, ha="left")
    S.box(ax, 5.75, 0.12, 5.3, 0.48, "i = 0\u202663, p toggles per block; columns start after the first read",
          fill=S.CTL_FILL, edge=S.CTL_EDGE, fs=6.4, lw=0.9, radius=0.04)
    S.label(ax, 9.3, 3.45, f"latency {pipeline2d.LATENCY_2D} clocks = {pipeline8.LATENCY} (rows) + 64 (one block in memory) + 1 (read register) + {pipeline8.LATENCY} (columns)",
            fs=7.8, color=S.INK)
    # ---------------------------------------------------------- (b), (c) address maps
    for idx, (pp, title) in enumerate(((0, "even block: written in raster order"), (1, "odd block: written in transposed order"))):
        axm = fig.add_subplot(gs[1, idx])
        S.panel_label(axm, "bc"[idx])
        grid = np.zeros((8, 8), dtype=int)
        for i in range(64):
            addr = i if pp == 0 else ((i & 7) << 3) | (i >> 3)
            grid[addr // 8, addr % 8] = i
        axm.imshow(grid, cmap="Blues", vmin=-20, vmax=90)
        for r in range(8):
            for c in range(8):
                axm.text(c, r, str(grid[r, c]), ha="center", va="center", fontsize=6.4,
                         color=S.SURFACE if grid[r, c] > 52 else S.INK)
        axm.set_xticks(range(8), [str(c) for c in range(8)], fontsize=6.5)
        axm.set_yticks(range(8), [str(r * 8) for r in range(8)], fontsize=6.5)
        axm.set_xlabel("address mod 8")
        axm.set_ylabel("address, row start")
        axm.grid(False)
        axm.set_title(title, loc="left", fontsize=9)
        for sp in axm.spines.values():
            sp.set_visible(False)
    # ---------------------------------------------------------- (d) block timeline
    axt = fig.add_subplot(gs[1, 2])
    S.panel_label(axt, "d")
    L = pipeline8.LATENCY
    for b in range(4):
        t0 = 64 * b
        axt.barh(3, 64, left=t0, height=0.55, color=S.BF_EDGE if b % 2 == 0 else S.BF_FILL, edgecolor=S.SURFACE, lw=1.5)
        axt.text(t0 + 32, 3, f"block {b} in", ha="center", va="center", fontsize=7, color=S.SURFACE if b % 2 == 0 else S.INK)
        axt.barh(2, 64, left=t0 + L, height=0.55, color=S.MEM_EDGE if b % 2 == 0 else S.MEM_FILL, edgecolor=S.SURFACE, lw=1.5)
        axt.text(t0 + L + 32, 2, f"rows of {b} → memory", ha="center", va="center", fontsize=6.6,
                 color=S.SURFACE if b % 2 == 0 else S.INK)
        if b < 3:
            axt.barh(1, 64, left=t0 + L + 64 + 1, height=0.55, color=S.HL_EDGE if b % 2 == 0 else S.HL_FILL,
                     edgecolor=S.SURFACE, lw=1.5)
            axt.text(t0 + L + 64 + 1 + 32, 1, f"columns of {b} read", ha="center", va="center", fontsize=6.6,
                     color=S.SURFACE if b % 2 == 0 else S.INK)
            if b < 2:
                axt.barh(0, 64, left=t0 + pipeline2d.LATENCY_2D, height=0.55, color=S.S2 if b % 2 == 0 else S.MR_FILL,
                         edgecolor=S.SURFACE, lw=1.5)
                axt.text(t0 + pipeline2d.LATENCY_2D + 32, 0, f"X of block {b} out", ha="center", va="center", fontsize=6.6,
                         color=S.SURFACE if b % 2 == 0 else S.INK)
    axt.annotate("", xy=(pipeline2d.LATENCY_2D, -0.55), xytext=(0, -0.55),
                 arrowprops=dict(arrowstyle="<->", color=S.INK, lw=0.9))
    axt.text(pipeline2d.LATENCY_2D / 2, -0.85, f"{pipeline2d.LATENCY_2D} clocks", ha="center", va="top", fontsize=7.4, color=S.INK)
    axt.set_yticks([0, 1, 2, 3], ["output", "column\nprocessor in", "memory\nwrites", "pixels in"], fontsize=7.4)
    axt.set_ylim(-1.2, 3.5)
    axt.set_xlim(0, 300)
    axt.set_xlabel("clock")
    axt.set_title("Blocks back to back: one pixel in, one coefficient out per clock", loc="left", fontsize=9)
    axt.grid(axis="y", visible=False)
    S.save(fig, out)


# ------------------------------------------------------------------ 16-point processor
def dct16(out, ev) -> None:
    fig, ax = S.canvas(18.4, 7.4, scale=0.84)
    rows = {r["name"]: r for r in ev["constants"]["paper"]["sixteen"]}
    # input and stage 1
    S.label(ax, 0.1, 4.25, "x(n)\n16 samples\nin order", fs=7.8, color=S.INK, ha="left")
    wire(ax, [(0.1, 3.7), (2.2, 3.7), (2.65, 3.7)])
    panel(ax, 1.7, 4.2, 1.0, 6.6, "Stage 1", "x(n) \u00b1 x(15\u2212n)")
    S.dot(ax, 2.2, 3.7)
    xe = line_reg(ax, 2.3, 5.25, 5, cell=0.22, text="line: x(n) waits for x(15\u2212n)")
    wire(ax, [(2.2, 3.7), (2.2, 5.25), (2.3, 5.25)])
    wire(ax, [(xe, 5.25), (3.5, 5.25), (3.5, 4.4), (2.93, 4.4), (2.93, 3.98)], ms=6)
    bf(ax, 2.93, 3.7, r=0.28)
    S.label(ax, 2.95, 2.75, "s(n) = x(n) + x(15\u2212n)\nd(n) = x(n) \u2212 x(15\u2212n)", fs=7, color=S.INK2, va="top")
    # even branch
    wire(ax, [(3.21, 3.8), (3.85, 3.8), (3.85, 5.2), (4.6, 5.2)])
    S.label(ax, 3.6, 3.95, "s", fs=7, color=S.INK2)
    S.label(ax, 3.6, 3.43, "d", fs=7, color=S.INK2)
    S.box(ax, 4.6, 4.55, 7.4, 1.3, "", fill="#f1f7fe", edge=S.BF_EDGE, lw=1.1, radius=0.08)
    S.label(ax, 8.3, 5.6, "even half: the 8-point pipeline on s(n)/2", fs=8.6, color=S.INK, bold=True)
    for i, (t, sub) in enumerate((("stage 2", "8-pt stage 1"), ("stage 3", "8-pt stage 2"), ("stage 4", "8-pt stage 3"))):
        S.box(ax, 4.85 + i * 2.0, 4.7, 1.7, 0.6, f"{t}\n{sub}", fill=S.BF_FILL, edge=S.BF_EDGE, fs=7, lw=0.9, radius=0.04)
    wire(ax, [(6.55, 5.0), (6.85, 5.0)], ms=6)
    wire(ax, [(8.55, 5.0), (8.85, 5.0)], ms=6)
    wire(ax, [(10.55, 5.0), (12.6, 5.0)])
    # odd branch
    wire(ax, [(3.21, 3.6), (3.75, 3.6), (3.75, 2.2), (4.6, 2.2)])
    S.box(ax, 4.6, 1.15, 7.4, 2.45, "", fill="#fdf6f1", edge=S.MR_EDGE, lw=1.1, radius=0.08)
    S.label(ax, 8.3, 3.35, "odd half: DCT-IV of d(n) as a folded FFT", fs=8.6, color=S.INK, bold=True)
    S.box(ax, 4.85, 1.65, 1.7, 1.3, "stage 2\n÷2 of d(n)", fill=S.HL_FILL, edge=S.HL_EDGE, fs=6.8, lw=0.9, radius=0.04)
    S.box(ax, 6.85, 1.65, 1.7, 1.3, "stage 3\n(d3, d4), (d1, d6):\nbutterflies ×√2/2;\nd0, d2, d5, d7: ÷2", fill=S.BF_FILL, edge=S.BF_EDGE, fs=6.6, lw=0.9, radius=0.04)
    wire(ax, [(6.55, 2.3), (6.85, 2.3)], ms=6)
    wire(ax, [(8.55, 2.3), (8.85, 2.3)], ms=6)
    # unit A
    S.box(ax, 8.85, 1.35, 2.95, 1.9, "", fill=S.MR_FILL, edge=S.MR_EDGE, lw=1.1, radius=0.06)
    S.label(ax, 10.32, 3.02, "stage 4: rotation unit A", fs=7.8, color=S.INK, bold=True)
    for i, nm in enumerate(("O1", "O2", "O3", "O4")):
        r = rows[nm]
        S.label(ax, 10.32, 2.68 - 0.3 * i, f"{nm}: {r['a']} {'+' if r['b'] >= 0 else '−'} j{abs(r['b'])}, "
                f"{r['angle_deg']:+.3f}°".replace("-", "−"), fs=6.8, color=S.INK)
    S.label(ax, 10.32, 1.5, "gain √2/2 each", fs=6.6, color=S.INK2)
    wire(ax, [(11.8, 2.3), (12.6, 2.3)])
    # stage 5
    panel(ax, 12.6, 16.2, 1.0, 6.6, "Stage 5", "rotations and output butterflies")
    S.box(ax, 12.85, 4.4, 3.1, 1.3, "", fill=S.MR_FILL, edge=S.MR_EDGE, lw=1.1, radius=0.06)
    S.label(ax, 14.4, 5.45, "rotation unit B (8-point stage 4)", fs=7.4, color=S.INK, bold=True)
    for i, nm in enumerate(("E1", "E2", "E3")):
        r = rows[nm]
        S.label(ax, 14.4, 5.12 - 0.27 * i, f"COR.{i + 1}: {r['a']} {'+' if r['b'] >= 0 else '−'} j{abs(r['b'])}", fs=6.8, color=S.INK)
    S.box(ax, 12.85, 1.65, 3.1, 1.3, "unit-A outputs combined:\nX1, X3, X13, X15 sums;\nX5, X7, X9, X11 ×√2/2", fill=S.BF_FILL, edge=S.BF_EDGE, fs=6.8, lw=0.9, radius=0.04)
    S.label(ax, 14.4, 1.35, "sums need W + 1 bits before the ×√2/2", fs=6.4, color=S.INK2)
    wire(ax, [(15.95, 5.05), (16.6, 5.05)])
    wire(ax, [(15.95, 2.3), (16.6, 2.3)])
    S.label(ax, 16.7, 5.05, "X0, X2, …, X14", fs=8, color=S.INK, ha="left", bold=True)
    S.label(ax, 16.7, 2.3, "X1, X3, …, X15", fs=8, color=S.INK, ha="left", bold=True)
    S.label(ax, 16.7, 3.65, "outputs = DCT / 2", fs=7.4, color=S.INK2, ha="left")
    S.label(ax, 9.2, 0.45, "Seven rotations in two shared units, as in the paper's 16-point processor: four (π/32, 5π/32, "
            "−13π/32, −π/32) in stage 4, three (−π/16, π/8, 3π/16) in stage 5. "
            "Models: Python, MATLAB, HLS; no 16-point RTL here.", fs=7.4, color=S.INK)
    ax.set_ylim(0.2, 6.8)
    S.save(fig, out)


# ------------------------------------------------------------------ verification flow
def verification(out, ev) -> None:
    fig, ax = S.canvas(17.0, 7.4, scale=0.84)
    vec, X = ev["vectors"]["sets"], ev["experiments"]
    n_stream = sum(1 for e in vec.values() if e["kind"] in ("dct8", "dct2d8"))
    words = sum(e.get("outputs", e["frames"] * e["n"]) for e in vec.values())
    # centre: vectors
    S.box(ax, 6.6, 3.2, 3.8, 1.9, "", fill=S.MEM_FILL, edge=S.MEM_EDGE, lw=1.3, radius=0.1)
    S.label(ax, 8.5, 4.7, "golden vectors", fs=10, color=S.INK, bold=True)
    S.label(ax, 8.5, 4.28, f"{len(vec)} sets, {words:,} output words", fs=7.8, color=S.INK)
    S.label(ax, 8.5, 3.95, f"{n_stream} streamed with input pauses", fs=7.4, color=S.INK2)
    S.label(ax, 8.5, 3.62, "in.txt, out.txt, stim.hex, expect.hex", fs=7.2, color=S.INK2)
    S.label(ax, 8.5, 3.35, "manifest.json: first output clock", fs=7.2, color=S.INK2)
    S.label(ax, 8.5, 5.62, "faults injected into the models\nmust make vector sets fail", fs=7.4, color=S.INK2)
    # generators
    S.box(ax, 0.3, 5.3, 4.4, 1.5, "", fill=S.BF_FILL, edge=S.BF_EDGE, lw=1.1, radius=0.08)
    S.label(ax, 2.5, 6.45, "Python bit-accurate models", fs=8.6, color=S.INK, bold=True)
    S.label(ax, 2.5, 6.05, "core8, core16, dct2d", fs=7.4, color=S.INK2)
    S.label(ax, 2.5, 5.7, "write the vectors (pdct.vectors)", fs=7.4, color=S.INK2)
    S.box(ax, 0.3, 0.9, 4.4, 1.65, "", fill=S.BF_FILL, edge=S.BF_EDGE, lw=1.1, radius=0.08)
    S.label(ax, 2.5, 2.22, "Python cycle-accurate models", fs=8.6, color=S.INK, bold=True)
    S.label(ax, 2.5, 1.85, "pipeline8 (Fig. 5), compact8, pipeline2d:", fs=7.4, color=S.INK2)
    S.label(ax, 2.5, 1.55, "every register, clock by clock;", fs=7.4, color=S.INK2)
    S.label(ax, 2.5, 1.25, "equal to the bit-accurate models", fs=7.4, color=S.INK2)
    wire(ax, [(4.7, 6.05), (5.6, 6.05), (5.6, 4.7), (6.6, 4.7)], color=S.BF_EDGE, lw=1.3)
    wire(ax, [(4.7, 1.9), (5.6, 1.9), (5.6, 3.6), (6.6, 3.6)], color=S.BF_EDGE, lw=1.3, ls=(0, (4, 2)))
    S.box(ax, 0.3, 3.2, 4.4, 1.45, "", fill=S.HL_FILL, edge=S.HL_EDGE, lw=1.1, radius=0.08)
    S.label(ax, 2.5, 4.3, "generated files (pdct.emit)", fs=8.2, color=S.INK, bold=True)
    S.label(ax, 2.5, 3.92, "rotation units, control store and self-test in Verilog,", fs=7.0, color=S.INK2)
    S.label(ax, 2.5, 3.65, "constants for HLS and MATLAB:", fs=7.0, color=S.INK2)
    S.label(ax, 2.5, 3.38, "one source of every constant", fs=7.0, color=S.INK2)
    # tests that go past the vectors
    st, ex, ph = X["stress"], X["exhaustive"], X["photos"]
    S.box(ax, 6.6, 0.45, 3.8, 1.75, "", fill=S.MR_FILL, edge=S.MR_EDGE, lw=1.1, radius=0.08)
    S.label(ax, 8.5, 1.92, "beyond the vectors", fs=8.6, color=S.INK, bold=True)
    for i, t in enumerate((f"every operand pair: {ex['outputs'] / 1e6:.0f} million outputs", f"random frames, resets: {st['words_compared'] / 1e6:.0f} million words",
                           f"whole photographs: {ph['coefficients'] / 1e6:.1f} million coefficients", "stuck-at faults, synthesised netlists, bitstream")):
        S.label(ax, 8.5, 1.58 - 0.29 * i, t, fs=7.0, color=S.INK2)
    # consumers
    cons = [(6.15, "results page (JavaScript)", "own model of the pipeline,\nreplays the vectors in the browser", "CI: artifact"),
            (4.6, "HLS (C++)", "C simulation with the stand-in\nand the official ap_int headers", "CI: hls-csim"),
            (3.05, "MATLAB", "bit-accurate functions;\nrun_tests.m under Octave", "CI: octave"),
            (1.25, "RTL (Verilog)", "both architectures, every pipeline depth,\nstream wrapper, self-test: word by word and\nclock by clock in Icarus Verilog; Verilator lint", "CI: rtl, board, integration")]
    for y, title, sub, job in cons:
        h = 1.6 if y < 2 else 1.3
        S.box(ax, 12.3, y - h / 2, 4.4, h, "", fill=S.IO_FILL, edge=S.INK2, lw=1.0, radius=0.08)
        S.label(ax, 12.5, y + h / 2 - 0.27, title, fs=8.4, color=S.INK, bold=True, ha="left")
        S.label(ax, 12.5, y - (0.2 if h > 1.3 else 0.12), sub, fs=7.0, color=S.INK2, ha="left")
        S.label(ax, 16.55, y + h / 2 - 0.27, job, fs=6.8, color=S.MEM_EDGE, ha="right")
        ye = 1.65 if y < 2 else y
        wire(ax, [(10.4, 4.15), (11.3, 4.15), (11.3, ye), (12.3, ye)], color=S.MEM_EDGE, lw=1.2)
    wire(ax, [(10.4, 0.85), (12.3, 0.85)], color=S.MR_EDGE, lw=1.2)
    wire(ax, [(4.7, 3.45), (5.2, 3.45), (5.2, 2.7), (11.75, 2.7), (11.75, 4.25), (12.3, 4.25)], color=S.HL_EDGE, lw=1.1)
    wire(ax, [(11.75, 2.7), (12.3, 2.7)], color=S.HL_EDGE, lw=1.1)
    wire(ax, [(11.75, 2.7), (11.75, 1.3), (12.3, 1.3)], color=S.HL_EDGE, lw=1.1)
    S.label(ax, 8.5, 2.84, "generated files", fs=6.8, color=S.HL_EDGE)
    ax.set_ylim(0.3, 7.0)
    S.save(fig, out)
