#!/usr/bin/env python3
"""A heart-rate sensor that sends compressed data: the 1-D processor on an ECG.

Uses the MIT-BIH record of experiments/datasets.py if it has been fetched, otherwise a synthetic
ECG (sum of Gaussian waves with a varying heart rate and noise).

    python3 demo/06_heartbeat.py
"""
import contextlib
import io

import numpy as np

from demo_tools import Demo

from pdct_apps import sensor


def synthetic(seconds: int, fs: float) -> np.ndarray:
    rng = np.random.default_rng(3)
    t, x, beat = np.arange(int(seconds * fs)) / fs, np.zeros(int(seconds * fs)), 0.4
    while beat < seconds:
        for amp, mu, sig in ((60, -0.18, 0.025), (-60, -0.03, 0.010), (520, 0.0, 0.011), (-110, 0.03, 0.010), (140, 0.24, 0.045)):
            x += amp * np.exp(-0.5 * ((t - beat - mu) / sig) ** 2)
        beat += 0.8 + 0.06 * np.sin(beat) + 0.02 * rng.standard_normal()
    return np.round(x + 25 * np.sin(2 * np.pi * 0.3 * t) + 4 * rng.standard_normal(len(t))).astype(np.int64)


d = Demo(__doc__)
try:
    import datasets
    with contextlib.redirect_stdout(io.StringIO()):
        raw, fs = datasets.ecg()
    raw, name = raw[: int(60 * fs)], "MIT-BIH record 208, first minute"
except SystemExit:                                   # not fetched
    fs = 360.0
    raw, name = synthetic(60, fs), "Synthetic ECG, one minute (python3 experiments/datasets.py fetches a real record)"
x, _ = sensor.to_8bit(raw)
x = x[: len(x) // 8 * 8]
beats = sensor.r_peaks(x, fs)
print(f"{name}: {len(x):,} samples of 8 bits at {fs:.0f} Hz, {len(beats)} heartbeats\n")
print("DCT                 step   bit/sample   compression   error (PRDN)   beats found")
prev = {}
for label, p in (("double precision", None), ("processor, W = 12", (12, "paper"))):
    c = sensor.coefficients(x, p)
    for step in (4, 16):
        q, bps = sensor.code(c, step)
        y = sensor.reconstruct(q, step)
        found, missed, extra = sensor.match(beats, sensor.r_peaks(y, fs), fs)
        print(f"{label:18s}  {step:3d}   {bps:10.3f}   {8 / bps:8.2f} : 1   {sensor.prd(x, y):9.2f} %   {found} of {len(beats)}, {extra} extra")
        if p is None:
            prev[step] = (bps, sensor.prd(x, y))
        else:
            d.check(f"step {step}: rate at most 1 % above and error within 0.2 points of the double-precision DCT",
                    bps < 1.01 * prev[step][0] and abs(sensor.prd(x, y) - prev[step][1]) < 0.2)
            d.check(f"step {step}: at least 98 % of the heartbeats found", found >= 0.98 * len(beats) and extra <= 0.02 * len(beats) + 1)
n = 700
width, rows_ = 100, 14
seg, rec = x[:n], y[:n]
lo, hi = min(seg.min(), rec.min()), max(seg.max(), rec.max())
grid = [[" "] * width for _ in range(rows_)]
for ch, s in ((".", seg), ("o", rec)):
    for i in range(width):
        part = s[i * n // width: (i + 1) * n // width]
        v = part[np.argmax(np.abs(part - np.median(s)))]
        r = int((hi - v) / (hi - lo + 1e-9) * (rows_ - 1))
        grid[r][i] = "@" if grid[r][i] == "." and ch == "o" else ch
print(f"\nfirst {n / fs:.1f} s; . original   o reconstructed at step 16   @ both\n" + "\n".join("".join(r) for r in grid))
d.finish()
