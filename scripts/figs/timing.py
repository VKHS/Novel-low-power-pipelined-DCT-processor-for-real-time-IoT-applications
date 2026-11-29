"""Pipeline timing: four frames through the stages (from the stage table of ``pdct.analysis``) and
a run of the cycle-accurate model with input pauses."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch

from pdct import pipeline8
from pdct.core8 import Config

from . import style as S

PRIME = ["′", "″", "‴"]


def _cell(ax, x, y, text, fill, ink, w=0.92, h=0.72, fs=7.2):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.12",
                                facecolor=fill, edgecolor=S.SURFACE, linewidth=1.2, zorder=3))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=ink, zorder=4)


def _frame_colors(f, rot=False):
    if rot:
        return (S.S2, "#0b0b0b") if f % 2 == 0 else (S.MR_FILL, S.INK)
    return (S.S1, "#ffffff") if f % 2 == 0 else (S.BF_FILL, S.INK)


def draw(out, ev) -> None:
    stages = ev["implementation"]["stages"]
    lat = ev["implementation"]["latency"]
    fig = plt.figure(figsize=(15.5, 8.4))
    gs = fig.add_gridspec(2, 1, height_ratios=[1.15, 1], hspace=0.32)
    # ---------------------------------------------------------- (a) four frames
    ax = fig.add_subplot(gs[0])
    S.panel_label(ax, "a")
    nf = 4
    rows = [("input x(n)", [(t, t // 8, str(t % 8)) for t in range(nf * 8)], False)]
    for i, st in enumerate(stages):
        t0 = st["starts"] + st["latency"]
        order = [w.strip("x'X") for w in st["output_order"].split()]
        cells = [(t, (t - t0) // 8, order[(t - t0) % 8]) for t in range(t0, t0 + nf * 8)]
        if i == 3:
            t4 = st["starts"]
            for name, d in (("RSU → PA", 1), ("rotation → PB", 2), ("RSD → PC", 3)):
                rc = []
                for t in range(t4, t4 + nf * 8):
                    j = (t - t4) % 8
                    if j in pipeline8.S4_START:
                        rc.append((t + d, (t - t4) // 8, f"C{pipeline8.S4_START[j][0]}"))
                rows.append((name, rc, True))
            rows.append(("output X(k)", cells, False))
        else:
            rows.append((f"stage {st['stage']} → {st['stage'] + 1}  (x{PRIME[i]})", cells, False))
    ncol = lat + nf * 8 + 1
    for r, (name, cells, rot) in enumerate(rows):
        y = len(rows) - 1 - r
        ax.text(-1.0, y, name, ha="right", va="center", fontsize=8, color=S.INK)
        for t, f, lab in cells:
            fill, ink = _frame_colors(f, rot)
            _cell(ax, t, y, lab, fill, ink)
    ax.annotate("", xy=(lat, -1.05), xytext=(0, -1.05), arrowprops=dict(arrowstyle="<->", color=S.INK, lw=0.9))
    ax.text(lat / 2, -1.35, f"{lat} clocks from x0 to X0 of the same frame", ha="center", va="top", fontsize=8, color=S.INK)
    for st in stages[1:]:
        ax.axvline(st["starts"] - 0.5, color=S.AXIS, lw=0.8, ls=(0, (3, 3)), zorder=1)
        ax.text(st["starts"] - 0.4, len(rows) - 0.35, f"stage {st['stage']}\nstarts", fontsize=6.6, color=S.INK2, va="bottom")
    ax.set_xlim(-0.8, ncol)
    ax.set_ylim(-1.9, len(rows) + 0.4)
    ax.set_xticks(range(0, ncol, 4))
    ax.set_yticks([])
    ax.set_xlabel("clock")
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)
    ax.set_title("Four frames back to back: what every stage register sends on (digits: sample or coefficient index; "
                 "C1–C3: the rotation in the shared unit)", loc="left", fontsize=9.5)
    # ---------------------------------------------------------- (b) input pauses, cycle model
    axb = fig.add_subplot(gs[1])
    S.panel_label(axb, "b")
    pauses = {3, 4, 5, 13, 21, 22, 30, 41, 42, 43, 44, 52}
    T = 78
    pipe = pipeline8.Pipeline8(Config(w=12, mode="paper"))
    rng = np.random.default_rng(1)
    n_in = n_out = 0
    trace = []
    for t in range(T):
        en = t not in pauses
        x = int(rng.integers(-128, 128))
        y, valid = pipe.step(x if en else 0, en)
        rec = {"t": t, "en": en, "in": (n_in % 8, n_in // 8) if en else None,
               "out": (n_out % 8, n_out // 8) if valid else None}
        if en:
            n_in += 1
        if valid:
            n_out += 1
        trace.append(rec)
    lanes = {"in_valid": 3, "x(n)": 2, "out_valid": 1, "X(k)": 0}
    for name, y in lanes.items():
        axb.text(-1.0, y, name, ha="right", va="center", fontsize=8, color=S.INK)
    for name, key in (("in_valid", "en"), ("out_valid", "out")):
        y = lanes[name]
        lv = [(1 if (r[key] if key == "en" else r[key] is not None) else 0) for r in trace]
        xs = np.repeat(np.arange(T + 1) - 0.5, 2)[1:-1]
        ys = np.repeat(lv, 2)
        axb.plot(xs, y - 0.3 + 0.6 * ys, color=S.INK, lw=1.3, drawstyle="default")
    for r in trace:
        if r["in"] is not None:
            fill, ink = _frame_colors(r["in"][1])
            _cell(axb, r["t"], lanes["x(n)"], str(r["in"][0]), fill, ink)
        else:
            axb.add_patch(FancyBboxPatch((r["t"] - 0.46, lanes["x(n)"] - 0.36), 0.92, 0.72,
                                         boxstyle="round,pad=0,rounding_size=0.12", facecolor=S.CTL_FILL,
                                         edgecolor=S.SURFACE, linewidth=1.2, zorder=3))
        if r["out"] is not None:
            fill, ink = _frame_colors(r["out"][1])
            _cell(axb, r["t"], lanes["X(k)"], str(r["out"][0]), fill, ink)
    for t in sorted(pauses):
        axb.axvspan(t - 0.5, t + 0.5, color=S.CTL_FILL, zorder=0)
    axb.set_xlim(-0.8, T)
    axb.set_ylim(-0.7, 3.6)
    axb.set_yticks([])
    axb.set_xticks(range(0, T, 4))
    axb.set_xlabel("clock")
    axb.grid(axis="y", visible=False)
    axb.spines["left"].set_visible(False)
    first = next(r["t"] for r in trace if r["out"] is not None)
    axb.set_title(f"Input pauses (grey) hold every register of the cycle-accurate model: X0 leaves {lat} enabled clocks "
                  f"after x0 (clock {first} here), the order is unchanged", loc="left", fontsize=9.5)
    S.save(fig, out)
