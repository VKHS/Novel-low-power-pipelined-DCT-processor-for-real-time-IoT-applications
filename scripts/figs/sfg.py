"""Signal flow graph of the 8-point processor, drawn from ``pdct.flowgraph.GRAPH8``."""
from __future__ import annotations

from pdct.flowgraph import GRAPH8

from . import style as S

PRIME = {0: "", 1: "′", 2: "″", 3: "‴"}
# vertical position (row) of every node; the rows of stages 2 and 3 are permuted so that the
# operands of every rotation are neighbours
ROW = {0: {k: k for k in range(8)}, 1: {k: k for k in range(8)},
       2: {0: 0, 1: 1, 3: 2, 6: 3, 7: 4, 4: 5, 5: 6, 2: 7},
       3: {0: 0, 1: 1, 3: 2, 6: 3, 7: 4, 4: 5, 5: 6, 2: 7},
       4: {0: 0, 4: 1, 2: 2, 6: 3, 3: 4, 5: 5, 1: 6, 7: 7}}
COLX = {0: 1.5, 1: 4.7, 2: 8.3, 3: 11.5, 4: 15.3}
ROT_TEXT = {1: ("COR.1", "−π/16, gain 1"), 2: ("COR.2", "π/8, gain √2"),
            3: ("COR.3", "3π/16, gain 1")}
NEG_OUT = {"X7", "X2", "X6"}                     # outputs whose sign the scale-down takes


def _node(name: str):
    """'x''3' -> (column, index)."""
    if name.startswith("X"):
        return 4, int(name[1:])
    return name.count("'"), int(name.replace("'", "")[1:])


def _y(col: int, k: int) -> float:
    return 7.55 - 0.86 * ROW[col][k]


def _pos(name: str):
    c, k = _node(name)
    return COLX[c], _y(c, k)


SHIFT = 1.12                     # stages 2 and 3 take their operands after the scaling boxes


def _src(name: str, stage: int):
    """Where the edges of ``stage`` leave operand ``name``."""
    x, y = _pos(name)
    return (x + SHIFT, y) if stage in (2, 3) else (x, y)


