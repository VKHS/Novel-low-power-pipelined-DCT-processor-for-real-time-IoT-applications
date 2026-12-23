"""The compact architecture: block diagram, schedule and control store.  Registers, shifts, tables
and widths come from ``pdct.compact8`` and ``pdct.folded``."""
from __future__ import annotations

from fractions import Fraction

from matplotlib.patches import Circle, Rectangle

from pdct import compact8, folded

from . import style as S
from .diagrams import line_reg, mux, reg, vmux, wire


def _add(ax, x, y, text, r=0.19):
    ax.add_patch(Circle((x, y), r, facecolor=S.BF_FILL, edgecolor=S.BF_EDGE, lw=1.2, zorder=4))
    S.label(ax, x, y, text, fs=10, color=S.BF_EDGE, bold=True)


def _panel(ax, x0, x1, y0, y1, title, sub):
    S.box(ax, x0, y0, x1 - x0, y1 - y0, "", fill="#fbfbfb", edge="#dedede", lw=0.9, radius=0.1, z=0)
    S.label(ax, x0 + 0.15, y1 - 0.24, title, fs=10, color=S.INK, bold=True, ha="left")
    S.label(ax, x0 + 0.15, y1 - 0.52, sub, fs=7.8, color=S.INK2, ha="left")


def architecture(out) -> None:
    ch = folded.CHAINS["paper"]
    fig, ax = S.canvas(16.3, 10.35, scale=0.76)
    Y, T, t8 = 7.1, 8.95, dict(fs=7.8, color=S.INK2)
    # ---------------------------------------------------------------- stage 1
    _panel(ax, 0.85, 5.6, 5.3, 10.1, "Stage 1", "one adder for the sums, one for the differences")
    S.label(ax, 0.02, Y + 0.28, "x(n)", fs=9, color=S.INK, ha="left", bold=True)
    wire(ax, [(0.02, Y), (1.0, Y)])
    S.box(ax, 1.0, Y - 0.24, 0.62, 0.48, "align", edge=S.INK2, fs=7.8, lw=0.9, radius=0.04)
    wire(ax, [(1.62, Y), (3.01, Y)])
    S.dot(ax, 1.95, Y)
    line_reg(ax, 2.2, T, 7, cell=0.24, text="L7", fs=8.4)
    wire(ax, [(1.95, Y), (1.95, T), (2.2, T)], ms=6)
    vmux(ax, 3.2, 8.12, w=0.8, h=0.4)
    wire(ax, [(2.32, T - 0.18), (2.32, 8.55), (3.0, 8.55), (3.0, 8.32)], ms=5)
    wire(ax, [(3.88, T), (4.05, T), (4.05, 8.55), (3.4, 8.55), (3.4, 8.32)], ms=5)
    S.label(ax, 3.66, 7.9, "a", **t8)
    wire(ax, [(3.2, 7.92), (3.2, Y + 0.19)], ms=5)
    _add(ax, 3.2, Y, "+")
    _add(ax, 3.2, 6.15, "\u2212")
    S.dot(ax, 3.2, 7.62)
    wire(ax, [(3.2, 7.62), (2.62, 7.62), (2.62, 6.55), (3.2, 6.55), (3.2, 6.34)], ms=5)
    wire(ax, [(1.95, Y), (1.95, 6.15), (3.01, 6.15)], ms=6)
    S.dot(ax, 3.72, Y)
    wire(ax, [(3.39, Y), (4.62, Y)], ms=6)
    reg(ax, 4.1, 7.72, "R2", w=0.44, fs=8)
    wire(ax, [(3.72, Y), (3.72, 7.72), (3.88, 7.72)], ms=5)
    wire(ax, [(4.32, 7.72), (4.45, 7.72), (4.45, 7.42), (4.62, 7.42)], ms=5)
    reg(ax, 4.1, 6.15, "R1", w=0.44, fs=8)
    wire(ax, [(3.39, 6.15), (3.88, 6.15)], ms=5)
    wire(ax, [(4.32, 6.15), (4.45, 6.15), (4.45, 6.78), (4.62, 6.78)], ms=5)
    mux(ax, 4.75, Y, h=1.05)
    reg(ax, 5.24, Y, "O1", w=0.42, fs=8)
    wire(ax, [(4.88, Y), (5.03, Y)], arrow=False)
    S.label(ax, 3.2, 5.62, "R1: later \u2212 earlier", **t8)
    # ---------------------------------------------------------------- stage 2
    _panel(ax, 5.75, 10.95, 5.3, 10.1, "Stage 2", "its output adder finishes the \u221a2/2 product")
    wire(ax, [(5.45, Y), (6.0, Y)], ms=6)
    S.box(ax, 6.0, Y - 0.24, 0.5, 0.48, "\u00f72", fill=S.HL_FILL, edge=S.HL_EDGE, fs=9, lw=1.0, radius=0.04)
    S.dot(ax, 6.75, Y)
    wire(ax, [(6.5, Y), (8.15, Y), (8.15, Y + 0.17), (8.32, Y + 0.17)], ms=5)
    wire(ax, [(6.75, Y), (6.75, T), (7.16, T)], ms=6)
    _add(ax, 7.35, T, "\u2212")
    wire(ax, [(7.54, T), (7.85, T)], ms=5)
    xe = line_reg(ax, 7.85, T, 4, cell=0.25)
    S.label(ax, 8.05, T - 0.33, "F4", fs=8.4, color=S.INK)
    wire(ax, [(xe, T), (9.45, T), (9.45, Y + 0.19)], ms=6)
    S.dot(ax, 9.45, T)
    wire(ax, [(9.45, T), (9.45, 9.42), (7.35, 9.42), (7.35, T + 0.19)], ms=5)
    S.label(ax, 9.62, 8.2, "a", **t8)
    tap3 = 7.85 + 2.5 * 0.25
    wire(ax, [(tap3, T - 0.18), (tap3, 8.42), (7.6, 8.42), (7.6, 8.18)], ms=5)
    S.box(ax, 7.25, 7.78, 0.7, 0.4, "3z \u226b 3", fill=S.HL_FILL, edge=S.HL_EDGE, fs=7.8, lw=1.0, radius=0.04)
    wire(ax, [(7.6, 7.78), (7.6, 6.36)], ms=5)
    reg(ax, 7.6, 6.15, "H", w=0.44, fs=8)
    wire(ax, [(7.82, 6.15), (8.15, 6.15), (8.15, Y - 0.17), (8.32, Y - 0.17)], ms=5)
    mux(ax, 8.45, Y, h=0.8)
    wire(ax, [(8.58, Y), (9.26, Y)], ms=6)
    _add(ax, 9.45, Y, "+")
    S.box(ax, 9.85, Y - 0.24, 0.45, 0.48, "\u00f72", fill=S.HL_FILL, edge=S.HL_EDGE, fs=9, lw=1.0, radius=0.04)
    wire(ax, [(9.64, Y), (9.85, Y)], ms=5)
    reg(ax, 10.62, Y, "O2", w=0.42, fs=8)
    wire(ax, [(10.3, Y), (10.41, Y)], arrow=False)
    S.label(ax, 8.35, 5.62, "11 z / 16 = (z + 3z/8) / 2  for x\u20334 and x\u20337", **t8)
    # ---------------------------------------------------------------- stage 3
    _panel(ax, 11.1, 15.75, 5.3, 10.1, "Stage 3", "input already scaled; pairs two apart")
    wire(ax, [(10.83, Y), (12.56, Y)], ms=6)
    S.dot(ax, 11.4, Y)
    xe = line_reg(ax, 11.65, T, 2, cell=0.25, text="L2", fs=8.4)
    wire(ax, [(11.4, Y), (11.4, T), (11.65, T)], ms=6)
    vmux(ax, 12.75, 8.12, w=0.8, h=0.4)
    wire(ax, [(xe, T), (12.55, T), (12.55, 8.32)], ms=5)
    wire(ax, [(12.75, 7.92), (12.75, Y + 0.19)], ms=5)
    _add(ax, 12.75, Y, "+")
    _add(ax, 12.75, 6.15, "\u2212")
    S.dot(ax, 12.75, 7.62)
    wire(ax, [(12.75, 7.62), (12.17, 7.62), (12.17, 6.55), (12.75, 6.55), (12.75, 6.34)], ms=5)
    wire(ax, [(11.4, Y), (11.4, 6.15), (12.56, 6.15)], ms=6)
    wire(ax, [(12.94, Y), (14.62, Y)], ms=6)
    S.dot(ax, 13.15, 6.15)
    reg(ax, 13.62, 6.15, "Q1", w=0.44, fs=8)
    reg(ax, 13.62, 5.6, "Q2", w=0.44, fs=8)
    wire(ax, [(12.94, 6.15), (13.4, 6.15)], ms=5)
    wire(ax, [(13.15, 6.15), (13.15, 5.6), (13.4, 5.6)], ms=5)
    S.dot(ax, 14.1, 6.15)
    wire(ax, [(13.84, 6.15), (14.1, 6.15), (14.1, 8.62), (12.95, 8.62), (12.95, 8.32)], ms=5)
    wire(ax, [(14.1, 6.15), (14.32, 6.15), (14.32, 6.92), (14.62, 6.92)], ms=5)
    wire(ax, [(13.84, 5.6), (14.45, 5.6), (14.45, 6.72), (14.62, 6.72)], ms=5)
    mux(ax, 14.75, Y, h=1.05)
    reg(ax, 15.3, Y, "O3", w=0.42, fs=8)
    wire(ax, [(14.88, Y), (15.09, Y)], arrow=False)
    # ---------------------------------------------------------------- stage 4
    _panel(ax, 0.85, 15.75, 1.5, 4.95, "Stage 4",
           "one real output per clock, X0 \u2026 X7")
    wire(ax, [(15.51, Y), (15.95, Y), (15.95, 5.12), (0.5, 5.12), (0.5, 3.1), (1.45, 3.1)], arrow=False)
    S.dot(ax, 1.45, 3.1)
    ax.plot([1.45, 1.45], [2.0, 3.95], color=S.INK, lw=1.0, zorder=3)
    line_reg(ax, 1.9, 3.95, 4, cell=0.25)
    S.label(ax, 3.02, 4.12, "LN", fs=8.4, color=S.INK, ha="left")
    wire(ax, [(1.45, 3.95), (1.9, 3.95)], ms=5)
    yr = {"HD": 3.35, "HC": 2.9, "HB": 2.45, "HA": 2.0}
    for n, y in yr.items():
        reg(ax, 2.525, y, n, w=0.5, h=0.34, fs=7.8)
        if n != "HD":
            S.dot(ax, 1.45, y)
            wire(ax, [(1.45, y), (2.275, y)], ms=5)
    wire(ax, [(2.525, 3.77), (2.525, 3.52)], ms=5)
    wire(ax, [(1.45, 2.0), (1.45, 1.66), (4.02, 1.66), (4.02, 3.55), (4.37, 3.55)], ms=5)
    S.dot(ax, 4.02, 2.95)
    wire(ax, [(4.02, 2.95), (4.37, 2.95)], ms=5)
    wire(ax, [(2.9, 3.95), (4.37, 3.95)], ms=5)
    wire(ax, [(2.775, 2.0), (3.84, 2.0), (3.84, 3.75), (4.37, 3.75)], ms=5)
    wire(ax, [(2.775, 2.45), (3.66, 2.45), (3.66, 2.75), (4.37, 2.75)], ms=5)
    wire(ax, [(2.775, 2.9), (3.42, 2.9), (3.42, 2.55), (4.37, 2.55)], ms=5)
    wire(ax, [(2.775, 3.35), (3.18, 3.35), (3.18, 2.35), (4.37, 2.35)], ms=5)
    mux(ax, 4.5, 3.75, h=0.72)
    mux(ax, 4.5, 2.65, h=0.95)
    S.label(ax, 4.78, 3.9, "A", fs=8.6, color=S.INK, bold=True)
    S.label(ax, 4.78, 2.42, "B", fs=8.6, color=S.INK, bold=True)
    # the adder row
    S.box(ax, 5.1, 1.68, 8.6, 2.72, "", fill="#fff8f3", edge=S.MR_EDGE, lw=1.0, radius=0.08, z=1)
    S.label(ax, 9.4, 4.19, "folded rotation unit: the same adders for COR.1, COR.2, COR.3, one LUT6 per adder bit", fs=7.8, color=S.MR_EDGE)
    xs = [5.75, 6.7, 8.2, 9.15, 10.1, 11.6, 12.55]
    src = ["B", "B", "v1, B", "B, v3", "A", "v5, A", "v6"]
    ya = 3.3
    wire(ax, [(4.63, 3.75), (5.3, 3.75), (5.3, ya), (xs[0] - 0.19, ya)], ms=5)
    bits = ch.adder_bits(8)
    cuts = {p: set(c) for p, c in ch.cuts.items()}
    for i, x in enumerate(xs):
        _add(ax, x, ya, "+")
        S.label(ax, x, ya + 0.36, f"{bits[i]} bit", fs=7.2, color=S.BF_EDGE)
        S.box(ax, x - 0.31, 2.42, 0.62, 0.34, src[i], fill=S.CTL_FILL, edge=S.CTL_EDGE, fs=7.2, lw=0.9, radius=0.04)
        wire(ax, [(x, 2.76), (x, ya - 0.19)], ms=5)
        nx = xs[i + 1] if i + 1 < len(xs) else 13.95
        wire(ax, [(x + 0.19, ya), (nx - 0.19 if i + 1 < len(xs) else nx, ya)], ms=5)
        j = i + 1
        xm = (x + nx) / 2 if i + 1 < len(xs) else 13.2
        if j in cuts[0]:
            ax.add_patch(Rectangle((xm - 0.09, 2.3), 0.18, 1.4, facecolor=S.MEM_FILL, edgecolor=S.MEM_EDGE, lw=1.0, zorder=5))
        else:
            ax.plot([xm, xm], [2.3, 3.7], color=S.MEM_EDGE, lw=1.0, ls=(0, (3, 2)), zorder=4)
    wire(ax, [(4.63, 2.65), (5.0, 2.65), (5.0, 2.05), (xs[3], 2.05)], arrow=False)
    for i in range(4):
        wire(ax, [(xs[i], 2.05), (xs[i], 2.42)], ms=5)
    S.label(ax, 9.4, 1.86, "green: register levels of PIPE = 0; dashed: levels that PIPE = 1 \u2026 4 adds", fs=7.2, color=S.MEM_EDGE)
    S.label(ax, 11.6, 2.12, "B is needed by adders 1\u20134, A by 1, 5, 6", fs=7.2, color=S.INK2)
    S.box(ax, 13.95, 2.72, 0.78, 1.16, "round\nhalf\nto even,\nsign", fill=S.MR_FILL, edge=S.MR_EDGE, fs=7.2, lw=1.0, radius=0.04)
    reg(ax, 15.12, ya, "OUT", w=0.48, fs=8)
    wire(ax, [(14.73, ya), (14.88, ya)], arrow=False)
    wire(ax, [(15.36, ya), (16.15, ya)], ms=6)
    S.label(ax, 15.82, ya + 0.27, "X(k)", fs=9, color=S.INK, ha="left", bold=True)
    # ---------------------------------------------------------------- control
    S.box(ax, 0.85, 0.2, 14.9, 0.95, "", fill=S.CTL_FILL, edge=S.CTL_EDGE, lw=0.9, radius=0.06)
    n_sig = sum(1 for v in compact8.control_tables("paper", 0).values() if v not in (0, 255))
    S.label(ax, 1.05, 0.86, "control store", fs=9, color=S.INK, ha="left", bold=True)
    S.label(ax, 2.72, 0.86, f"one 3-bit phase counter c and {n_sig} registered control signals, each an 8-entry table of c; no decoder sits in a data path",
            fs=7.8, color=S.INK, ha="left")
    S.label(ax, 1.05, 0.48, "in_valid is the clock enable of every register: the input may pause on any clock.  X0 leaves 19 + PIPE enabled clocks after x0; "
            "same words as Fig. 5", fs=7.8, color=S.INK2, ha="left")
    ax.plot([8.3, 8.3], [1.15, 1.5], color=S.CTL_EDGE, lw=0.9, ls=(0, (3, 2)))
    ax.set_xlim(-0.05, 16.75)
    ax.set_ylim(0.1, 10.2)
    S.save(fig, out)


