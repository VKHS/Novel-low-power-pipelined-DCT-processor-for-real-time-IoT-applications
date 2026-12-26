"""Three frames on the silicon: which cells of the Artix-7 carry which frame, clock by clock.

Every cell is drawn where nextpnr placed it (experiments/results/floorplan.json).  A cell lights up in
the colour of a frame while its output differs from the idle processor, that is, while it holds or
computes a bit of an interim word of that frame.  Same frames and same pace as the flow graph.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

from .flow8 import BG0, BG1, DOT, FRAME, INK, INK2, LINE, MONO, PANEL, SANS, pace, text
from .motion import Scene, n

ROOT = Path(__file__).resolve().parents[2]
W, H = 1400, 790
IDLE = "#2b3d69"                                         # a cell that carries no frame
KIND = {"M": "#22345e", "L": "#1b2a4d", "B": "#54408f", "D": "#1f6b5e", "I": "#46557d", "K": "#6b5a35", "G": "#5a3a5e", "P": "#5a3a5e", "C": "#2e3a5c", "H": "#6b5a35"}


def load() -> dict:
    return json.loads((ROOT / "experiments" / "results" / "floorplan.json").read_text())


def configuration(d: dict, name: str) -> dict:
    return next(c for c in d["configurations"] if c["name"] == name)


class Zoom:
    """The occupied columns of the die side by side; unused block RAM and DSP columns are marks between them."""

    def __init__(self, d: dict, c: dict, x0, y0, w, h, own=lambda q: q[6] < 6, share: int = 4):
        cells = [q for q in c["cells"] if own(q)]
        count = defaultdict(int)
        for q in cells:
            count[q[1]] += 1
        self.cols = [x for x in sorted(count) if count[x] >= share]
        rows = [q[2] for q in cells if q[1] in self.cols]
        self.r0, self.r1 = min(rows), max(rows)
        clk = {y for x, k, a, b in d["die"]["runs"] for y in range(a, b + 1) if k == "H"}
        self.spine = next((y for y in clk if self.r0 < y < self.r1), None)
        hard = {x: k for x, k, *_ in d["die"]["runs"] if k in "BD"}
        self.marks = []
        gap = 15
        pos, x = {}, 0.0
        between = [[(q, hard[q]) for q in sorted(hard) if a < q < b] for a, b in zip(self.cols, self.cols[1:])]
        units = len(self.cols)
        cw = (w - gap * sum(map(len, between)) - 12 * (units - 1)) / units
        for i, col in enumerate(self.cols):
            pos[col] = x0 + x
            x += cw + 12
            if i < len(between):
                for _q, k in between[i]:
                    self.marks.append((x0 + x - 6 + gap / 2, k))
                    x += gap
        self.pos, self.cw, self.sw = pos, cw, (cw - 5) / 2
        self.y0, self.rh = y0, h / (self.r1 - self.r0 + 1)

    def slice(self, x: int, y: int, s: int):
        """Upper left corner, width and height of a slice."""
        return self.pos[x] + s * (self.sw + 5), self.y0 + (y - self.r0) * self.rh, self.sw, self.rh - 4

    def cell(self, q):
        """Rectangle of a LUT (left), a flip-flop (right) or a carry chain (between them)."""
        k, x, y, s, b, five, _ = q
        px, py, w, h = self.slice(x, y, s)
        rh = (h - 4) / 4
        cy = py + 2 + (3 - b) * rh + .6
        lw = (w - 10) * .56
        if k == "L":
            return px + 2.5 + (lw / 2 if not five else 0), cy, lw / 2 - 1, rh - 1.2
        if k in "CM":
            return px + 3.5 + lw, py + 2, 2.6, h - 4
        fw = (w - lw - 10) / 2
        return px + 8 + lw + (0 if not five else fw), cy, fw - 1, rh - 1.2


def rect(r, extra="") -> str:
    return f'<rect x="{n(r[0])}" y="{n(r[1])}" width="{n(r[2])}" height="{n(r[3])}"{extra}/>'


def die_map(d: dict, x0, y0, w, h) -> tuple[str, callable]:
    """Columns of the die; returns the drawing and the map from tile to place."""
    die = d["die"]
    fx = lambda x: x0 + (x + .5) / die["columns"] * w                                                          # noqa: E731
    fy = lambda y: y0 + y / die["rows"] * h                                                                     # noqa: E731
    s = f'<rect x="{x0 - 8}" y="{y0 - 8}" width="{w + 16}" height="{h + 16}" rx="10" fill="#0a1022" stroke="{LINE}" stroke-width="2"/>'
    paths = defaultdict(str)
    for x, k, a, b in die["runs"]:
        cw = w / die["columns"] * (.92 if k in "LM" else 1.7)
        paths[k] += f"M{n(fx(x) - cw / 2)} {n(fy(a))}h{n(cw)}V{n(fy(b + 1))}h{n(-cw)}z"
    s += "".join(f'<path d="{p}" fill="{KIND[k]}"/>' for k, p in paths.items())
    return s, lambda x, y: (fx(x), fy(y))


def scene(frames, slow: float = 1.0, hold: float = 3.0, name: str = "compact, PIPE = 0") -> Scene:
    d = load()
    assert d["frames"] == [list(f) for f in frames], "floorplan.json was made with other frames"
    c = configuration(d, name)
    lat, nf = c["latency"], len(frames)
    last = lat + 8 * nf
    T = pace(last, slow)
    dur = T[last] + hold

    def at(k: float) -> float:
        i = max(0, min(int(math.floor(k)), last - 1))
        return T[i] + (k - i) * (T[i + 1] - T[i]) if k >= 0 else T[0] + k * (T[1] - T[0])
    sc = Scene(W, H, dur, "Three frames inside the FPGA, clock by clock",
               "Placed cells of the 8-point processor on an Artix-7. A cell is lit while it holds or computes a bit of a frame.", poster=at(17.6))
    sc.defs(f'<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BG1}"/><stop offset="1" stop-color="{BG0}"/></linearGradient>')
    for i, col in enumerate(FRAME):
        sc.defs(f'<radialGradient id="h{i}"><stop offset="0" stop-color="{col}" stop-opacity=".55"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>')
    sc.static(f'<rect width="{W}" height="{H}" rx="18" fill="url(#bg)"/>')
    # ---------------------------------------------------------------- die on the left
    dx, dy, dw, dh = 48, 142, 236, 470
    s, where = die_map(d, dx, dy, dw, dh)
    z = Zoom(d, c, 372, 176, 990, 446)
    tile = "".join(f"M{n(where(q[1], q[2])[0] - 1.2 + 1.3 * q[3])} {n(where(q[1], q[2])[1])}h1.3v2.8h-1.3z" for q in c["cells"] if q[6] < 6)
    s += f'<path d="{tile}" fill="#ffe3b8"/>'
    a, b = where(z.cols[0], z.r0), where(z.cols[-1], z.r1 + 1)
    bx = (a[0] - 5, a[1] - 4, b[0] - a[0] + 10, b[1] - a[1] + 8)
    s += rect(bx, f' fill="none" stroke="{INK}" stroke-width="1.8" rx="3"')
    zx, zy, zw, zh = 352, 134, 1026, 506
    s += (f'<path d="M{n(bx[0] + bx[2])} {n(bx[1])}L{zx} {zy}V{zy + zh}L{n(bx[0] + bx[2])} {n(bx[1] + bx[3])}z" fill="{INK}" fill-opacity=".05"/>'
          f'<path d="M{n(bx[0] + bx[2])} {n(bx[1])}L{zx} {zy}M{n(bx[0] + bx[2])} {n(bx[1] + bx[3])}L{zx} {zy + zh}" stroke="{INK}" stroke-opacity=".35" stroke-width="1.3"/>')
    s += f'<rect x="{zx}" y="{zy}" width="{zw}" height="{zh}" rx="14" fill="{PANEL}" fill-opacity=".5" stroke="{LINE}" stroke-width="1.5"/>'
    s += text(dx - 6, dy - 20, "Artix-7 XC7A50T, whole die", 17, INK2)
    s += text(dx - 6, dy + dh + 34, f"{c['slices']} of 8,150 slices", 19, INK, 650)
    s += text(dx - 6, dy + dh + 58, "0 DSP, 0 block RAM", 17, INK2)
    # ---------------------------------------------------------------- slices of the zoom
    used = sorted({(q[1], q[2], q[3]) for q in c["cells"] if q[1] in z.pos and z.r0 <= q[2] <= z.r1})
    grid = "".join(rect(z.slice(x, y, k), ' rx="3"') for x in z.cols for y in range(z.r0, z.r1 + 1) if y != z.spine for k in (0, 1))
    s += f'<g fill="#0c1630" stroke="#1a2747" stroke-width="1">{grid}</g>'
    s += f'<g fill="#121e3c" stroke="#33476f" stroke-width="1.2">{"".join(rect(z.slice(*u), " rx=" + chr(34) + "3" + chr(34)) for u in used)}</g>'
    for mx, k in z.marks:
        s += f'<path d="M{n(mx)} {n(z.y0)}V{n(z.y0 + z.rh * (z.r1 - z.r0 + 1) - 4)}" stroke="{KIND[k]}" stroke-width="9" stroke-opacity=".8"/>'
        s += (f'<text transform="translate({n(mx + 4.5)} {n(z.y0 + z.rh * (z.r1 - z.r0 + 1) / 2)}) rotate(-90)" font-family="{SANS}" font-size="12.5" fill="{INK}" '
              f'fill-opacity=".85" text-anchor="middle">{"block RAM" if k == "B" else "DSP"} column, not used</text>')
    if z.spine:
        y = z.y0 + (z.spine - z.r0 + .5) * z.rh - 2
        s += f'<path d="M{z.pos[z.cols[0]]} {n(y)}H{n(z.pos[z.cols[-1]] + z.cw)}" stroke="#8a744a" stroke-width="3"/>'
        s += text(z.pos[z.cols[0]] + 2, y - 7, "clock row", 13, "#c9ab72")
    inside = [i for i, q in enumerate(c["cells"]) if q[1] in z.pos and q[6] < 6 and z.r0 <= q[2] <= z.r1]
    around = [q for q in c["cells"] if q[1] in z.pos and q[6] == 6 and z.r0 <= q[2] <= z.r1]
    s += f'<g fill="{IDLE}">' + "".join(rect(z.cell(c["cells"][i])) for i in inside) + '</g><g fill="#1d2a4c">' + "".join(rect(z.cell(q)) for q in around) + "</g>"
    # stage names above the centre of their cells
    mid = defaultdict(list)
    for i in inside:
        q = c["cells"][i]
        mid[q[6]].append(z.slice(*q[1:4])[0] + z.sw / 2)
    tags = [(sum(v) / len(v), g) for g, v in mid.items() if g < 5]
    tags.sort()
    label = {0: "stage 1", 1: "stage 2", 2: "stage 3", 3: "stage 4", 4: "rotation unit"}
    xs = [t[0] for t in tags]
    for _ in range(60):                                   # push labels apart
        for i in range(len(xs) - 1):
            need = 116 if tags[i + 1][1] != 4 else 128
            if xs[i + 1] - xs[i] < need:
                m = (need - (xs[i + 1] - xs[i])) / 2
                xs[i], xs[i + 1] = xs[i] - m, xs[i + 1] + m
    for x, (_, g) in zip(xs, tags):
        s += text(x, zy + 28, label[g], 18, INK, 600, "middle")
    sc.static(s)
    # ---------------------------------------------------------------- light
    glow: dict = defaultdict(lambda: defaultdict(int))
    on = defaultdict(dict)                                # cell -> clock -> frame
    shown = set(inside)
    for f in range(nf):
        for t, lit in enumerate(c["carries"][f]):
            for i in lit:
                if i in shown:
                    on[i][t + 8 * f] = f
                    q = c["cells"][i]
                    glow[q[1], q[2], q[3], f][t + 8 * f] += 1
    for (x, y, k, f), per in sorted(glow.items()):
        r = z.slice(x, y, k)
        keys = []
        ts = sorted(per)
        for t in ts:
            v = min(1.0, .25 + per[t] / 9)
            if t - 1 not in per:
                keys.append((at(t), 0, "cut"))
            keys.append((at(t) + .12, v, "lin"))
            if t + 1 not in per:
                keys += [(at(t + 1), v * .8, "lin"), (at(t + 1) + .3, 0, "lin")]
        sc.actor(f'<ellipse cx="{n(r[0] + r[2] / 2)}" cy="{n(r[1] + r[3] / 2)}" rx="{n(r[2] * .95)}" ry="{n(r[3] * 1.15)}" fill="url(#h{f})"/>',
                 opacity=keys, life=(at(ts[0]), at(ts[-1] + 1) + .32))
    for i in inside:
        if not on[i]:
            continue
        keys, prev = [(0.0, IDLE)], None
        for t in range(last + 1):
            v = on[i].get(t)
            if v != prev:
                keys.append((at(t) if t < last else T[last], IDLE if v is None else FRAME[v]))
                prev = v
        sc.actor(rect(z.cell(c["cells"][i])), fill=keys)
    _frame_text(sc, at, last, dur, c, d)
    return sc


def _frame_text(sc: Scene, at, last: int, dur: float, c: dict, d: dict) -> None:
    lat = c["latency"]
    sc.static(text(40, 50, "Three frames on the silicon of an FPGA, clock by clock", 31, INK, 700))
    cap = [(0, 8, "A cell lights up while it holds or computes a bit of a frame."),
           (8, 16, "The next frame enters while the first one is still on its way."),
           (16, lat + 8, "Three frames share the chip. Each clock moves all of them one step further."),
           (lat + 8, 99, "Every register is ready for the next frame as soon as a word has left it.")]
    for a, b, s in cap:
        t0, t1 = (at(a) if a else 0.0), (at(b) if b < last else dur)
        sc.actor(text(40, 82, s, 20, "#c9d6f2"), life=(t0, t1), opacity=[(t0, 0 if a else 1), (min(t0 + .3, t1), 1)])
    sc.static(text(1262, 58, "clock", 20, INK2, 500, "end"))
    for t in range(last):
        t0, t1 = (at(t) if t else 0.0), (at(t + 1) if t + 1 < last else dur)
        sc.actor(text(1360, 64, f"{t}", 52, INK, 700, "end", MONO), life=(t0, t1))
    # cells per frame, clock by clock
    x0, x1, y1, h = 352, 1378, H - 34, 78
    p = (x1 - x0) / last
    own = {i for i, q in enumerate(c["cells"]) if q[6] < 6}
    num = [[len(own & set(w)) for w in f] for f in c["carries"]]
    top = max(max(f) for f in num)
    s = text(x0 - 16, y1 - 46, "cells that carry", 16, INK2, 500, "end") + text(x0 - 16, y1 - 26, "each frame", 16, INK2, 500, "end")
    s += f'<path d="M{x0} {y1}H{x1}" stroke="{DOT}" stroke-width="1.5"/>'
    sc.static(s)
    for f, v in enumerate(num):
        for t, k in enumerate(v):
            if k and t + 8 * f < last:
                b = k / top * h
                w = p / 3 - 1.2
                sc.actor(f'<rect x="{n(x0 + p * (t + 8 * f) + 1.5 + f * (w + 1))}" y="{n(y1 - b)}" width="{n(w)}" height="{n(b)}" rx="1.5" fill="{FRAME[f]}"/>',
                         life=(at(t + 8 * f), dur + 1))
    keys = [(at(0), (x0, y1), "cut")] + [(at(k), (x0 + p * k, y1), "lin") for k in range(1, last + 1)]
    sc.actor(f'<path d="M0 6V{-h - 6}" stroke="{INK}" stroke-width="2.2"/>', pos=keys)