def draw(out) -> None:
    fig, ax = S.canvas(16.6, 9.7, scale=0.82)
    add_c, sub_c = S.INK, S.S1
    lw = 1.0
    # stage bands
    bands = [(0, 1, "Stage 1", "pairs of the in-order stream\n7-word line, R1, R2"),
             (1, 2, "Stage 2", "safe scaling ÷2, butterflies\n4-word feedback line"),
             (2, 3, "Stage 3", "÷2 and ×0.1011₂ (≈√2/2), butterflies\n2-word line, Q1, Q2"),
             (3, 4, "Stage 4", "one shared rotation unit\n9-word delay line, RE and IM lines")]
    for a, b, title, sub in bands:
        x0, x1 = COLX[a] + 0.12, COLX[b] - 0.12
        S.box(ax, x0, 0.75, x1 - x0, 7.55, fill="#fafafa", edge="#e3e3e3", lw=0.8, z=0)
        S.label(ax, (x0 + x1) / 2, 9.32, title, fs=10, color=S.INK, bold=True)
        S.label(ax, (x0 + x1) / 2, 9.08, sub, fs=7.6, color=S.INK2, va="top")
    # edges
    for stage, kind, outs, ins in GRAPH8:
        if kind == "pass":
            (x0, y0), (x1, y1) = _src(ins[0], stage), _pos(outs[0])
            ax.plot([x0, x1], [y0, y1], color=add_c, lw=lw, zorder=2)
        elif kind == "bf":
            a, b = outs
            p, q = ins
            neg_src = q if stage in (1, 2) else p           # operand subtracted for output b
            for src in ins:
                (x0, y0), (x1, y1) = _src(src, stage), _pos(a)
                ax.plot([x0, x1], [y0, y1], color=add_c, lw=lw, zorder=2)
                (x0, y0), (x1, y1) = _src(src, stage), _pos(b)
                neg = src == neg_src
                ax.plot([x0, x1], [y0, y1], color=sub_c if neg else add_c, lw=lw + (0.25 if neg else 0),
                        ls=(0, (4, 2.2)) if neg else "-", zorder=2 if not neg else 2.5)
    # scaling boxes in front of stages 2 and 3
    for col in (1, 2):
        for k in range(8):
            x, y = COLX[col] + SHIFT / 2 + 0.02, _y(col, k)
            special = col == 2 and k in (4, 7)
            ax.plot([COLX[col], COLX[col] + SHIFT], [y, y], color=add_c, lw=lw, zorder=2)
            S.box(ax, x - 0.4, y - 0.15, 0.8, 0.3, "×0.1011₂" if special else "÷2",
                  fill=S.HL_FILL, edge=S.HL_EDGE, fs=7 if special else 8, lw=0.9, radius=0.05, z=4)
    # rotations
    rots = [g for g in GRAPH8 if g[1] == "rot"]
    order = {"X1": 1, "X2": 2, "X3": 3}
    for stage, kind, outs, ins in rots:
        k = order[outs[0]]
        (xa, ya), (xb, yb) = _pos(ins[0]), _pos(ins[1])
        top, bot = max(ya, yb) + 0.3, min(ya, yb) - 0.3
        bx0, bx1 = COLX[3] + 0.75, COLX[4] - 0.95
        for src in ins:
            x0, y0 = _pos(src)
            ax.plot([x0, bx0], [y0, y0], color=add_c, lw=lw, zorder=2)
        S.box(ax, bx0, bot, bx1 - bx0, top - bot, "", fill=S.MR_FILL, edge=S.MR_EDGE, lw=1.1, radius=0.08, z=4)
        S.label(ax, (bx0 + bx1) / 2, (top + bot) / 2 + 0.13, ROT_TEXT[k][0], fs=8.6, color=S.INK, bold=True)
        S.label(ax, (bx0 + bx1) / 2, (top + bot) / 2 - 0.15, ROT_TEXT[k][1], fs=7.3, color=S.INK2)
        S.label(ax, bx0 + 0.1, ya + 0.12, "re", fs=6.5, ha="left", va="bottom")
        S.label(ax, bx0 + 0.1, yb - 0.12, "im", fs=6.5, ha="left", va="top")
        for o in outs:
            x1, y1 = _pos(o)
            neg = o in NEG_OUT
            ax.plot([bx1, x1], [y1, y1], color=sub_c if neg else add_c, lw=lw + (0.25 if neg else 0),
                    ls=(0, (4, 2.2)) if neg else "-", zorder=2)
    # nodes and labels
    for col in range(5):
        for k in range(8):
            x, y = COLX[col], _y(col, k)
            S.dot(ax, x, y, color=S.INK, r=0.055, z=5)
            if col == 0:
                S.label(ax, x - 0.18, y, f"x{k}", fs=9, color=S.INK, ha="right")
            elif col == 4:
                S.label(ax, x + 0.18, y, f"X{k}", fs=9, color=S.INK, ha="left", bold=True)
            else:
                S.label(ax, x, y + 0.24, f"x{PRIME[col]}{k}", fs=7.2, color=S.INK2)
    # legend, two rows
    rows = ((0.42, (("line", add_c, "-", "operand added"),
                    ("line", sub_c, (0, (4, 2.2)), "operand subtracted, or output negated by the scale-down"))),
            (0.08, (("box", (S.HL_FILL, S.HL_EDGE), "÷2", "safe scaling: (z ≫ 1) | (z & 1)"),
                    ("box", (S.HL_FILL, S.HL_EDGE), "×c", "×0.1011₂ = 0.6875: exact product, rounded half to odd"),
                    ("box", (S.MR_FILL, S.MR_EDGE), "", "rotation: scale-up, Gaussian integer a + jb, scale-down"))))
    for ly, items in rows:
        x = 1.0
        for kind, col, sty, text in items:
            if kind == "line":
                ax.plot([x, x + 0.6], [ly, ly], color=col, lw=1.2, ls=sty)
            else:
                S.box(ax, x, ly - 0.12, 0.6, 0.24, sty, fill=col[0], edge=col[1], fs=7, lw=0.9, radius=0.04)
            S.label(ax, x + 0.72, ly, text, fs=7.8, ha="left", color=S.INK)
            x += 0.72 + 0.095 * len(text) + 0.55
    ax.set_ylim(-0.12, 9.5)
    S.save(fig, out)