def _term(k: int, j: int) -> str:
    """Addend of adder j + 1 for COR.k, relative to the value it is added to."""
    op = folded.CHAINS["paper"].ops[k][j]
    if op is None:
        return "\u2013"
    u, sh, g = op
    name = {folded.A: "A", folded.B: "B"}.get(u, f"v{u}")
    f = Fraction(2) ** sh
    mag = name if f == 1 else (f"{f.numerator} {name}" if f.denominator == 1 else f"{name}/{f.denominator}")
    return ("+ " if g > 0 else "\u2212 ") + mag


def schedule(out) -> None:
    fig, ax = S.canvas(16.9, 9.4, scale=0.72)
    tint = ("#fbd3bd", "#fde9de")
    # ------------------------------------------------------------ (a) occupation of the rotation units
    S.label(ax, 0.1, 9.2, "a", fs=12, color=S.INK, bold=True, ha="left")
    S.label(ax, 0.5, 9.2, "Rotation unit, clock by clock, three frames (shades)", fs=10, color=S.INK, bold=True, ha="left")
    x0, cw, n = 2.75, 0.555, 24
    fig5 = {4: "X2\nX6", 5: "X1\nX7", 7: "X3\nX5"}
    rows = (("Fig. 5: two outputs\nper start", 8.3, {8 * f + c: (s, f) for f in range(3) for c, s in fig5.items()}),
            ("compact: one output\nper clock", 7.45, {8 * f + 4 + o: (f"X{o}", f) for f in range(-1, 3) for o in range(8)}))
    for lab, y, items in rows:
        S.label(ax, x0 - 0.2, y + 0.27, lab, fs=8.2, color=S.INK, ha="right")
        for t in range(n):
            text, f = items.get(t, ("", None))
            ax.add_patch(Rectangle((x0 + t * cw, y), cw, 0.54, facecolor="#f4f4f4" if f is None else tint[f % 2],
                                   edgecolor=S.SURFACE, lw=1.5, zorder=1))
            S.label(ax, x0 + (t + 0.5) * cw, y + 0.26, text, fs=7.4, color=S.INK, linespacing=1.0)
    for t in range(n):
        S.label(ax, x0 + (t + 0.5) * cw, 7.28, str(t % 8), fs=7, color=S.INK2)
    S.label(ax, x0 - 0.2, 7.28, "phase c of stage 4", fs=7.6, color=S.INK2, ha="right")
    # ------------------------------------------------------------ (b) the adder row
    S.label(ax, 0.1, 6.65, "b", fs=12, color=S.INK, bold=True, ha="left")
    S.label(ax, 0.5, 6.65, "What the seven adders add, constants of the paper (v0 = A; vi is the output of adder i)", fs=10, color=S.INK, bold=True, ha="left")
    ch = folded.CHAINS["paper"]
    bw, bx, ys = 1.62, 2.75, {1: 5.35, 2: 4.82, 3: 4.29}
    for j in range(ch.n):
        S.label(ax, bx + (j + 0.5) * bw, 6.1, f"adder {j + 1}", fs=8.2, color=S.INK, bold=True)
        S.label(ax, bx + (j + 0.5) * bw, 5.84, f"{ch.adder_bits(8)[j]} bit at W = 8", fs=7.2, color=S.INK2)
        for k in (1, 2, 3):
            t = _term(k, j)
            idle = t == "\u2013"
            S.box(ax, bx + j * bw + 0.06, ys[k] - 0.2, bw - 0.12, 0.42, "idle" if idle else t, fill="#f4f4f4" if idle else S.MR_FILL,
                  edge="#e4e4e4" if idle else S.MR_EDGE, fs=8, lw=0.8, radius=0.04, color=S.INK2 if idle else S.INK)
        if j + 1 in ch.cuts[0]:
            ax.plot([bx + (j + 1) * bw] * 2, [4.0, 5.65], color=S.MEM_EDGE, lw=2.6, zorder=5, solid_capstyle="butt")
    S.label(ax, bx + ch.n * bw + 0.15, 6.1, "result", fs=8.2, color=S.INK, bold=True, ha="left")
    for k in (1, 2, 3):
        S.label(ax, bx - 0.12, ys[k], f"COR.{k}", fs=8.4, color=S.INK, bold=True, ha="right")
        a, b = (float(v) for v in ch.coefficients(k))
        S.label(ax, bx + ch.n * bw + 0.15, ys[k], f"{a:.4f} A {'+' if b >= 0 else '\u2212'} {abs(b):.4f} B".replace("-", "\u2212"),
                fs=7.8, color=S.INK2, ha="left")
    S.label(ax, bx + 0.06, 3.83, "green: register levels at PIPE = 0; the shift and the sign of every term are chosen by k, the result is rounded once", fs=7.6,
            color=S.INK2, ha="left")
    # ------------------------------------------------------------ (c) control store
    S.label(ax, 0.1, 3.3, "c", fs=12, color=S.INK, bold=True, ha="left")
    S.label(ax, 0.5, 3.3, "Control store: the control signals in the eight phases (dark = 1), constants of the paper, PIPE = 0", fs=10, color=S.INK,
            bold=True, ha="left")
    tab = {m: v for m, v in compact8.control_tables("paper", 0).items() if v not in (0, 255)}
    cw2 = (n * cw) / len(tab)
    for i, (nm, v) in enumerate(tab.items()):
        x = x0 + i * cw2
        S.label(ax, x + cw2 / 2, 2.85, nm, fs=7.8, color=S.INK)
        for c in range(8):
            ax.add_patch(Rectangle((x, 2.52 - 0.27 * c - 0.12), cw2, 0.27, facecolor="#666666" if v >> c & 1 else "#ededed",
                                   edgecolor=S.SURFACE, lw=1.5, zorder=2))
    for c, (o, _, _) in compact8.OPERANDS.items():
        S.label(ax, x0 - 0.15, 2.52 - 0.27 * c + 0.01, f"c = {c}, operands of X{o}", fs=7.4, color=S.INK2, ha="right")
    ax.set_xlim(0, 16.9)
    ax.set_ylim(0.35, 9.4)
    S.save(fig, out)
