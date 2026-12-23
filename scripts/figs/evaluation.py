"""Charts of the evaluation: area, clock, energy and fault coverage of the hardware; BSD-100, JPEG and
ECG.  Numbers come from experiments/results/*.json; values quoted from the paper are grey."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from pdct.analysis import PAPER

from . import style as S

RES = Path(__file__).resolve().parents[2] / "experiments" / "results"
COMPACT, FIG5, OTHER = S.S1, "#9c9c9c", S.S3
DASH = (0, (4, 3))


def _load(name: str) -> dict:
    return json.loads((RES / f"{name}.json").read_text(encoding="utf-8"))


def _row(rows, **kw) -> dict:
    return next(r for r in rows if all(r.get(k) == v for k, v in kw.items()))


def _grid(top=(1, 1, 1), bottom=(1, 1, 1)):
    """Two rows of three panels; each row has its own column widths."""
    fig = plt.figure(figsize=(15.5, 9.2), layout="constrained")
    rows = fig.subfigures(2, 1, hspace=0.05)
    axs = np.array([r.subplots(1, 3, width_ratios=w) for r, w in zip(rows, (top, bottom))])
    for r in rows:
        r.get_layout_engine().set(w_pad=0.12, h_pad=0.06, wspace=0.03)
    return fig, axs


def _bars(ax, x, ys, color, width, fmt="{:.0f}", fs=7.4, hatch=None):
    """Bars with their values on top."""
    ax.bar(x, ys, width, color=color, edgecolor=S.SURFACE, linewidth=1.2, zorder=3, hatch=hatch)
    for a, y in zip(x, ys):
        ax.annotate(fmt.format(y), (a, y), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom", fontsize=fs, color=S.INK)


def hardware(out) -> None:
    syn, pnr = _load("synthesis")["rows"], _load("place_route")["rows"]
    asic, faults = _load("asic"), _load("fault_coverage")["rows"]
    p8 = PAPER["table3"]["Proposed"]
    fig, axs = _grid()

    # (a) LUTs against word length
    ax = axs[0, 0]
    S.panel_label(ax, "a")
    cats = [(8, "paper"), (10, "paper"), (12, "paper"), (16, "paper"), (12, "fine"), (16, "fine")]
    x = np.arange(len(cats)) + np.array([0, 0, 0, 0, 0.35, 0.35])
    for d, c, off in (("compact", COMPACT, -0.2), ("fig5", FIG5, 0.2)):
        _bars(ax, x + off, [_row(syn, design=d, w=w, mode=m, pipe=0)["lut"] for w, m in cats], c, 0.4)
    ax.plot([-0.46, 0.45], [p8[1]] * 2, color=S.INK, lw=1.4, ls=DASH, zorder=5)
    ax.plot([-0.46, -0.46], [p8[1], 1130], color=S.INK2, lw=0.7, zorder=5)
    ax.text(-0.46, 1150, f"the paper: {p8[1]}\n(Table 3, quoted)", fontsize=7.4, color=S.INK2, ha="left", va="bottom")
    ax.set_xlim(-0.75, None)
    ax.set_xticks(x, [f"{w}" for w, _ in cats])
    ax.set_xlabel("word length W:  paper's constants (left), fine constants (right)")
    ax.set_ylabel("six-input LUTs")
    ax.set_ylim(0, 2450)
    ax.grid(axis="x", visible=False)
    ax.set_title("LUTs of the 8-point processor (Yosys, 7-series)", loc="left")
    ax.legend(handles=[Patch(color=COMPACT, label="compact architecture"), Patch(color=FIG5, label="pipeline as drawn in Fig. 5")], loc="upper left")

    # (b) LUTs by unit
    ax = axs[0, 1]
    S.panel_label(ax, "b")
    u = {r["design"][6:]: r["lut"] for r in syn if r["design"].startswith("unit: ")}
    lab = ["stage 1", "stage 2", "stage 3", "stage 4", "control\nstore"]
    x = np.arange(5)
    comp = [u[f"stage {i}, compact"] for i in (1, 2, 3, 4)] + [u["control store"]]
    f5 = [u[f"stage {i}, Fig. 5"] for i in (1, 2, 3, 4)]
    _bars(ax, x - 0.2, comp, COMPACT, 0.4)
    _bars(ax, x[:4] + 0.2, f5, FIG5, 0.4)
    for xx, n, h in ((3 - 0.2, u["rotation, folded"], comp[3]), (3 + 0.2, u["rotation, Fig. 5"], f5[3])):
        ax.bar([xx], [n], 0.4, facecolor="none", edgecolor=S.SURFACE, hatch="///", linewidth=0, zorder=4)
    ax.annotate(f"hatched: rotation unit,\n{u['rotation, Fig. 5']} → {u['rotation, folded']} LUT", (3.02, u["rotation, Fig. 5"] * 0.72), xytext=(1.0, u["rotation, Fig. 5"] * 0.72),
                fontsize=8, color=S.INK, ha="left", va="center", arrowprops=dict(arrowstyle="-", color=S.INK2, lw=0.8))
    ax.annotate("in the stages", (4.2, 0), xytext=(0, 3), textcoords="offset points", fontsize=6.8, color=S.INK2, ha="center", va="bottom", rotation=90)
    ax.set_xticks(x, lab)
    ax.set_xlim(-0.6, 4.6)
    ax.set_ylabel("six-input LUTs, each unit on its own")
    ax.set_ylim(0, 1.1 * max(f5))
    ax.grid(axis="x", visible=False)
    ax.set_title("Where the LUTs go, W = 8, paper's constants", loc="left")

    # (c) clock against pipeline depth
    ax = axs[0, 2]
    S.panel_label(ax, "c")
    xc = [r for r in pnr if r["device"] == "xc7a50t-1"]
    D = range(5)
    rows = [_row(xc, design="compact", w=8, pipe=p) for p in D]
    med = [r["mhz_median"] for r in rows]
    ax.errorbar(D, med, yerr=[[m - r["mhz_min"] for m, r in zip(med, rows)], [r["mhz_max"] - m for m, r in zip(med, rows)]], color=COMPACT, lw=2,
                elinewidth=1.1, capsize=3, zorder=3, **S.marker_kw(COMPACT, 7))
    f5r = _row(xc, design="fig5", w=8)
    ax.axhline(p8[5], color=S.INK, lw=1.2, ls=DASH, zorder=2)
    ax.axhline(f5r["mhz_median"], color=FIG5, lw=1.6, ls=DASH, zorder=2)
    ax.text(-0.25, p8[5] + 3, f"the paper: {p8[5]} MHz (Table 3, XC7A25T, Vivado; quoted)", fontsize=7.4, color=S.INK2, va="bottom")
    ax.text(4.25, f5r["mhz_median"] + 3, f"pipeline as drawn in Fig. 5: {f5r['mhz_median']:.0f} MHz", fontsize=7.4, color=S.INK2, va="bottom", ha="right")
    ax.annotate(f"{med[4]:.0f} MHz", (4, med[4]), xytext=(-9, 0), textcoords="offset points", fontsize=8.4, color=S.INK, ha="right", va="center")
    ax.annotate(f"{med[0]:.0f} MHz", (0, med[0]), xytext=(9, -4), textcoords="offset points", fontsize=8.4, color=S.INK, ha="left", va="top")
    ax.set_xticks(list(D))
    ax.set_xlim(-0.35, 4.35)
    ax.set_ylim(100, 330)
    ax.set_xlabel("PIPE: extra register levels in the rotation unit (latency 19 + PIPE clocks)")
    ax.set_ylabel("clock (MHz)")
    ax.set_title(f"Clock after routing, Artix-7 −1 (median, range of {rows[0]['seeds']} seeds)", loc="left")

    # (d), (e) standard cells
    order = [("fig5", 0, "pipeline as drawn in Fig. 5", FIG5), ("compact", 0, "compact", COMPACT), ("compact", 4, "compact, PIPE = 4", COMPACT),
             ("even-odd", 0, "even–odd, 4 multipliers", OTHER)]
    for ax, lab, key, fmt, yl, title in (
            (axs[1, 0], "d", lambda r: r["gate_equivalents"] / 1000, "{:.1f}", "area (thousand NAND2 equivalents)", "Standard-cell area, SkyWater 130 nm, 100 MHz"),
            (axs[1, 1], "e", lambda r: r["power_photo"]["pj_per_sample"], "{:.0f}", "energy per sample (pJ)", "Energy per sample, photograph, gate-level simulation")):
        S.panel_label(ax, lab)
        for g, w in enumerate((8, 16)):
            x = np.arange(4) + 4.7 * g
            for i, (d, p, _, c) in enumerate(order):
                _bars(ax, [x[i]], [key(_row(asic["rows"], design=d, w=w, pipe=p))], c, 0.82, fmt, 8, hatch="///" if p else None)
        ax.set_xticks([1.5, 6.2], ["W = 8, paper's constants", "W = 16, fine constants"], fontsize=8.6)
        ax.tick_params(axis="x", length=0)
        ax.set_ylim(0, ax.get_ylim()[1] * 1.06)
        ax.legend(handles=[Patch(facecolor=c, edgecolor=S.SURFACE, hatch="///" if p else None, label=n) for _, p, n, c in order], loc="upper left", handlelength=2.2)
        ax.set_ylabel(yl)
        ax.grid(axis="x", visible=False)
        ax.set_title(title, loc="left")

    # (f) stuck-at faults
    ax = axs[1, 2]
    S.panel_label(ax, "f")
    names = {"compact": "compact", "fig5": "Fig. 5"}
    tests = (("found_by_vectors", "vector set of the word length", "o", S.S1), ("found_by_selftest", "on-chip self-test", "s", S.S2), ("found_by_any", "all tests together", "D", S.INK))
    ys = np.arange(len(faults))[::-1]
    for y, r in zip(ys, faults):
        v = [100 * r[k] / r["faults"] for k, *_ in tests]
        ax.plot([min(v), max(v)], [y, y], color=S.AXIS, lw=2, zorder=2)
        for t, (_, _, m, c) in zip(v, tests):
            ax.plot([t], [y], marker=m, ms=8, color=c, markeredgecolor=S.SURFACE, markeredgewidth=1.2, zorder=3)
    ax.set_yticks(ys, [f"{names[r['arch']]}, W = {r['w']}, {'paper' if r['mode'] == 'paper' else 'fine'}" + (f",\nPIPE = {r['pipe']}" if r["pipe"] else "") for r in faults])
    ax.set_ylim(-0.6, len(faults) - 0.1)
    ax.set_xlim(min(86, 100 * min(r["found_by_vectors"] / r["faults"] for r in faults) - 1), 100)
    ax.set_xlabel("stuck-at faults found (%)")
    ax.grid(axis="y", visible=False)
    ax.set_title("Stuck-at fault coverage, gate-level netlists", loc="left")
    ax.legend(handles=[Line2D([], [], marker=m, ls="", color=c, ms=7, label=n) for _, n, m, c in tests], loc="upper left", handlelength=1)
    S.save(fig, out)


SHOWN = (("double precision", "double precision", S.INK, "-", None), ("processor, paper, W = 12", "processor, W = 12", S.S1, "-", "o"),
         ("processor, paper, W = 10", "processor, W = 10", S.S1, DASH, "s"), ("LO", "LO (Lengwehasatit, Ortega)", S.S3, "-", "D"),
         ("RDCT", "RDCT (Cintra, Bayer)", S.S2, "-", "^"))
LABEL = {"BAS-2008": "BAS-2008 (Bouguezel et al.)", "SDCT": "SDCT (Haweel)", "HEVC": "HEVC core transform", "LO": "LO", "RDCT": "RDCT"}


def pictures(out) -> None:
    bsd, rd, ecg = _load("bsd100"), _load("jpeg_rd"), _load("ecg")
    fig, axs = _grid()
    WS = [8, 10, 12, 14, 16]
    # (a), (b) SSIM of BSD-100 beside the paper
    for ax, n, tab, lab in ((axs[0, 0], 8, 6, "a"), (axs[0, 1], 16, 7, "b")):
        S.panel_label(ax, lab)
        rows = [_row(bsd["rows"], n=n, mode="paper", w=w) for w in WS]
        ax.plot(WS, [r["ssim_mean"] for r in rows], color=S.S1, label="this repository, paper's constants", zorder=4, **S.marker_kw(S.S1, 7))
        ax.plot(WS, [r["paper_ssim"] for r in rows], color=S.QUOTED, ls=DASH, label=f"the paper, Table {tab} (quoted)", zorder=3, **{**S.marker_kw(S.QUOTED, 7), "marker": "s"})
        ax.set_ylim(0.5, 1.03)
        ax.set_xticks(WS)
        ax.set_xlabel("word length W (bits)")
        ax.set_ylabel("SSIM, mean of 100 pictures")
        ax.set_title(f"BSD-100, {n} × {n} blocks: SSIM", loc="left")
        ax.legend(loc="lower right")
    # (c) PSNR of BSD-100
    ax = axs[0, 2]
    S.panel_label(ax, "c")
    for m, c in S.MODE_COLOR.items():
        for n, ls, mk in ((8, "-", "o"), (16, DASH, "s")):
            rows = [_row(bsd["rows"], n=n, mode=m, w=w) for w in WS]
            ys = [r["psnr_of_mean_mse"] if r["psnr_of_mean_mse"] is not None else np.nan for r in rows]
            ax.plot(WS, ys, color=c, ls=ls, label=f"{n} × {n}, {S.MODE_LABEL[m]}", zorder=3, **{**S.marker_kw(c, 6.5), "marker": mk})
    top = np.nanmax([r["psnr_of_mean_mse"] or np.nan for r in bsd["rows"]]) + 9
    lossless = [(r["w"], r["n"], r["mode"]) for r in bsd["rows"] if r["psnr_of_mean_mse"] is None]
    for w, n, m in lossless:
        ax.scatter([w + (0.13 if n == 16 else -0.13)], [top - 3], marker="^", s=48, color=S.MODE_COLOR[m], edgecolor=S.SURFACE, zorder=4)
    if lossless:
        ax.text(8, top - 3, "▲ all 100 pictures reconstructed exactly", fontsize=7.4, color=S.INK2, va="center")
    ax.set_ylim(20, top)
    ax.set_xticks(WS)
    ax.set_xlabel("word length W (bits)")
    ax.set_ylabel("PSNR (dB), from the mean square error of the set")
    ax.set_title("BSD-100: PSNR", loc="left")
    ax.legend(loc="lower right")
    # (d) rate-distortion
    ax = axs[1, 0]
    S.panel_label(ax, "d")
    for name, label, c, ls, mk in SHOWN:
        r = _row(rd["rows"], transform=name)
        kw = {**S.marker_kw(c, 6), "marker": mk} if mk else {}
        ax.plot(r["bpp"], r["psnr"], color=c, ls=ls, lw=3.4 if mk is None else 1.6, alpha=0.35 if mk is None else 1, label=label, zorder=2 if mk is None else 3, **kw)
    ax.set_xlabel("bit per pixel")
    ax.set_ylabel("PSNR (dB)")
    ax.set_ylim(top=ax.get_ylim()[1] + 1.5)
    ax.set_title(f"JPEG, 24 Kodak pictures, quality {rd['quality'][0]} … {rd['quality'][-1]}", loc="left")
    ax.legend(loc="upper left")
    # (e) bit-rate differences
    ax = axs[1, 1]
    S.panel_label(ax, "e")
    rows = sorted((r for r in rd["rows"] if r["transform"] != "double precision" and r["bd_rate_percent"] is not None), key=lambda r: r["bd_rate_percent"])
    ys = np.arange(len(rows))[::-1]
    for y, r in zip(ys, rows):
        v, own = r["bd_rate_percent"], r["transform"].startswith("processor")
        c = S.S1 if own else S.S3
        ax.plot([0, v], [y, y], color=c, lw=2, zorder=2)
        ax.plot([v], [y], marker="o" if own else "D", ms=8, color=c, markeredgecolor=S.SURFACE, markeredgewidth=1.2, zorder=3)
        ax.annotate(("0.00" if abs(v) < 0.005 else f"{v:+.2f}".replace("-", "−")) if abs(v) < 10 else f"{v:+.0f}", (max(v, 0), y), xytext=(8, 0), textcoords="offset points", fontsize=7.8, color=S.INK, va="center")
    ax.axvline(0, color=S.INK2, lw=0.9, zorder=1)
    ax.set_xscale("symlog", linthresh=1, linscale=0.6)
    ax.set_xlim(-2, 700)
    ax.set_xticks([-1, 0, 1, 10, 100], ["−1", "0", "1", "10", "100"])
    ax.set_yticks(ys, [r["transform"].replace("processor, paper,", "processor,").replace("processor, fine,", "processor, fine constants,") if r["transform"].startswith("processor")
                       else LABEL[r["transform"]] for r in rows])
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("difference to the double-precision DCT (%), lower = better")
    ax.legend(handles=[Line2D([], [], marker="o", color=S.S1, ms=7, label="this processor"), Line2D([], [], marker="D", color=S.S3, ms=7, label="published transforms")],
              loc="upper right")
    ax.set_title("JPEG: bit rate at equal PSNR (Bjøntegaard)", loc="left")
    # (f) ECG
    ax = axs[1, 2]
    S.panel_label(ax, "f")
    for d, label, c, ls, mk in (("double precision", "double precision", S.INK, "-", None), ("paper, W = 8", "processor, W = 8", S.S2, "-", "^"),
                                ("paper, W = 10", "processor, W = 10", S.S1, DASH, "s"), ("paper, W = 12", "processor, W = 12", S.S1, "-", "o")):
        rows = sorted((r for r in ecg["rows"] if r["dct"] == d), key=lambda r: r["step"])
        kw = {**S.marker_kw(c, 6.5), "marker": mk} if mk else {}
        ax.plot([r["compression"] for r in rows], [r["prdn_percent"] for r in rows], color=c, ls=ls, lw=3.4 if mk is None else 1.6, alpha=0.35 if mk is None else 1,
                label=label, zorder=2 if mk is None else 3, **kw)
    ax.set_xlabel("compression ratio")
    ax.set_ylabel("reconstruction error PRDN (%)")
    ax.set_title("ECG (MIT-BIH record 208), 1-D processor", loc="left")
    ax.legend(loc="upper left")
    S.save(fig, out)
