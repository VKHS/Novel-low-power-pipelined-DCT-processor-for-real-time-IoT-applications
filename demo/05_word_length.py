#!/usr/bin/env python3
"""What one more bit costs and what it brings: accuracy, picture quality and area against W.

    python3 demo/05_word_length.py
"""
import json

import numpy as np

from demo_tools import ROOT, Demo

from pdct import core8, dct2d, images, reference
from pdct.core8 import Config

d = Demo(__doc__)
area = {}
f = ROOT / "experiments" / "results" / "synthesis.json"
if f.exists():
    for r in json.loads(f.read_text())["rows"]:
        if r["design"] == "compact" and r["pipe"] == 0:
            area[r["mode"], r["w"]] = (r["lut"], r["ff"])
x = np.random.default_rng(1).integers(-128, 128, (20000, 8))
ref = reference.dct(x)
img = np.asarray(images.load("camera"))
print("constants   W   1-D SQNR   photograph: PSNR    SSIM      LUT    FF (Yosys, 7-series)")
last = {}
for mode in ("paper", "fine"):
    for w in (8, 10, 12, 14, 16):
        y = core8.dct8_approx(x, Config(w=w, mode=mode))
        sq = 10 * np.log10((ref ** 2).sum() / ((y - ref) ** 2).sum())
        rec = np.clip(np.round(dct2d.reconstruct(dct2d.image_coefficients(img, w, mode, 8), img.shape)), 0, 255)
        ps = dct2d.psnr(img, rec)
        lut, ff = area.get((mode, w), ("", ""))
        print(f"{mode:9s}  {w:2d}   {sq:6.2f} dB   {'lossless' if ps == float('inf') else f'{ps:.2f} dB':>15s}   {dct2d.ssim(img, rec):.5f}   {lut:>5}  {ff:>4}")
        if mode in last:
            d.check(f"{mode}: W = {w} is at least as accurate as W = {w - 2}", sq >= last[mode] - 0.05)
        last[mode] = sq
d.finish()
