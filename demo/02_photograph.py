#!/usr/bin/env python3
"""A photograph through the 8 x 8 processor and back.

Writes the original, the reconstruction from the processor's coefficients and the error,
magnified 32 times, side by side.

    python3 demo/02_photograph.py
"""
import numpy as np
from PIL import Image

from demo_tools import Demo

from pdct import dct2d, images

d = Demo(__doc__)
img = np.asarray(images.load("chelsea"))
strip = [img]
for w in (10, 12):
    rec = np.clip(np.round(dct2d.reconstruct(dct2d.image_coefficients(img, w, "paper", 8), img.shape)), 0, 255).astype(np.uint8)
    err = rec.astype(int) - img
    ps, ss = dct2d.psnr(img, rec), dct2d.ssim(img, rec)
    print(f"W = {w}: PSNR {ps:.2f} dB, SSIM {ss:.5f}, largest pixel error {np.abs(err).max()}")
    d.check(f"W = {w}: PSNR above {40 if w == 10 else 50} dB", ps > (40 if w == 10 else 50))
strip += [rec, np.clip(128 + 32 * err, 0, 255).astype(np.uint8)]
gap = np.full((img.shape[0], 8), 255, np.uint8)
path = d.out / "photograph.png"
Image.fromarray(np.hstack([strip[0], gap, strip[1], gap, strip[2]])).save(path)
d.wrote(path)
d.finish()
