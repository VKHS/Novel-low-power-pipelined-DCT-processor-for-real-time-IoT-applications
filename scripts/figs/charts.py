"""Charts: accuracy against word length, the photographs, error maps, the resolution ladder,
zonal compression and switching activity.  Numbers come from artifact/data/evidence.json;
pictures are recomputed from the models."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np

from pdct import dct2d, images

from . import style as S

WS = list(range(8, 17))
WSI = [8, 10, 12, 14, 16]
SIZES = ["QCIF", "CIF", "VGA", "720p", "1080p"]
SRC_COLOR = [S.S1, S.S2, S.S3, S.S4]


def _nice(name: str) -> str:
    return name.replace("_", " ")


def _sqnr(ev, n, m, w):
    return next(r["sqnr"] for r in ev["accuracy_1d"]["rows"] if r["n"] == n and r["mode"] == m and r["w"] == w)


def _photo_rows(ev, n, m, w):
    return [r for r in ev["photos"]["rows"] if r["n"] == n and r["mode"] == m and r["w"] == w]


def _line(ax, xs, ys, color, label=None, ls="-", marker=True, z=3):
    kw = S.marker_kw(color, 6) if marker else {}
    ax.plot(xs, ys, color=color, ls=ls, label=label, zorder=z, **kw)


# ------------------------------------------------------------------ accuracy
def accuracy(out, ev) -> None:
    fig, axs = plt.subplots(2, 3, figsize=(15.5, 8.6))
    lim = ev["ss2_limit"]
    for ax, n, lab in ((axs[0, 0], 8, "a"), (axs[0, 1], 16, "b")):
        S.panel_label(ax, lab)
        for m in ("paper", "fine"):
            _line(ax, WS, [_sqnr(ev, n, m, w) for w in WS], S.MODE_COLOR[m], S.MODE_LABEL[m])
        if n == 8:
            ax.axhline(lim["exact"], color=S.QUOTED, lw=1.1, ls=(0, (4, 3)), zorder=2)
            ax.text(8.1, lim["exact"] + 1.2, f"paper's rotations, √2/2 exact (floating point): {lim['exact']:.1f} dB",
                    fontsize=7.2, color=S.INK2)
        ax.set_xlabel("word length W (bits)")
        ax.set_ylabel("SQNR (dB)")
        ax.set_ylim(20, 92)
        ax.set_title(f"{n}-point transform, 20 000 random frames", loc="left")
        ax.legend(loc="upper left")
    # (c) photographs, PSNR
    ax = axs[0, 2]
    S.panel_label(ax, "c")
    top = 74
    for m in ("paper", "fine"):
        for n, ls in ((8, "-"), (16, (0, (4, 2)))):
            ys, ex = [], []
            for w in WSI:
                rows = _photo_rows(ev, n, m, w)
                fin = [r["psnr"] for r in rows if not r["exact"]]
                ys.append(np.mean(fin) if fin else np.nan)
                ex.append(len(rows) - len(fin))
            _line(ax, WSI, ys, S.MODE_COLOR[m], f"{n} × {n}, {S.MODE_LABEL[m]}", ls=ls)
            for w, e in zip(WSI, ex):
                if e == len(_photo_rows(ev, n, m, w)):
                    ax.scatter([w + (0.12 if n == 16 else -0.12)], [top - 2], marker="^", s=46, color=S.MODE_COLOR[m],
                               edgecolor=S.SURFACE, zorder=4)
    ax.text(8.0, top - 0.6, "▲ every photograph reconstructed exactly", fontsize=7, color=S.INK2, va="top")
    ax.set_ylim(20, top)
    ax.set_xticks(WSI)
    ax.set_xlabel("word length W (bits)")
    ax.set_ylabel("mean PSNR of 12 photographs (dB)")
    ax.set_title("Photographs, 8-bit reconstruction", loc="left")
    ax.legend(loc="lower right", fontsize=7)
    # (d), (e) SSIM against the paper's tables
    for ax, n, tab, lab in ((axs[1, 0], 8, "table6", "d"), (axs[1, 1], 16, "table7", "e")):
        S.panel_label(ax, lab)
        for m in ("paper", "fine"):
            ys = [np.mean([r["ssim"] for r in _photo_rows(ev, n, m, w)]) for w in WSI]
            _line(ax, WSI, ys, S.MODE_COLOR[m], f"this repository, {S.MODE_LABEL[m]}")
        ax.plot(WSI, ev["paper"][tab]["Proposed"], color=S.QUOTED, ls=(0, (4, 3)), zorder=2,
                label=f"paper, Table {tab[-1]} (BSD-100, quoted)", **S.marker_kw(S.QUOTED, 5))
        ax.set_ylim(0.5, 1.01)
        ax.set_xticks(WSI)
        ax.set_xlabel("word length W (bits)")
        ax.set_ylabel("mean SSIM")
        ax.set_title(f"{n} × {n} blocks: SSIM against Table {tab[-1]}", loc="left")
        ax.legend(loc="lower right", fontsize=7)
    # (f) coefficient error
    ax = axs[1, 2]
    S.panel_label(ax, "f")
    for m in ("paper", "fine"):
        for n, ls in ((8, "-"), (16, (0, (4, 2)))):
            ys = [np.mean([r["coef_err_rms"] for r in _photo_rows(ev, n, m, w)]) for w in WSI]
            _line(ax, WSI, ys, S.MODE_COLOR[m], f"{n} × {n}, {S.MODE_LABEL[m]}", ls=ls)
    ax.set_yscale("log")
    ax.set_xticks(WSI)
    ax.set_xlabel("word length W (bits)")
    ax.set_ylabel("RMS coefficient error (pixel units)")
    ax.set_title("Coefficient error of the photographs", loc="left")
    ax.legend(loc="lower left", fontsize=7)
    fig.tight_layout(h_pad=2.2, w_pad=1.6)
    S.save(fig, out)


# ------------------------------------------------------------------ photographs
def photographs(out, ev) -> None:
    names = [i["name"] for i in ev["photos"]["images"]]
    fig, axs = plt.subplots(3, 4, figsize=(15.5, 11.2))
    for ax, name in zip(axs.flat, names):
        img = images.load(name)
        ax.imshow(img, cmap="gray", vmin=0, vmax=255, interpolation="lanczos")
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.grid(False)
        h, w = img.shape
        ps = {wl: next(r for r in ev["photos"]["rows"] if r["image"] == name and r["n"] == 8 and r["mode"] == "paper" and r["w"] == wl)
              for wl in (8, 12, 16)}
        ax.set_title(f"{_nice(name)}  ·  {w} × {h}", loc="left", fontsize=9.5)
        ax.text(0.0, -0.035, "PSNR " + " / ".join(f"{ps[wl]['psnr']:.1f}" for wl in (8, 12, 16)) + " dB, SSIM "
                + " / ".join(f"{ps[wl]['ssim']:.3f}" for wl in (8, 12, 16)) + "  (W = 8 / 12 / 16)",
                transform=ax.transAxes, fontsize=7.2, color=S.INK2, va="top")
    fig.suptitle("Twelve photographs at their own sizes through the 8 × 8 processor (paper's constants)",
                 x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.97), h_pad=2.4)
    S.save(fig, out)


# ------------------------------------------------------------------ error maps
def error_maps(out) -> None:
    name, (r0, c0, sz) = "chelsea", (40, 120, 224)
    img = np.asarray(images.load(name))
    fig, axs = plt.subplots(2, 4, figsize=(15.5, 8.2), gridspec_kw=dict(width_ratios=[1, 1, 1, 1.05]))
    crop = (slice(r0, r0 + sz), slice(c0, c0 + sz))
    axs[0, 0].imshow(img[crop], cmap="gray", vmin=0, vmax=255)
    axs[0, 0].set_title(f"{name}, {sz} × {sz} detail", loc="left", fontsize=9.5)
    lim = 4
    errs = {}
    for row, m in enumerate(("paper", "fine")):
        for col, w in enumerate((8, 10, 12)):
            c = dct2d.image_coefficients(img, w, m, 8)
            rec = np.clip(np.round(dct2d.reconstruct(c, img.shape)), 0, 255)
            e = rec - img
            errs[(m, w)] = e
            ax = axs[row, col + 1]
            im = ax.imshow(e[crop], cmap="RdBu_r", vmin=-lim, vmax=lim, interpolation="nearest")
            ps = dct2d.psnr(img, rec)
            ax.set_title(f"{S.MODE_LABEL[m]}, W = {w}: " + ("exact" if ps == float("inf") else f"{ps:.1f} dB"),
                         loc="left", fontsize=9.5, color=S.INK)
    for ax in axs.flat:
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
    cb = fig.colorbar(im, ax=axs[:, 1:], fraction=0.018, pad=0.01, extend="both")
    cb.set_label("reconstruction − original (grey levels)", fontsize=8)
    cb.outline.set_visible(False)
    # histogram of the error values over the whole photograph
    ax = axs[1, 0]
    ax.axis("on")
    bins = np.arange(-6.5, 7.5, 1.0)
    for m, ls in (("paper", "-"), ("fine", (0, (4, 2)))):
        for w, a in ((8, 1.0), (12, 0.55)):
            h, _ = np.histogram(errs[(m, w)], bins=bins)
            ax.plot(bins[:-1] + 0.5, h / h.sum(), color=S.MODE_COLOR[m], ls=ls, alpha=a, lw=1.6,
                    label=f"{S.MODE_LABEL[m]}, W = {w}")
    ax.set_yscale("log")
    ax.set_xlabel("reconstruction − original")
    ax.set_ylabel("fraction of pixels")
    ax.set_title("whole photograph", loc="left", fontsize=9.5)
    ax.legend(fontsize=6.6, loc="lower center")
    ax.spines["left"].set_visible(True)
    ax.spines["bottom"].set_visible(True)
    ax.set_xticks(range(-6, 7, 2))
    ax.set_yticks([1e-5, 1e-3, 1e-1])
    S.save(fig, out)


# ------------------------------------------------------------------ resolution ladder
def ladder(out, ev) -> None:
    rows = ev["ladder"]["rows"]
    srcs = list(dict.fromkeys(r["source"] for r in rows))
    get = lambda s, z, n, w: next(r for r in rows if r["source"] == s and r["size"] == z and r["n"] == n and r["w"] == w)  # noqa: E731
    fig = plt.figure(figsize=(15.5, 9.0))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.0, 1.0], hspace=0.38, wspace=0.28)
    # (a) the five rungs to scale
    ax = fig.add_subplot(gs[0, :])
    S.panel_label(ax, "a")
    src = srcs[0]
    ladder_imgs = {e["size"]: e["image"] for e in images.ladder() if e["source"] == src}
    x = 0
    for z in SIZES:
        img = ladder_imgs[z]
        h, w = img.shape
        ax.imshow(img, cmap="gray", vmin=0, vmax=255, extent=(x, x + w, 0, h), interpolation="lanczos")
        r = get(src, z, 8, 12)
        ax.text(x, h + 25, f"{z}  {w} \u00d7 {h}", fontsize=8.5, color=S.INK, fontweight="bold", va="bottom")
        ax.text(x, -25, f"{r['blocks']:,} blocks\n{r['clocks_per_frame']:,} clocks", fontsize=7.2, color=S.INK2, va="top")
        x += max(w + 70, 540)
    ax.set_xlim(-10, x)
    ax.set_ylim(-230, 1180)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(f"{_nice(src)}: centre crop and Lanczos resampling to each size, drawn to scale; "
                 "clocks of the 8 × 8 processor per frame from the cycle model", loc="left", fontsize=9.5)
    # (b), (c) quality along the ladder
    for i, (w, key, lab, ttl) in enumerate(((8, "ssim", "b", "W = 8: SSIM"), (16, "psnr", "c", "W = 16: PSNR (dB)"))):
        axq = fig.add_subplot(gs[1, i])
        S.panel_label(axq, lab)
        for j, s in enumerate(srcs):
            _line(axq, range(5), [get(s, z, 8, w)[key] for z in SIZES], SRC_COLOR[j], _nice(s))
            _line(axq, range(5), [get(s, z, 16, w)[key] for z in SIZES], SRC_COLOR[j], None, ls=(0, (4, 2)))
        axq.set_xticks(range(5), SIZES)
        axq.set_title(f"{ttl}; solid 8 × 8, dashed 16 × 16", loc="left", fontsize=9.5)
        axq.legend(loc="best", fontsize=7)
    # (d) frame rate at the paper's clock
    axf = fig.add_subplot(gs[1, 2])
    S.panel_label(axf, "d")
    f8 = ev["paper"]["table3"]["Proposed"][5]
    clocks = [get(srcs[0], z, 8, 12)["clocks_per_frame"] for z in SIZES]
    fps = [f8 * 1e6 / c for c in clocks]
    axf.bar(range(5), fps, color=S.S1, width=0.6, zorder=3)
    for i, v in enumerate(fps):
        axf.text(i, v * 1.12, f"{v:,.0f}", ha="center", fontsize=7.6, color=S.INK)
    axf.axhline(60, color=S.QUOTED, lw=0.9, ls=(0, (4, 3)), zorder=2, label="60 frames/s")
    axf.axhline(30, color=S.QUOTED, lw=0.9, ls=(0, (1, 2)), zorder=2, label="30 frames/s")
    axf.legend(loc="upper right", fontsize=7)
    axf.set_yscale("log")
    axf.set_ylim(10, 3e4)
    axf.set_xticks(range(5), SIZES)
    axf.set_ylabel("frames per second")
    axf.set_title(f"8 \u00d7 8 processor, frames per second\nat {f8} MHz (the paper's clock, Table 3)", loc="left", fontsize=9.5)
    axf.grid(axis="x", visible=False)
    S.save(fig, out)


# ------------------------------------------------------------------ zonal compression
def compression(out, ev) -> None:
    rows = ev["compression"]["rows"]
    w, mode = ev["compression"]["w"], ev["compression"]["mode"]
    names = list(dict.fromkeys(r["image"] for r in rows))
    ks = sorted({r["keep"] for r in rows})
    name = names[0]
    img = np.asarray(images.load(name))
    crop = (slice(120, 376), slice(150, 406))
    fig = plt.figure(figsize=(15.5, 8.4))
    gs = fig.add_gridspec(1, 5, left=0.035, right=0.99, top=0.95, bottom=0.57, wspace=0.12)
    gb = fig.add_gridspec(1, 2, left=0.05, right=0.99, top=0.45, bottom=0.08, wspace=0.14)
    hw = dct2d.image_coefficients(img, w, mode, 8)
    ax = fig.add_subplot(gs[0, 0])
    ax.imshow(img[crop], cmap="gray", vmin=0, vmax=255)
    ax.set_title(f"{name}, original", loc="left", fontsize=9.5)
    S.panel_label(ax, "a")
    for i, k in enumerate(ks):
        m = dct2d.zonal_mask(8, k)
        rec = np.clip(np.round(dct2d.reconstruct(hw * m, img.shape)), 0, 255)
        r = next(q for q in rows if q["image"] == name and q["n"] == 8 and q["keep"] == k)
        ax = fig.add_subplot(gs[0, i + 1])
        ax.imshow(rec[crop], cmap="gray", vmin=0, vmax=255)
        ax.set_title(f"64:{k}   {r['psnr_hw']:.2f} dB, SSIM {r['ssim_hw']:.3f}", loc="left", fontsize=9)
    for ax in fig.axes:
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
    for j, (n, lab) in enumerate(((8, "b"), (16, "c"))):
        axp = fig.add_subplot(gb[0, j])
        S.panel_label(axp, lab)
        for i, nm in enumerate(names):
            rr = [next(q for q in rows if q["image"] == nm and q["n"] == n and q["keep"] == k) for k in ks]
            _line(axp, ks, [q["psnr_hw"] for q in rr], SRC_COLOR[i], _nice(nm))
            axp.scatter(ks, [q["psnr_float"] for q in rr], s=70, facecolor="none", edgecolor=S.INK, lw=0.9, zorder=4,
                        label="double precision" if i == 0 else None)
        axp.set_xticks(ks)
        axp.set_xlabel(f"coefficients kept per {n} × {n} block (zig-zag order)")
        axp.set_ylabel("PSNR (dB)")
        axp.set_title(f"{n * n}:k, processor at W = {w} (filled) and double precision (rings)", loc="left", fontsize=9.5)
        axp.legend(fontsize=7, loc="upper left")
    S.save(fig, out)


# ------------------------------------------------------------------ switching activity
def activity(out, ev) -> None:
    tg = ev["implementation"]["toggles"]["rows"]
    inputs = list(dict.fromkeys(r["input"] for r in tg))
    fig, axs = plt.subplots(1, 4, figsize=(15.5, 4.4), gridspec_kw=dict(width_ratios=[1, 1, 1, 1.25]))
    ymax = max(max(r["per_stage"].values()) for r in tg) * 1.15
    for ax, w, lab in zip(axs[:3], (8, 12, 16), "abc"):
        S.panel_label(ax, lab)
        for i, inp in enumerate(inputs):
            r = next(q for q in tg if q["input"] == inp and q["w"] == w and q["mode"] == "paper")
            ax.bar(np.arange(4) + (i - 0.5) * 0.36, [r["per_stage"][str(s)] for s in (1, 2, 3, 4)], width=0.33,
                   color=SRC_COLOR[i], label=f"{inp}: {r['total']:.0f}", zorder=3)
        ax.set_xticks(range(4), ["stage 1", "stage 2", "stage 3", "stage 4"])
        ax.set_ylim(0, ymax)
        ax.set_title(f"W = {w}: bit toggles per clock", loc="left", fontsize=9.5)
        ax.legend(fontsize=6.8, loc="upper left")
        ax.grid(axis="x", visible=False)
    axs[0].set_ylabel("register bits that change per clock")
    ax = axs[3]
    S.panel_label(ax, "d")
    regs = ev["implementation"]["registers"]
    ramp = ["#9cc6f4", "#4f97e6", "#16529f"]
    for i, w in enumerate((8, 12, 16)):
        R = regs[f"paper_w{w}"]
        per = [sum(r["total_bits"] for r in R if r["stage"] == s) for s in (1, 2, 3, 4, 0)]
        ax.bar(np.arange(5) + (i - 1) * 0.27, per, width=0.25, color=ramp[i], label=f"W = {w}: {sum(per)} bits", zorder=3)
    ax.set_xticks(range(5), ["stage 1", "stage 2", "stage 3", "stage 4", "control"])
    ax.set_ylabel("flip-flops")
    ax.set_title("Register bits per stage, paper's constants", loc="left", fontsize=9.5)
    ax.legend(fontsize=7, loc="upper left")
    ax.grid(axis="x", visible=False)
    fig.tight_layout(w_pad=1.2)
    S.save(fig, out)
