#!/usr/bin/env python3
"""Public test data of the experiments.  Nothing of it is stored in this repository.

    python3 experiments/datasets.py            # fetches everything into data/ (about 80 MB)

    bsds500   Berkeley Segmentation Data Set 500 (non-commercial research use); its 100 "val"
              pictures are the BSD-100 set of the paper      github.com/BIDS/BSDS500
    kodak     24 pictures, 768 x 512, lossless               github.com/MohamedBakrAli/Kodak-Lossless-...
    ecg       five minutes of record 208 of the MIT-BIH Arrhythmia Database, lead MLII, 360 Hz,
              11 bits (the data file of scipy.datasets.electrocardiogram)   github.com/scipy/dataset-ecg

The folder can be moved with the variable PDCT_DATA.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("PDCT_DATA", ROOT / "data"))
SOURCES = {
    "bsds500": ("https://github.com/BIDS/BSDS500.git", ["BSDS500/data/images/val"]),
    "kodak": ("https://github.com/MohamedBakrAli/Kodak-Lossless-True-Color-Image-Suite.git", []),
    "dataset-ecg": ("https://github.com/scipy/dataset-ecg.git", []),
}


def fetch(name: str) -> None:
    url, sparse = SOURCES[name]
    dst = DATA / name
    if dst.exists():
        return
    DATA.mkdir(parents=True, exist_ok=True)
    cmd = ["git", "clone", "-q", "--depth", "1"] + (["--filter=blob:none", "--sparse"] if sparse else [])
    subprocess.run(cmd + [url, str(dst)], check=True)
    if sparse:
        subprocess.run(["git", "-C", str(dst), "sparse-checkout", "set", *sparse], check=True)


def _need(paths, name: str):
    paths = sorted(paths)
    if not paths:
        print(f"skipped: {name} is not in {DATA} (python3 experiments/datasets.py fetches it)")
        sys.exit(77)
    return paths


def bsd100() -> list[tuple[str, np.ndarray]]:
    """The 100 pictures as 8-bit luma (BT.601), 481 x 321 or 321 x 481."""
    from PIL import Image
    from pdct.images import luma
    files = _need((DATA / "bsds500").glob("BSDS500/data/images/val/*.jpg"), "BSDS500")
    return [(p.stem, luma(np.asarray(Image.open(p).convert("RGB")))) for p in files]


def kodak(colour: bool = False) -> list[tuple[str, np.ndarray]]:
    from PIL import Image
    from pdct.images import luma
    files = _need((DATA / "kodak").rglob("*.png"), "Kodak")
    out = [(p.stem, np.asarray(Image.open(p).convert("RGB"))) for p in files]
    return out if colour else [(n, luma(i)) for n, i in out]


def ecg() -> tuple[np.ndarray, float]:
    """(samples as signed integers around the 1,024 offset of the converter, sampling rate in Hz)."""
    f = _need((DATA / "dataset-ecg").glob("ecg.dat"), "the ECG record")[0]
    with np.load(f) as z:
        return z["ecg"].astype(np.int64) - 1024, 360.0


if __name__ == "__main__":
    for n in SOURCES:
        fetch(n)
        print(f"{n}: {DATA / n}")
