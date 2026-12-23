"""One-dimensional sensor signals on the 8-point processor: framing, transform coding of a
stream, heartbeat detection."""
from __future__ import annotations

import numpy as np

from pdct import core8
from pdct.core8 import Config
from pdct.reference import dct, idct


def to_8bit(x: np.ndarray) -> tuple[np.ndarray, float]:
    """Signed 8-bit version of an integer signal: (samples, input units per LSB)."""
    x = np.asarray(x, dtype=float)
    lsb = max(1.0, np.ceil(np.abs(x).max() / 127.0 * 4) / 4)
    return np.clip(np.round(x / lsb), -128, 127).astype(np.int64), lsb


def coefficients(x8: np.ndarray, dct8=None) -> np.ndarray:
    """Orthonormal DCT of the 8-sample frames: double precision or the processor (W, mode)."""
    f = np.asarray(x8)[: len(x8) // 8 * 8].reshape(-1, 8)
    return dct(f) if dct8 is None else core8.dct8_approx(f, Config(w=dct8[0], mode=dct8[1]))


def code(c: np.ndarray, step: float) -> tuple[np.ndarray, float]:
    """Uniform quantiser with a dead zone and a simple entropy measure: (levels, bits per sample).

    The bit count is the first-order entropy of the levels per coefficient index plus one flag per
    frame that says how many leading coefficients follow (entropy of that number).
    """
    q = np.sign(c) * np.floor(np.abs(c) / step + 0.5)
    n = np.where(np.any(q != 0, axis=1), 8 - np.argmax(q[:, ::-1] != 0, axis=1), 0)

    def h(v):
        _, k = np.unique(v, return_counts=True)
        p = k / k.sum()
        return float(-(p * np.log2(p)).sum())
    total = h(n) * len(q)
    for i in range(8):
        v = q[n > i, i]
        if len(v):
            total += h(v) * len(v)
    return q, total / q.size


def prd(x: np.ndarray, y: np.ndarray) -> float:
    """Percentage root-mean-square difference, mean removed (PRDN)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    return float(100 * np.sqrt(((x - y) ** 2).sum() / ((x - x.mean()) ** 2).sum()))


def r_peaks(x: np.ndarray, fs: float) -> np.ndarray:
    """R peaks after Pan and Tompkins (band-pass, slope, energy in 150 ms, adaptive threshold)."""
    from scipy.signal import butter, filtfilt, find_peaks
    b, a = butter(2, [5 / (fs / 2), 15 / (fs / 2)], "band")
    y = filtfilt(b, a, np.asarray(x, float))
    e = np.convolve(np.gradient(y) ** 2, np.ones(int(0.15 * fs)) / int(0.15 * fs), "same")
    env = np.convolve(e, np.ones(int(2 * fs)) / int(2 * fs), "same")
    p, _ = find_peaks(e, distance=int(0.25 * fs), height=np.maximum(0.7 * env, 0.05 * np.percentile(e, 98)))
    r = int(0.08 * fs)
    return np.array([max(0, i - r) + int(np.argmax(np.abs(y[max(0, i - r): i + r]))) for i in p])


def match(ref: np.ndarray, det: np.ndarray, fs: float, tol: float = 0.15) -> tuple[int, int, int]:
    """(found, missed, extra) beats of ``det`` against ``ref`` within ``tol`` seconds (150 ms: the
    match window of ANSI/AAMI EC57)."""
    if len(det) == 0:
        return 0, len(ref), 0
    d = np.abs(ref[:, None] - det[None, :]).min(1) <= tol * fs
    e = np.abs(ref[:, None] - det[None, :]).min(0) <= tol * fs
    return int(d.sum()), int((~d).sum()), int((~e).sum())


def reconstruct(q: np.ndarray, step: float) -> np.ndarray:
    return idct(q * step).reshape(-1)
