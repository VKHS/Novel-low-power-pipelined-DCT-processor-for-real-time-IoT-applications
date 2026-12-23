#!/usr/bin/env python3
"""Writes standard colour JPEG files whose DCT is the processor, and reads them with libjpeg.

    python3 demo/03_jpeg_file.py
"""
import io

import numpy as np
from PIL import Image
from skimage import data

from demo_tools import Demo

from pdct import dct2d
from pdct_apps import jpeg

d = Demo(__doc__)
rgb = np.asarray(data.coffee())
print(f"coffee, {rgb.shape[1]} x {rgb.shape[0]}, 4:2:0\n")
print("quality   DCT                       bytes     PSNR")
for q in (50, 75, 90):
    b = io.BytesIO()
    Image.fromarray(rgb).save(b, "JPEG", quality=q, subsampling="4:2:0")
    lib = (len(b.getvalue()), dct2d.psnr(rgb, np.asarray(Image.open(b))))
    print(f"{q:5d}     libjpeg-turbo         {lib[0]:9,}   {lib[1]:6.2f} dB")
    for name, dct in (("processor, W = 12", (12, "paper")), ("processor, W = 16 fine", (16, "fine"))):
        f = jpeg.encode(rgb, q, dct)
        path = d.out / f"coffee_q{q}_w{dct[0]}.jpg"
        path.write_bytes(f)
        im = Image.open(path)
        im.load()
        ps = dct2d.psnr(rgb, np.asarray(im))
        print(f"{'':10s}{name:22s}{len(f):9,}   {ps:6.2f} dB")
        d.check(f"quality {q}, {name}: read by libjpeg, within 0.25 dB and 3 % of its own file",
                im.size == rgb.shape[1::-1] and abs(ps - lib[1]) < 0.25 and abs(len(f) / lib[0] - 1) < 0.03)
d.wrote(path)
d.finish()
