"""2-D processors: row core -> transpose buffer -> column core (8 x 8 and 16 x 16 blocks).

Both passes use the same 1-D processor.  The row pass takes 8-bit samples (pixel - 128,
B_IN = 8) and returns words with F_r = W - 9 fraction bits in [-256, 256); the column pass takes
those words as nine-bit integers with F_r fraction bits (B_IN = 9), so its internal format has
F_c = W - 10 fraction bits and the row outputs enter it with one von Neumann rounding step.

Scaling of the result: 8-point passes return DCT / sqrt2, 16-point passes DCT / 2, so the 2-D
coefficients are the orthonormal 2-D DCT divided by 2 (8 x 8) or by 4 (16 x 16), with F_c
fraction bits.  ``coef_scale`` returns the factor that maps them back.

Images whose sides are not multiples of the block size are padded by repeating the last row and
column (what a camera interface does with partial blocks) and cropped after the inverse DCT.
"""
from __future__ import annotations

import numpy as np

from . import core8, core16
from .core8 import Config
from .reference import dct2, from_blocks, idct2, to_blocks

CORES = {8: core8.dct8_fixed, 16: core16.dct16_fixed}
PASS_GAIN = {8: np.sqrt(0.5), 16: 0.5}          # hardware output / orthonormal DCT, per pass


def row_cfg(w: int, mode: str) -> Config:
    return Config(w=w, mode=mode, b_in=8, f_in=0)


def col_cfg(w: int, mode: str) -> Config:
    r = row_cfg(w, mode)
    return Config(w=w, mode=mode, b_in=9, f_in=r.F)


def coef_scale(n: int, w: int) -> float:
    """Factor from the 2-D processor's integer output to the orthonormal 2-D DCT."""
    return 1.0 / (PASS_GAIN[n] ** 2) / 2.0 ** col_cfg(w, "paper").F


def dct2d_fixed(blocks, w: int = 12, mode: str = "paper", n: int = 8) -> np.ndarray:
    """2-D processor on a stack of ``n x n`` blocks of signed 8-bit samples (..., n, n).

    Row pass: each row of the block (the order in which a raster camera delivers them);
    column pass: each column of the row results (read from the transpose buffer).
    """
    b = np.asarray(blocks, dtype=np.int64)
    core = CORES[n]
    rows = core(b, row_cfg(w, mode))                          # (..., n rows, n coefficients)
    cols = core(np.swapaxes(rows, -1, -2), col_cfg(w, mode))  # transpose buffer
    return np.swapaxes(cols, -1, -2)                          # [u (vertical), v (horizontal)]


def dct2d_approx(blocks, w: int = 12, mode: str = "paper", n: int = 8) -> np.ndarray:
    """2-D processor output scaled to the orthonormal 2-D DCT."""
    return dct2d_fixed(blocks, w, mode, n).astype(float) * coef_scale(n, w)


def pad_to(img: np.ndarray, n: int) -> np.ndarray:
    h, w = img.shape
    return np.pad(img, ((0, (-h) % n), (0, (-w) % n)), mode="edge")


def image_coefficients(img: np.ndarray, w: int | None = 12, mode: str = "paper", n: int = 8) -> np.ndarray:
    """Blockwise 2-D DCT of an 8-bit grey image: the processor (``w`` given) or double precision
    (``w`` is None).  Returns orthonormal coefficients of the padded image, as blocks."""
    p = pad_to(np.asarray(img, dtype=np.int64), n) - 128
    blocks = to_blocks(p, n)
    if w is None:
        return dct2(blocks.astype(float))
    return dct2d_approx(blocks, w, mode, n)


def reconstruct(coef_blocks: np.ndarray, shape) -> np.ndarray:
    """Double-precision inverse DCT of coefficient blocks, +128, cropped to ``shape``."""
    img = from_blocks(idct2(coef_blocks)) + 128.0
    return img[: shape[0], : shape[1]]


def zigzag(n: int) -> np.ndarray:
    """Zig-zag scan order of an n x n block as an (n*n, 2) array of (row, column)."""
    idx = [(r, c) for r in range(n) for c in range(n)]
    idx.sort(key=lambda rc: (rc[0] + rc[1], rc[1] if (rc[0] + rc[1]) % 2 == 0 else rc[0]))
    return np.array(idx)


def zonal_mask(n: int, keep: int) -> np.ndarray:
    """Keep the first ``keep`` coefficients of the zig-zag scan (``n*n : keep`` compression)."""
    m = np.zeros((n, n), dtype=bool)
    zz = zigzag(n)[:keep]
    m[zz[:, 0], zz[:, 1]] = True
    return m


def psnr(a, b, peak: float = 255.0) -> float:
    """PSNR in dB (``inf`` when the images are equal)."""
    mse = float(np.mean((np.asarray(a, float) - np.asarray(b, float)) ** 2))
    return float("inf") if mse == 0 else float(10 * np.log10(peak ** 2 / mse))


def ssim(a, b) -> float:
    from skimage.metrics import structural_similarity
    return float(structural_similarity(np.asarray(a, float), np.asarray(b, float), data_range=255.0))
