#!/usr/bin/env python3
"""Rate-distortion of a standard JPEG encoder that uses the processor as its DCT.

The 24 Kodak pictures (luma) are coded at ten quality factors.  Only the forward DCT changes:
double precision, the bit-accurate processor at several word lengths, and five published
multiplier-free transforms.  Every variant writes a standard file: same tables, same Huffman codes,
and the picture is decoded with the exact inverse DCT that a decoder uses.  The table gives the
Bjoentegaard differences against the double-precision DCT.

    python3 experiments/jpeg_rd.py            # -> results/jpeg_rd.json
    python3 experiments/jpeg_rd.py --quick    # two pictures, prints only
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from common import args, write
import datasets

QUALITY = (10, 20, 30, 40, 50, 60, 70, 80, 90, 95)
PROCESSOR = {"processor, paper, W = 8": (8, "paper"), "processor, paper, W = 10": (10, "paper"), "processor, paper, W = 12": (12, "paper"),
             "processor, paper, W = 16": (16, "paper"), "processor, fine, W = 12": (12, "fine"), "processor, fine, W = 14": (14, "fine"),
             "processor, fine, W = 16": (16, "fine")}
OTHERS = ("HEVC", "LO", "RDCT", "BAS-2008", "SDCT")


def one(item):
    from pdct import dct2d
    from pdct_apps import approx, jpeg
    name, img = item
    blocks = jpeg.plane_blocks(img)
    t = approx.matrices()
    fwd = {"double precision": None, **PROCESSOR, **{k: approx.forward2(t[k]) for k in OTHERS}}
    out = {}
    for label, f in fwd.items():
        c = jpeg.forward(blocks, f)
        pts = []
        for q in QUALITY:
            tab = jpeg.quant_table(q)
            z = jpeg.quantise(c, tab)
            rec = jpeg.decode_plane(z, tab, img.shape)
            pts.append((jpeg.bits(z) / img.size, dct2d.psnr(img, rec), dct2d.ssim(img, rec)))
        out[label] = pts
    return name, out


def main() -> int:
    a = args(__doc__)
    from pdct_apps import bdrate
    pics = datasets.kodak()
    if a.quick:
        pics = pics[:2]
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        res = list(ex.map(one, pics))
    rows = []
    for label in res[0][1]:
        p = np.array([r[1][label] for r in res])                      # picture, quality, (bpp, psnr, ssim)
        ref = np.array([r[1]["double precision"] for r in res])
        bd = [bdrate.bd_rate(x[:, 0], x[:, 1], y[:, 0], y[:, 1]) for x, y in zip(ref, p)]
        bdq = [bdrate.bd_quality(x[:, 0], x[:, 1], y[:, 0], y[:, 1]) for x, y in zip(ref, p)]
        ok = np.isfinite(bd)
        rows.append({"transform": label, "bpp": np.round(p[..., 0].mean(0), 5).tolist(), "psnr": np.round(p[..., 1].mean(0), 4).tolist(),
                     "ssim": np.round(p[..., 2].mean(0), 5).tolist(), "bd_rate_percent": round(float(np.mean(np.array(bd)[ok])), 3) if ok.any() else None,
                     "bd_rate_pictures": int(ok.sum()), "bd_psnr_db": round(float(np.mean(bdq)), 4)})
        r = rows[-1]
        print(f"{label:26s} BD-rate {r['bd_rate_percent'] if r['bd_rate_percent'] is not None else float('nan'):8.2f} % ({r['bd_rate_pictures']} pictures), "
              f"BD-PSNR {r['bd_psnr_db']:+.3f} dB; quality 75-90: {r['psnr'][7]:.2f} dB at {r['bpp'][7]:.3f} bpp", flush=True)
    write(a, "jpeg_rd", {"dataset": "Kodak, 24 pictures, luma", "pictures": len(pics), "quality": list(QUALITY), "rows": rows}, rtl_dependent=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
