#!/usr/bin/env python3
"""Whole photographs through the 2-D RTL, one pixel per clock.

Every photograph of the test set (150 x 150 to 1411 x 1411 pixels) and a 1080p frame go block by
block through ``pdct8_2d`` (Verilator).  Each coefficient is compared with the bit-accurate
model, and the picture is reconstructed from the words that the RTL returned.

    python3 experiments/rtl_photos.py            # -> results/rtl_photos.json
    python3 experiments/rtl_photos.py --quick
"""
from __future__ import annotations

import sys

import numpy as np

from common import BUILD, ROOT, args, run, verilate, write


def through_rtl(img: np.ndarray, w: int, mode: int, arch: int = 1, pipe: int = 0):
    """(integer coefficient blocks [by, bx, u, v], clocks, first output clock) of a grey picture."""
    from pdct.dct2d import pad_to
    from pdct.reference import to_blocks
    exe = verilate("pdct8_2d", [], "photo_2d.cpp", {"W": w, "MODE": mode, "ARCH": arch, "PIPE": pipe})
    blocks = to_blocks(pad_to(np.asarray(img, dtype=np.int64), 8) - 128, 8)
    BUILD.mkdir(parents=True, exist_ok=True)
    fin, fout = BUILD / "photo_in.bin", BUILD / "photo_out.bin"
    blocks.astype(np.int8).tofile(fin)
    r = run([exe, w, fin, fout, 103 + 2 * pipe])
    clocks, first, n, _ = (int(v) for v in r.stdout.split())
    c = np.fromfile(fout, dtype=np.int32).reshape(*blocks.shape[:2], 8, 8)
    return np.swapaxes(c, -1, -2).astype(np.int64), clocks, first


def main() -> int:
    a = args(__doc__)
    from pdct import dct2d, images
    from pdct.reference import to_blocks
    pics = [(n, np.asarray(images.load(n))) for n in (("cell", "clock") if a.quick else images.NATIVE)]
    if not a.quick:
        pics.append(("retina 1080p", images.resample(images.load("retina"), images.SIZES["1080p"])[0]))
    rows, failed = [], 0
    for w, mode, pipe in ([(12, 0, 0)] if a.quick else [(10, 0, 0), (12, 0, 4), (16, 1, 0)]):
        name = ("paper", "fine")[mode]
        for label, img in pics:
            c, clocks, first = through_rtl(img, w, mode, pipe=pipe)
            model = dct2d.dct2d_fixed(to_blocks(dct2d.pad_to(img.astype(np.int64), 8) - 128, 8), w, name, 8)
            wrong = int((c != model).sum())
            rec = np.clip(np.round(dct2d.reconstruct(c * dct2d.coef_scale(8, w), img.shape)), 0, 255)
            ps = dct2d.psnr(img, rec)
            rows.append({"image": label, "shape": list(img.shape), "w": w, "mode": name, "pipe": pipe,
                         "coefficients": int(c.size), "wrong": wrong, "clocks": clocks, "first_output_clock": first,
                         "psnr": None if ps == float("inf") else round(ps, 3), "ssim": round(dct2d.ssim(img, rec), 6)})
            failed += wrong != 0 or first != 103 + 2 * pipe
            print(f"{label:22s} {img.shape[1]:4d} x {img.shape[0]:4d}  W={w:2d} {name:5s} PIPE={pipe}: {c.size:>9,} coefficients, "
                  f"{wrong} wrong, PSNR {ps:6.2f} dB, SSIM {rows[-1]['ssim']:.5f}", flush=True)
    write(a, "rtl_photos", {"rows": rows, "total_coefficients": sum(r["coefficients"] for r in rows),
                            "total_wrong": sum(r["wrong"] for r in rows)})
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
