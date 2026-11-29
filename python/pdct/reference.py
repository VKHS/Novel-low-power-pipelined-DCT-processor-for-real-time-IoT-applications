"""Floating-point references: orthonormal DCT-II and its inverse, 1-D and 2-D, any length.

The paper defines the transform as (its Eq. 1-2)

    DCT(k) = C(k)/2 * sum_n x(n) cos((2n + 1) k pi / 16),   C(0) = 1/sqrt(2), C(k) = 1,

which is the orthonormal DCT-II for N = 8; for N = 16 the factor is sqrt(2/N) C(k).
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np


@lru_cache(maxsize=None)
def _matrix(n: int) -> np.ndarray:
    k = np.arange(n)[:, None]
    m = np.arange(n)[None, :]
    c = np.sqrt(2.0 / n) * np.cos((2 * m + 1) * k * np.pi / (2 * n))
    c[0, :] /= np.sqrt(2.0)
    c.setflags(write=False)
    return c


def dct_matrix(n: int = 8) -> np.ndarray:
    """Orthonormal DCT-II matrix ``C`` (``X = C @ x``)."""
    return _matrix(n)


def dct(x, n: int | None = None) -> np.ndarray:
    """Orthonormal DCT-II along the last axis."""
    x = np.asarray(x, dtype=float)
    return x @ _matrix(n or x.shape[-1]).T


def idct(X, n: int | None = None) -> np.ndarray:
    """Inverse of :func:`dct` (orthonormal DCT-III) along the last axis."""
    X = np.asarray(X, dtype=float)
    return X @ _matrix(n or X.shape[-1])


def dct2(block) -> np.ndarray:
    """Orthonormal 2-D DCT-II of one square block (or of a stack ``(..., n, n)``)."""
    b = np.asarray(block, dtype=float)
    c = _matrix(b.shape[-1])
    return c @ b @ c.T


def idct2(coef) -> np.ndarray:
    """Inverse of :func:`dct2`."""
    q = np.asarray(coef, dtype=float)
    c = _matrix(q.shape[-1])
    return c.T @ q @ c


def to_blocks(img: np.ndarray, n: int) -> np.ndarray:
    """Split an ``(H, W)`` image (H, W multiples of n) into ``(H/n, W/n, n, n)`` blocks."""
    h, w = img.shape
    return img.reshape(h // n, n, w // n, n).swapaxes(1, 2)


def from_blocks(blocks: np.ndarray) -> np.ndarray:
    """Inverse of :func:`to_blocks`."""
    by, bx, n, _ = blocks.shape
    return blocks.swapaxes(1, 2).reshape(by * n, bx * n)


def dct2_image(img: np.ndarray, n: int = 8) -> np.ndarray:
    """Blockwise orthonormal 2-D DCT of an image whose sides are multiples of ``n``."""
    return from_blocks(dct2(to_blocks(np.asarray(img, dtype=float), n)))


def idct2_image(coef: np.ndarray, n: int = 8) -> np.ndarray:
    """Inverse of :func:`dct2_image`."""
    return from_blocks(idct2(to_blocks(np.asarray(coef, dtype=float), n)))
