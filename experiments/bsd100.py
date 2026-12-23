#!/usr/bin/env python3
"""Tables 6 and 7 of the paper on its own data set: BSD-100, no compression.

Each of the 100 pictures goes through the 8 x 8 (Table 6) and the 16 x 16 (Table 7) processor at
the word lengths of the paper and back through a double-precision inverse DCT; the table gives
the average SSIM and PSNR over the set for both constant sets.

    python3 experiments/bsd100.py            # -> results/bsd100.json
    python3 experiments/bsd100.py --quick    # five pictures, prints only
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from common import args, write
import datasets

WS = (8, 10, 12, 14, 16)


def one(item):
    from pdct import dct2d
    name, img = item
    out = []
    for n in (8, 16):
        for mode in ("paper", "fine"):
            for w in WS:
                rec = np.clip(np.round(dct2d.reconstruct(dct2d.image_coefficients(img, w, mode, n), img.shape)), 0, 255)
                mse = float(np.mean((rec - img.astype(float)) ** 2))
                out.append((n, mode, w, dct2d.ssim(img, rec), mse))
    return name, out


def main() -> int:
    a = args(__doc__)
    from pdct.analysis import PAPER
    pics = datasets.bsd100()
    if a.quick:
        pics = pics[:5]
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        res = list(ex.map(one, pics, chunksize=2))
    rows = []
    for i, (n, mode, w, _, _) in enumerate(res[0][1]):
        s = np.array([r[1][i][3] for r in res])
        m = np.array([r[1][i][4] for r in res])
        psnr = 10 * np.log10(255 ** 2 / np.maximum(m, 1e-12))
        finite = m > 0
        rows.append({"n": n, "mode": mode, "w": w, "pictures": len(s), "ssim_mean": round(float(s.mean()), 5),
                     "ssim_min": round(float(s.min()), 5), "psnr_mean": round(float(psnr[finite].mean()), 3) if finite.any() else None,
                     "psnr_of_mean_mse": round(float(10 * np.log10(255 ** 2 / m.mean())), 3) if m.any() else None,
                     "lossless_pictures": int((~finite).sum())})
        t = PAPER["table6" if n == 8 else "table7"]["Proposed"][WS.index(w)]
        rows[-1]["paper_ssim"] = t
        print(f"{n:2d} x {n:2d} {mode:5s} W={w:2d}: SSIM {rows[-1]['ssim_mean']:.4f} (lowest {rows[-1]['ssim_min']:.4f}), "
              f"PSNR {rows[-1]['psnr_of_mean_mse']} dB; paper {t}", flush=True)
    write(a, "bsd100", {"dataset": "BSDS500 val = BSD-100", "pictures": len(pics), "rows": rows}, rtl_dependent=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
