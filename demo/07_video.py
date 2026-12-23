#!/usr/bin/env python3
"""A short video, coded frame by frame with the processor (Motion JPEG).

A 320 x 240 window moves over a photograph for 24 frames.  Every frame is a standard JPEG picture
whose DCT is the 12-bit processor.  Writes the Motion-JPEG stream and an animated GIF of the
decoded frames, and prints how many frames per second the measured clocks allow.

    python3 demo/07_video.py
"""
import io
import json

import numpy as np
from PIL import Image

from demo_tools import ROOT, Demo

from pdct import dct2d, images
from pdct_apps import jpeg

d = Demo(__doc__)
src = np.asarray(images.load("retina"))
H, W, N = 240, 320, 24
frames, files, psnr = [], [], []
for i in range(N):
    a = 2 * np.pi * i / N
    r, c = int(src.shape[0] / 2 - H / 2 + 220 * np.sin(a)), int(src.shape[1] / 2 - W / 2 + 260 * np.cos(a))
    f = src[r:r + H, c:c + W]
    j = jpeg.encode(f, 80, (12, "paper"))
    back = np.asarray(Image.open(io.BytesIO(j)))
    files.append(j)
    frames.append(back)
    psnr.append(dct2d.psnr(f, back))
path = d.out / "pan.mjpeg"
path.write_bytes(b"".join(files))
d.wrote(path)
gif = d.out / "pan.gif"
Image.fromarray(frames[0]).save(gif, save_all=True, append_images=[Image.fromarray(f) for f in frames[1:]], duration=60, loop=0)
d.wrote(gif)
size = sum(map(len, files))
print(f"{N} frames, {W} x {H}: {8 * size / (N * W * H):.3f} bit/pixel, PSNR {min(psnr):.2f} ... {max(psnr):.2f} dB")
f = ROOT / "experiments" / "results" / "place_route.json"
if f.exists():
    rows = [r for r in json.loads(f.read_text())["rows"] if r["design"] == "2-D compact"]
    for r in rows:
        print(f"\n8 x 8 processor, W = {r['w']}, placed and routed on {r['device']}: {r['mhz_median']} MHz, one pixel per clock")
        for name, px in (("QVGA", 320 * 240), ("VGA", 640 * 480), ("720p", 1280 * 720), ("1080p", 1920 * 1088), ("2160p", 3840 * 2160)):
            print(f"  {name:6s} {r['mhz_median'] * 1e6 / px:9.1f} frames per second")
d.check("every frame decodes with more than 34 dB", min(psnr) > 34)
d.check("the stream is a sequence of complete JPEG pictures", path.read_bytes().count(b"\xFF\xD8\xFF") == N)
d.finish()
