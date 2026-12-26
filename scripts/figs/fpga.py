"""Figures of docs/fpga.md: placement on the Artix-7, time budget of the critical path, one adder bit in a slice.

All numbers come from experiments/results/floorplan.json, synthesis.json and place_route.json.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon, Rectangle

from . import style as S
from .flow8 import BG0, BG1, INK, INK2, LINE, PANEL, SANS, text
from .motion import n
from .silicon import KIND, Zoom, configuration, die_map, load, rect

ROOT = Path(__file__).resolve().parents[2]
STAGE = {0: ("stage 1", "#3fb6ff"), 1: ("stage 2", "#ffd34d"), 2: ("stage 3", "#ff7eb6"), 3: ("stage 4: waiting words", "#a98bff"),
         4: ("rotation unit", "#ff9a3d"), 5: ("control", "#c3d0ea"), 6: ("test registers around it", "#53618a")}
XC7A25T = {"slices": 3650, "lut": 14600, "ff": 29200, "dsp": 80, "bram": 45}          # DS180, tables 4 and 5


def results(name: str) -> list[dict]:
    return json.loads((ROOT / "experiments" / "results" / f"{name}.json").read_text())["rows"]


# ---------------------------------------------------------------------------------------- placement
def floorplan(out) -> None:
    """Both speed versions on the die: cells by stage, the critical path on top."""
    d = load()
    W, H = 1400, 1130
    s = (f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BG1}"/><stop offset="1" stop-color="{BG0}"/></linearGradient></defs>'
         f'<rect width="{W}" height="{H}" rx="18" fill="url(#bg)"/>')
    s += text(40, 50, "The processor on an Artix-7", 31, INK, 700)
    s += text(40, 82, "Every LUT, carry chain and flip-flop at its place. White: the longest path, from the ring to the square.", 20, "#c9d6f2")
    x = 40
    for g, (name, col) in STAGE.items():
        s += f'<rect x="{x}" y="106" width="16" height="16" rx="3" fill="{col}"/>' + text(x + 23, 120, name, 17, INK2)
        x += 23 + 9.2 * len(name) + 34
    die, where = die_map(d, 48, 190, 236, 800)
    s += die + text(42, 170, "Artix-7 XC7A50T", 17, INK2)
    boxes = (("compact, PIPE = 0", 150, 400), ("compact, PIPE = 4", 622, 478))
    for (name, y0, h), note in zip(boxes, ("PIPE = 0", "PIPE = 4")):
        c = configuration(d, name)
        z = Zoom(d, c, 372, y0 + 62, 990, h - 78, share=4)
        s += f'<rect x="352" y="{y0}" width="1026" height="{h}" rx="14" fill="{PANEL}" fill-opacity=".5" stroke="{LINE}" stroke-width="1.5"/>'
        s += text(372, y0 + 32, f"{note}", 21, INK, 700)
        ns = sum(p["ns"] for p in c["critical_path"])
        s += text(486, y0 + 32, f"{c['mhz']:.0f} MHz · {c['slices']} slices · longest path {ns:.2f} ns · first coefficient after {c['latency']} clocks", 18, INK2)
        s += zoom(d, c, z)
        s += path(c, z)
        a, b = where(z.cols[0], z.r0), where(z.cols[-1], z.r1 + 1)
        bx = (a[0] - 5, a[1] - 4, b[0] - a[0] + 10, b[1] - a[1] + 8)
        dots = "".join(f"M{n(where(q[1], q[2])[0] - 1.2 + 1.3 * q[3])} {n(where(q[1], q[2])[1])}h1.3v4.4h-1.3z" for q in c["cells"])
        first = name.endswith("0")
        if first:                                         # both versions lie at the same place of the die: draw one box each
            s += f'<path d="{dots}" fill="#ffe3b8"/>'
        s += rect(bx, f' fill="none" stroke="{INK}" stroke-width="1.6" rx="3"' + ("" if first else ' stroke-dasharray="5 4"'))
        s += (f'<path d="M{n(bx[0] + bx[2])} {n(bx[1])}L352 {y0 + 14}M{n(bx[0] + bx[2])} {n(bx[1] + bx[3])}L352 {y0 + h - 14}" stroke="{INK}" '
              f'stroke-opacity=".3" stroke-width="1.3"/>')
    y = 1024
    for k, name in (("L", "logic"), ("M", "logic and memory"), ("B", "block RAM"), ("D", "DSP")):
        s += f'<rect x="48" y="{y}" width="14" height="14" rx="3" fill="{KIND[k]}" stroke="#5a6fa3" stroke-width=".8"/>' + text(70, y + 12, f"{name} column", 15, INK2)
        y += 23
    Path(out).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
                         f'aria-label="Placement of the processor on an Artix-7"><title>Placement of the processor on an Artix-7</title>{s}</svg>\n', encoding="utf-8")


def zoom(d: dict, c: dict, z: Zoom) -> str:
    used = sorted({tuple(q[1:4]) for q in c["cells"] if q[1] in z.pos and z.r0 <= q[2] <= z.r1})
    q3 = " rx=\"3\""
    s = f'<g fill="#0c1630" stroke="#1a2747" stroke-width="1">{"".join(rect(z.slice(x, y, k), q3) for x in z.cols for y in range(z.r0, z.r1 + 1) if y != z.spine for k in (0, 1))}</g>'
    s += f'<g fill="#121e3c" stroke="#33476f" stroke-width="1.2">{"".join(rect(z.slice(*u), q3) for u in used)}</g>'
    y0, y1 = z.y0, z.y0 + z.rh * (z.r1 - z.r0 + 1) - 4
    for mx, k in z.marks:
        s += f'<path d="M{n(mx)} {n(y0)}V{n(y1)}" stroke="{KIND[k]}" stroke-width="9" stroke-opacity=".8"/>'
        s += (f'<text transform="translate({n(mx + 4.5)} {n((y0 + y1) / 2)}) rotate(-90)" font-family="{SANS}" font-size="12.5" fill="{INK}" fill-opacity=".85" '
              f'text-anchor="middle">{"block RAM" if k == "B" else "DSP"} column, not used</text>')
    if z.spine:
        y = y0 + (z.spine - z.r0 + .5) * z.rh - 2
        s += f'<path d="M{z.pos[z.cols[0]]} {n(y)}H{n(z.pos[z.cols[-1]] + z.cw)}" stroke="#8a744a" stroke-width="3"/>'
    by = defaultdict(str)
    for q in c["cells"]:
        if q[1] in z.pos and z.r0 <= q[2] <= z.r1:
            by[q[6]] += rect(z.cell(q))
    return s + "".join(f'<g fill="{STAGE[g][1]}">{v}</g>' for g, v in sorted(by.items()))


def path(c: dict, z: Zoom) -> str:
    """The critical path from slice to slice."""
    pts, prev = [], None
    for p in c["critical_path"]:
        for loc in (p["from"], p["to"]):
            loc = tuple(loc)
            if loc != prev and loc[0] in z.pos:
                side = next((q[3] for q in c["cells"] if tuple(q[1:3]) == loc and q[6] < 6 and q[0] in "CLF"), 0)
                pts.append(z.slice(loc[0], loc[1], side))
                prev = loc
    ctr = [(r[0] + r[2] * .6, r[1] + r[3] / 2) for r in pts]
    d = "M" + "L".join(f"{n(x)} {n(y)}" for x, y in ctr)
    s = f'<path d="{d}" fill="none" stroke="#ffffff" stroke-opacity=".28" stroke-width="9" stroke-linejoin="round"/>'
    s += f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="2.6" stroke-linejoin="round"/>'
    s += "".join(f'<circle cx="{n(x)}" cy="{n(y)}" r="4.2" fill="#ffffff"/>' for x, y in ctr[1:-1])
    s += f'<circle cx="{n(ctr[0][0])}" cy="{n(ctr[0][1])}" r="7" fill="{BG0}" stroke="#ffffff" stroke-width="3"/>'
    x, y = ctr[-1]
    return s + f'<rect x="{n(x - 7)}" y="{n(y - 7)}" width="14" height="14" fill="#ffffff"/>'


# ---------------------------------------------------------------------------------------- charts
PATH_KINDS = (("clock to output", "#8a8a8a"), ("LUT", S.S1), ("carry chain", S.S3), ("routing", S.S2), ("set-up", "#c2c2c2"))


def budget(out) -> None:
    """(a) What the longest path is made of; (b) cells by stage; (c) share of the device of the paper."""
    S.setup()
    d = load()
    lim = d["limits_by_pipe"]
    fig5 = configuration(d, "Fig. 5")
    rows = [("as drawn in Fig. 5", fig5["limits"][2])] + [(f"compact, PIPE = {p}", lim[str(p)][2]) for p in range(5)]
    fig = plt.figure(figsize=(12.6, 7.6))
    gs = fig.add_gridspec(2, 2, height_ratios=(1, 1.02), width_ratios=(1.5, 1), hspace=.42, wspace=.2)
    ax = fig.add_subplot(gs[0, :])
    ys = np.arange(len(rows))[::-1]
    for y, (name, r) in zip(ys, rows):
        x = 0.0
        for kind, col in PATH_KINDS:
            v = r["ns"][kind]
            ax.barh(y, v - .025, left=x, height=.62, color=col, zorder=3)
            if v >= .24:
                ax.text(x + v / 2 - .012, y, f"{v:.2f}", ha="center", va="center", fontsize=8 if v > .3 else 6.4, color="#ffffff" if kind in ("LUT", "clock to output") else S.INK, zorder=4)
            x += v
        ax.text(x + .08, y, f"{r['mhz']:.0f} MHz", va="center", fontsize=10, fontweight="bold")
        ax.text(x + .88, y, f"ends in {'the rotation unit' if r['stage'] == 'rotation' else r['stage']}", va="center", fontsize=8.5, color=S.INK2,
                bbox=dict(facecolor="white", edgecolor="none", pad=1.5), zorder=4)
    ax.set_yticks(ys, [r[0] for r in rows], fontsize=9.5, color=S.INK)
    ax.set_xlim(0, 9.4)
    ax.set_xlabel("delay of the longest path (ns); median of five placements, XC7A50T, speed grade −1")
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend([Rectangle((0, 0), 1, 1, color=c) for _, c in PATH_KINDS], [k for k, _ in PATH_KINDS], loc="lower right", ncols=1, handlelength=1.1, fontsize=8.8)
    ax.set_title("Where the time of a clock goes", loc="left")
    S.panel_label(ax, "a")

    ax = fig.add_subplot(gs[1, 0])
    names = ["stage 1", "stage 2", "stage 3", "stage 4", "rotation", "control"]
    configs = [("Fig. 5", fig5, S.NEUTRAL), ("compact, PIPE = 0", configuration(d, "compact, PIPE = 0"), S.S1), ("compact, PIPE = 4", configuration(d, "compact, PIPE = 4"), S.S4)]
    x = np.arange(len(names))
    for i, (lab, c, col) in enumerate(configs):
        v = [c["stages"][s]["lut_sites"] for s in names]
        b = ax.bar(x + (i - 1) * .27, v, .24, color=col, zorder=3, label=lab)
        for r, k in zip(b, v):
            ax.text(r.get_x() + r.get_width() / 2, k + 9, str(k), ha="center", va="bottom", fontsize=7.6, color=S.INK2)
    ax.set_xticks(x, ["stage 1", "stage 2", "stage 3", "stage 4:\nwaiting words", "rotation\nunit", "control"], color=S.INK, fontsize=8.8)
    ax.set_ylabel("occupied LUT sites")
    ax.set_ylim(0, 900)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", handlelength=1.1, fontsize=8.8)
    ax.set_title("LUTs by stage after placement, W = 8", loc="left")
    S.panel_label(ax, "b", x=-.03)

    ax = fig.add_subplot(gs[1, 1])
    pr = results("place_route")
    core = next(r for r in pr if r["device"] == "xc7a50t-1" and r["design"] == "compact" and r["w"] == 8 and r["pipe"] == 4)
    two = next(r for r in pr if r["device"] == "xc7a50t-1" and r["design"] == "2-D compact")
    cols, total = 73, XC7A25T["slices"]
    rowsn = total // cols
    p1, p2, p0 = [], [], []
    for k in range(total):
        cx, cy = k // rowsn, k % rowsn
        (p1 if k < core["slices"] else p2 if k < two["slices"] else p0).append((cx, cy))
    for pts, col in ((p0, "#dfe3ea"), (p2, S.S2), (p1, S.S1)):
        ax.add_collection(PatchCollection([Rectangle((a, b), .74, .74) for a, b in pts], facecolor=col, edgecolor="none", zorder=3))
    ax.set_xlim(-1, cols + 1)
    ax.set_ylim(-17, rowsn + 1)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("     Share of the XC7A25T, one square per slice", loc="left")
    for yy, col, t in ((-5, S.S1, f"8-point processor: {core['slices']} of {total:,} slices, {100 * core['slices'] / total:.1f} %"),
                       (-11, S.S2, f"8 × 8 processor with it: {two['slices']} slices, {100 * two['slices'] / total:.1f} %")):
        ax.add_patch(Rectangle((-.5, yy - 1.4), 2.4, 2.8, color=col))
        ax.text(3.4, yy, t, fontsize=9, va="center", color=S.INK)
    S.panel_label(ax, "c", x=0.0, y=1.02)
    S.save(fig, out)


# ---------------------------------------------------------------------------------------- slice
def adder_bit(out) -> None:
    """One bit of the shared adder row in one LUT, one carry stage and one flip-flop; four of them in a slice."""
    S.setup()
    fig, ax = S.canvas(13.4, 6.5)
    # ---- left: the slice
    S.box(ax, .25, .35, 7.75, 5.85, fill="#fbfbfb", edge="#dcdcdc", radius=.14, z=0)
    S.label(ax, .5, 5.9, "One slice of the Artix-7: four bits of adder j", fs=11, color=S.INK, ha="left", bold=True)
    for i in range(4):
        y = .72 + 1.22 * i
        S.box(ax, 2.35, y, 1.75, .92, "", fill=S.BF_FILL, edge=S.BF_EDGE, radius=.06)
        S.label(ax, 3.22, y + .56, "LUT6", fs=9.5, color=S.INK, bold=True)
        S.label(ax, 3.22, y + .27, "direct ⊕ addend", fs=7.6)
        names = (("a", "A or earlier sum"), ("b", "B or earlier sum"), ("k", "rotation (2 wires)"), ("±", "sign"))
        if i == 3:
            for q, (_, nm) in enumerate(names):
                yy = y + .78 - .2 * q
                ax.plot([1.98, 2.35], [yy, yy], color=S.INK, lw=1.0)
                S.label(ax, 1.93, yy, nm, fs=7.6, ha="right")
        else:
            for q in range(4):
                ax.plot([2.12, 2.35], [y + .78 - .2 * q] * 2, color=S.INK, lw=.9)
        # direct operand: to the LUT and, through the bypass pin, to the carry stage
        ax.plot([2.12 if i < 3 else 1.98, 2.35], [y + .04] * 2, color="#e0611f", lw=1.5)
        ax.plot([2.22, 2.22, 4.35], [y + .04, y - .1, y - .1], color="#e0611f", lw=1.5)
        S.dot(ax, 2.22, y + .04, "#e0611f", r=.035)
        if i == 3:
            S.label(ax, 1.93, y + .03, "direct word", fs=7.6, ha="right", color="#c24f14")
        # carry stage
        S.box(ax, 4.62, y + .02, .85, .84, "", fill=S.MEM_FILL, edge=S.MEM_EDGE, radius=.05)
        S.label(ax, 5.045, y + .56, "carry", fs=8.6, color=S.INK, bold=True)
        S.label(ax, 5.045, y + .28, "⊕ and mux", fs=7)
        ax.plot([4.35, 4.35, 4.62], [y - .1, y + .2, y + .2], color="#e0611f", lw=1.5)
        S.arrow(ax, (4.1, y + .58), (4.62, y + .58), ms=8)
        S.arrow(ax, (5.47, y + .44), (6.15, y + .44), ms=8)
        S.box(ax, 6.15, y + .1, .8, .68, "FF", fill="#ffffff", edge=S.INK2, radius=.05, bold=True, fs=9.5)
        ax.add_patch(Polygon([(6.45, y + .1), (6.65, y + .1), (6.55, y + .22)], closed=True, fc="none", ec=S.INK2, lw=1))
        S.arrow(ax, (6.95, y + .44), (7.55, y + .44), ms=8)
        S.label(ax, 7.25, y + .62, f"bit {i}", fs=7.8, color=S.INK)
        if i < 3:
            S.arrow(ax, (5.045, y + .86), (5.045, y + 1.24), ms=8, color=S.MEM_EDGE, lw=1.8)
    S.arrow(ax, (5.045, .42), (5.045, .74), ms=8, color=S.MEM_EDGE, lw=1.8)
    S.label(ax, 5.2, .5, "carry in: sign", fs=7.6, ha="left", color="#007a62")
    S.arrow(ax, (5.045, 5.24), (5.045, 5.6), ms=8, color=S.MEM_EDGE, lw=1.8)
    S.label(ax, 5.2, 5.48, "carry to the slice above", fs=7.6, ha="left", color="#007a62")
    # ---- right: the adder row of the rotation unit as slices
    S.label(ax, 8.45, 5.9, "The seven adders of the rotation unit, W = 8", fs=11, color=S.INK, ha="left", bold=True)
    bits = _adder_bits()
    x0, y0, sc = 8.75, .95, .143
    for j, b in enumerate(bits):
        x = x0 + .63 * j
        for q in range(b):
            ax.add_patch(Rectangle((x, y0 + sc * q), .42, sc * .84, facecolor=S.S1 if q // 4 % 2 == 0 else "#7db4ee", edgecolor="none", zorder=3))
        S.label(ax, x + .21, y0 + sc * b + .14, str(b), fs=9, color=S.INK, bold=True)
        S.label(ax, x + .21, y0 - .18, f"{j + 1}", fs=9, color=S.INK2)
    S.label(ax, x0 + .63 * 3.5 - .1, y0 - .45, "adder", fs=9)
    S.label(ax, 8.45, 5.55, "one bar piece = one bit = one LUT6 and one carry stage", fs=8.6, ha="left")
    S.label(ax, 8.45, 5.28, f"change of shade = next slice; {sum(bits)} bits in total", fs=8.6, ha="left")
    S.label(ax, 6.55, 1.77, "used with PIPE = 4", fs=7.6)
    S.save(fig, out)


def _adder_bits() -> list[int]:
    """Bits of the seven adders at W = 8, paper's constants."""
    from pdct import folded
    return [int(b) for b in folded.CHAINS["paper"].adder_bits(8)]
