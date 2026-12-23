#!/usr/bin/env python3
"""A heart-rate sensor: five minutes of ECG through the 1-D processor.

Record 208 of the MIT-BIH Arrhythmia Database (360 Hz), reduced to 8 bits, goes through the
8-point processor in frames of eight samples.  The coefficients are quantised with a uniform step
and entropy-coded (first-order entropy), once from the processor and once from the double-precision
DCT.  Reported are the bits per sample, the reconstruction error (PRDN) and the heartbeats that a
Pan-Tompkins detector finds in the reconstructed signal compared with the original (match window
150 ms, as in ANSI/AAMI EC57).

    python3 experiments/ecg.py            # -> results/ecg.json
"""
from __future__ import annotations

import sys

from common import args, write
import datasets

STEPS = (1, 2, 4, 8, 12, 16, 24, 32)
PROCESSORS = (("double precision", None), ("paper, W = 8", (8, "paper")), ("paper, W = 10", (10, "paper")),
              ("paper, W = 12", (12, "paper")), ("fine, W = 12", (12, "fine")))


def main() -> int:
    a = args(__doc__)
    from pdct_apps import sensor
    raw, fs = datasets.ecg()
    if a.quick:
        raw = raw[: int(30 * fs)]
    x, lsb = sensor.to_8bit(raw)
    x = x[: len(x) // 8 * 8]
    beats = sensor.r_peaks(x, fs)
    print(f"{len(x):,} samples, {len(x) / fs / 60:.1f} min, {len(beats)} beats, 1 LSB = {lsb} converter steps")
    rows = []
    for name, p in PROCESSORS:
        c = sensor.coefficients(x, p)
        for step in STEPS:
            q, bps = sensor.code(c, step)
            y = sensor.reconstruct(q, step)
            found, missed, extra = sensor.match(beats, sensor.r_peaks(y, fs), fs)
            rows.append({"dct": name, "step": step, "bits_per_sample": round(bps, 4), "compression": round(8 / bps, 2),
                         "prdn_percent": round(sensor.prd(x, y), 3), "beats_found": found, "beats_missed": missed, "beats_extra": extra})
            if step in (4, 16):
                r = rows[-1]
                print(f"{name:17s} step {step:2d}: {r['bits_per_sample']:.3f} bit/sample ({r['compression']:5.2f} : 1), PRDN {r['prdn_percent']:6.2f} %, "
                      f"beats {found} found, {missed} missed, {extra} extra")
    write(a, "ecg", {"dataset": "MIT-BIH record 208, 5 min, 360 Hz, 8 bits", "samples": int(len(x)), "beats": int(len(beats)),
                     "lsb": lsb, "rows": rows}, rtl_dependent=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
