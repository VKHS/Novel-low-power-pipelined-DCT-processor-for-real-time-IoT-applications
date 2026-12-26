#!/usr/bin/env python3
"""A photograph on its way through the Verilog, and the card for links to the repository.

    python3 scripts/make_hero.py        # -> animations/04_photograph.gif and .mp4, figures/social_preview.png

A photograph goes through the Verilog of the 2-D processor (Verilator).  Left: the pixels, which
fade once they have been sent; middle: the coefficients of the block that is leaving; right: the
picture rebuilt from the words that the RTL returned.  Area and clock are read from
experiments/results.  gifsicle, if installed, makes the file smaller.
"""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "scripts"), str(ROOT / "experiments")]
from figs.film import encode  # noqa: E402
from make_animations import OUT, index, note_film  # noqa: E402

W = 12
FONTS = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
INK, INK2, LINE = (25, 25, 25), (102, 102, 102), (222, 222, 222)
BLUE, ORANGE = (37, 125, 224), (224, 97, 31)
GREEN = (0, 150, 121)


def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"DejaVuSans{'Mono' if mono else ''}{'-Bold' if bold else ''}.ttf"), size)


def results() -> dict:
    load = lambda n: json.loads((ROOT / "experiments" / "results" / f"{n}.json").read_text())["rows"]       # noqa: E731
    pick = lambda rows, **k: next(r for r in rows if all(r[a] == b for a, b in k.items()))                 # noqa: E731
    syn, pnr = load("synthesis"), load("place_route")
    core, two = pick(syn, design="compact", w=8, pipe=4), pick(syn, design="2-D compact", w=12, pipe=4)
    clk1 = pick(pnr, device="xc7a50t-1", design="compact", w=8, pipe=4)["mhz_median"]
    clk2 = pick(pnr, device="xc7a50t-1", design="2-D compact")["mhz_median"]
    return {"lut1": core["lut"], "lut2": two["lut"] + two["lut_ram"], "mhz1": clk1, "mhz2": clk2, "fps": clk2 * 1e6 / (1920 * 1088)}


