"""Test photographs at several sizes.

Native-size set (grey, 8 bits; colour photographs converted with the ITU-R BT.601 luma
weights, as a JPEG or video encoder does before the DCT), all from the scikit-image sample data:

    camera, cell, coffee, chelsea, rocket, motorcycle (left view of stereo_motorcycle), clock,
    hubble_deep_field, retina, immunohistochemistry, coins, page

Resolution ladder: QCIF 176 x 144, CIF 352 x 288, VGA 640 x 480, 720p 1280 x 720 and
1080p 1920 x 1080 versions of three photographs, made by a centre crop to the aspect ratio
and Lanczos resampling (Pillow).  ``ladder()`` records the scale factor of every version; a
factor above 1 means the version is interpolated from fewer source pixels.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

NATIVE = ("camera", "cell", "coffee", "chelsea", "rocket", "motorcycle", "clock",
          "hubble_deep_field", "retina", "immunohistochemistry", "coins", "page")
LADDER_SOURCES = ("retina", "hubble_deep_field", "motorcycle")
SIZES = {"QCIF": (144, 176), "CIF": (288, 352), "VGA": (480, 640), "720p": (720, 1280), "1080p": (1080, 1920)}


def luma(rgb: np.ndarray) -> np.ndarray:
    """ITU-R BT.601 luma of an 8-bit RGB image, rounded to 8 bits."""
    rgb = np.asarray(rgb, dtype=float)[..., :3]
    y = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    return np.clip(np.round(y), 0, 255).astype(np.uint8)


@lru_cache(maxsize=None)
def load(name: str) -> np.ndarray:
    """8-bit grey version of a test photograph (read-only array)."""
    from skimage import data
    img = data.stereo_motorcycle()[0] if name == "motorcycle" else getattr(data, name)()
    img = np.asarray(img)
    if img.dtype != np.uint8:
        img = np.clip(np.round(img * 255 if img.max() <= 1.0 else img), 0, 255).astype(np.uint8)
    out = luma(img) if img.ndim == 3 else img
    out.setflags(write=False)
    return out


def resample(img: np.ndarray, size: tuple[int, int]) -> tuple[np.ndarray, float]:
    """Centre crop to the aspect ratio of ``size`` (rows, cols), then Lanczos resampling.
    Returns the image and the scale factor (output pixels per source pixel, linear)."""
    from PIL import Image
    h, w = img.shape
    th, tw = size
    if w * th > h * tw:                       # source wider than target: crop columns
        cw, ch = round(h * tw / th), h
    else:
        cw, ch = w, round(w * th / tw)
    r0, c0 = (h - ch) // 2, (w - cw) // 2
    crop = img[r0:r0 + ch, c0:c0 + cw]
    out = Image.fromarray(np.ascontiguousarray(crop)).resize((tw, th), Image.LANCZOS)
    return np.asarray(out, dtype=np.uint8), tw / cw


def ladder() -> list[dict]:
    """Every (source, size) version of the resolution ladder."""
    out = []
    for src in LADDER_SOURCES:
        base = load(src)
        for label, size in SIZES.items():
            img, scale = resample(base, size)
            out.append({"source": src, "size": label, "shape": img.shape, "scale": scale, "image": img})
    return out