def rounded(d: ImageDraw.ImageDraw, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def aa(size, paint) -> Image.Image:
    """Shapes drawn at three times the size and reduced: smooth corners and arrow heads."""
    k = 3
    im = Image.new("RGBA", (size[0] * k, size[1] * k), (255, 255, 255, 0))
    paint(ImageDraw.Draw(im), k)
    return im.resize(size, Image.LANCZOS)


def heat(block: np.ndarray, cell: int) -> Image.Image:
    """8 x 8 coefficients: blue negative, orange positive, strength by magnitude (logarithmic)."""
    v = np.sign(block) * np.clip(np.log2(1 + np.abs(block)) / 11.0, 0, 1)
    c = np.where(v[..., None] >= 0, np.array(ORANGE, float), np.array(BLUE, float))
    rgb = 255 + (c - 255) * np.abs(v)[..., None] ** 0.8
    rgb = np.where(np.abs(v)[..., None] < 1e-6, 244, rgb)
    im = Image.fromarray(np.round(rgb).astype(np.uint8)).resize((8 * cell, 8 * cell), Image.NEAREST)
    d = ImageDraw.Draw(im)
    for i in range(9):
        p = min(i * cell, 8 * cell - 1)
        d.line([(p, 0), (p, 8 * cell)], fill=(255, 255, 255))
        d.line([(0, p), (8 * cell, p)], fill=(255, 255, 255))
    return im


def text(d, xy, s, f, fill=INK, anchor="la"):
    d.text(xy, s, font=f, fill=fill, anchor=anchor)


def main() -> int:
    from rtl_photos import through_rtl
    from skimage import data
    from pdct import dct2d
    from pdct.images import luma
    img = luma(data.chelsea()[4:292, 20:404])                           # 384 x 288 pixels
    h, w = img.shape
    words, clocks, first = through_rtl(img, W, 0)
    rec = np.clip(np.round(dct2d.reconstruct(words * dct2d.coef_scale(8, W), img.shape)), 0, 255).astype(np.uint8)
    model = dct2d.dct2d_fixed(dct2d.to_blocks(img.astype(np.int64) - 128, 8), W, "paper", 8)
    wrong = int((words != model).sum())
    assert wrong == 0
    by, bx = h // 8, w // 8
    res = results()
    psnr = dct2d.psnr(img, rec)

    CW, CH, X1, Y1 = 1280, 452, 26, 58
    X2 = CW - 26 - w
    cx0, cx1 = X1 + w + 62, X2 - 62
    mid = (cx0 + cx1) // 2
    cell = 17

    def shapes(d, k):
        rounded(d, [cx0 * k, (Y1 - 2) * k, cx1 * k, (Y1 + h + 2) * k], 14 * k, fill=(255, 248, 243), outline=ORANGE, width=2 * k)
        for i in range(7):                                             # pins
            y = Y1 + 26 + i * 39
            for x in (cx0 - 9, cx1):
                d.rectangle([x * k, y * k, (x + 9) * k, (y + 9) * k], fill=(196, 196, 196))
    base = Image.new("RGB", (CW, CH), "white")
    layer = aa((CW, CH), shapes)
    base.paste(layer, (0, 0), layer)
    d = ImageDraw.Draw(base)
    f20b, f17, f16 = font(22, bold=True), font(17), font(16)
    text(d, (X1, 24), "8-bit pixels in", f20b)
    text(d, (mid, 24), "the Verilog of this repository", f20b, anchor="ma")
    text(d, (X2, 24), "rebuilt from its coefficients", f20b)
    text(d, (mid, Y1 + 14), "pdct8_2d", font(22, bold=True, mono=True), ORANGE, "ma")
    text(d, (mid, Y1 + 44), "no multiplier, one pixel per clock", f17, INK2, "ma")
    text(d, (mid, Y1 + h - 50), f"{res['lut2']} LUT   0 DSP", f20b, INK, "ma")
    text(d, (mid, Y1 + h - 23), f"{res['mhz2']:.0f} MHz on an Artix-7", f16, INK2, "ma")
    hx, hy = mid - 4 * cell, Y1 + 80
    d.rectangle([X2 - 1, Y1 - 1, X2 + w, Y1 + h], fill=(246, 246, 246), outline=LINE)

    faded = (255 - (255 - img.astype(np.float32)) * 0.22).astype(np.uint8)
    per = 24                                                             # blocks per frame
    total = by * bx
    frames, dur = [], []
    marks = list(range(0, total, per)) + [total]
    for n, sent in enumerate(marks):
        fr = base.copy()
        d = ImageDraw.Draw(fr)
        done_px = min(sent * 64, total * 64)
        out_blocks = total if sent == total else max(0, (done_px - first) // 64)
        left = img.copy()
        right = np.full_like(img, 246)
        for r in range(by):
            a, b = min(max(sent - r * bx, 0), bx) * 8, min(max(out_blocks - r * bx, 0), bx) * 8
            left[8 * r:8 * r + 8, :a] = faded[8 * r:8 * r + 8, :a]
            right[8 * r:8 * r + 8, :b] = rec[8 * r:8 * r + 8, :b]
        fr.paste(Image.fromarray(left), (X1, Y1))
        fr.paste(Image.fromarray(right), (X2, Y1))
        cur = min(max(out_blocks - 1, 0), total - 1)
        fr.paste(heat(words[cur // bx, cur % bx], cell), (hx, hy))
        if sent < total:
            r, c = divmod(sent, bx)
            d.rectangle([X1 + 8 * c - 2, Y1 + 8 * r - 2, X1 + 8 * c + 9, Y1 + 8 * r + 9], outline=ORANGE, width=3)
            r, c = divmod(cur, bx)
            d.rectangle([X2 + 8 * c - 2, Y1 + 8 * r - 2, X2 + 8 * c + 9, Y1 + 8 * r + 9], outline=ORANGE, width=3)
        for side, (xa, xb), col in ((0, (X1 + w + 8, cx0 - 13), INK2), (1, (cx1 + 13, X2 - 8), ORANGE)):       # streams
            y, step = Y1 + h // 2, 11
            for x in range(xa + (n * 4) % step, xb - 5, step):
                if sent < total:
                    d.rectangle([x, y - 3, x + 5, y + 2], fill=col)
        y = Y1 + h + 24
        clk = clocks if sent == total else done_px
        cols = [(X1, "clock", f"{clk:,}"), (X1 + 215, "pixels in", f"{done_px:,}"), (hx - 78, "words out", f"{out_blocks * 64:,}")]
        for x, a, b in cols:
            text(d, (x, y), a, f16, INK2)
            text(d, (x, y + 22), b, font(26, bold=True))
        if out_blocks:
            m = np.zeros(img.shape, bool)
            m[:8 * (out_blocks // bx)] = True
            m[8 * (out_blocks // bx):8 * (out_blocks // bx) + 8, :8 * (out_blocks % bx)] = True
            mse = float(np.mean((img[m].astype(float) - rec[m]) ** 2))
            text(d, (X2, y), "PSNR so far" if sent < total else "PSNR of the picture", f16, INK2)
            text(d, (X2, y + 22), f"{10 * np.log10(255 ** 2 / mse):.1f} dB", font(26, bold=True))
        text(d, (hx + 104, y), "wrong words", f16, INK2)
        text(d, (hx + 104, y + 22), "0", font(26, bold=True), GREEN)
        frames.append(fr)
        dur.append(70)
    dur[0], dur[-1] = 500, 3200

    # one palette for all frames: greys for the photograph and the text, tints of the two colours
    ramp = lambda c, n, bg=(255, 255, 255): [tuple(round(b + (a - b) * i / (n - 1)) for a, b in zip(c, bg)) for i in range(n)]     # noqa: E731
    warm = (255, 248, 243)
    colours = list(dict.fromkeys([(g, g, g) for g in range(0, 249, 4)] + [(255, 255, 255), warm, GREEN] + ramp(BLUE, 24) + ramp(ORANGE, 24) + ramp(INK, 10, warm)
                                 + ramp(ORANGE, 8, warm) + ramp(GREEN, 6)))
    pal = Image.new("P", (1, 1))
    pal.putpalette([v for c in colours for v in c] + [0] * (768 - 3 * len(colours)))
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    out = OUT / "04_photograph.gif"
    q[0].save(out, save_all=True, append_images=q[1:], duration=dur, loop=0, optimize=False)
    if shutil.which("gifsicle"):
        subprocess.run(["gifsicle", "-b", "-O3", "--no-warnings", str(out)], check=True)
    with tempfile.TemporaryDirectory() as tmp:                         # the same pictures as a film, one step = 70 ms
        k = 0
        for fr, ms in zip(frames, dur):
            for _ in range(max(1, round(ms / 70))):
                fr.save(Path(tmp) / f"{k:05d}.png", compress_level=1)
                k += 1
        encode(Path(tmp) / "%05d.png", "100/7", out.with_suffix(""))
    note_film("04_photograph", sum(dur) / 1000)
    (OUT / "README.md").write_text(index(), encoding="utf-8")
    print(f"animations/04_photograph.gif, .mp4: {len(frames)} pictures, {CW} x {CH}, {out.stat().st_size / 1e6:.2f} and {out.with_suffix('.mp4').stat().st_size / 1e6:.2f} MB; "
          f"{clocks:,} clocks, {psnr:.1f} dB, {wrong} wrong words")

    # ---------------------------------------------------------------- card for links (Settings, Social preview)
    PW, PH = 1280, 640
    card = Image.new("RGB", (PW, PH), "white")
    bar = aa((PW, PH), lambda d, k: d.rectangle([0, 0, 14 * k, PH * k], fill=BLUE))
    card.paste(bar, (0, 0), bar)
    d = ImageDraw.Draw(card)
    text(d, (64, 52), "Multiplier-free DCT processor", font(54, bold=True))
    text(d, (64, 128), "Verilog, HLS, Python, MATLAB and ONNX, equal bit for bit", font(28), INK2)
    pw = 330
    for x, im in ((64, img), (PW - 64 - pw, rec)):
        card.paste(Image.fromarray(im).resize((pw, pw * h // w), Image.LANCZOS), (x, 210))
    m = PW // 2
    s = aa((PW, PH), lambda d, k: (rounded(d, [(m - 150) * k, 210 * k, (m + 150) * k, (210 + pw * h // w) * k], 16 * k, fill=(255, 248, 243), outline=ORANGE, width=3 * k),
                                   d.line([(64 + pw + 14) * k, 334 * k, (m - 172) * k, 334 * k], fill=INK2, width=5 * k),
                                   d.polygon([((m - 156) * k, 334 * k), ((m - 176) * k, 323 * k), ((m - 176) * k, 345 * k)], fill=INK2),
                                   d.line([(m + 153) * k, 334 * k, (PW - 64 - pw - 28) * k, 334 * k], fill=ORANGE, width=5 * k),
                                   d.polygon([((PW - 64 - pw - 10) * k, 334 * k), ((PW - 64 - pw - 30) * k, 323 * k), ((PW - 64 - pw - 30) * k, 345 * k)], fill=ORANGE)))
    card.paste(s, (0, 0), s)
    d = ImageDraw.Draw(card)
    text(d, (m, 228), "8 × 8 DCT", font(30, bold=True), ORANGE, "ma")
    c = words[by // 2, bx // 2 - 3]
    card.paste(heat(c, 19), (m - 76, 280))
    for i, (a, b) in enumerate(((f"{res['lut1']} LUT", "8-point core, W = 8"), ("0 DSP", "shifts and adds only"),
                                (f"{res['mhz1']:.0f} MHz", "Artix-7, open tools"), (f"{res['fps']:.0f} fps", "1080p, 8 × 8 processor"))):
        x = 64 + i * 294
        text(d, (x, 506), a, font(42, bold=True))
        text(d, (x, 562), b, font(21), INK2)
    p = ROOT / "figures" / "social_preview.png"
    b = io.BytesIO()
    card.quantize(colors=200, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(b, "PNG")
    p.write_bytes(b.getvalue())
    print(f"figures/social_preview.png: {PW} x {PH}, {p.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
