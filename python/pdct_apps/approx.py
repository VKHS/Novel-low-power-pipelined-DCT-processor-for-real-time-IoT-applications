"""Eight-point transforms and transform-domain figures of merit.

``matrices`` returns orthonormalised 8 x 8 matrices T (X = T x):

    DCT               the exact DCT-II
    processor, paper  the flow graph with the constants of the paper, words of unlimited length
    processor, fine   the same with the fine constants
    HEVC              the 8-point core transform of ITU-T H.265 (integers 64, 89, 75, 50, 18, 83, 36)
    LO                Lengwehasatit and Ortega, IEEE Trans. CSVT 14(11), 2004 (level 1 approximation)
    RDCT              Cintra and Bayer, IEEE Signal Process. Lett. 18(10), 2011: round(2 C)
    MRDCT             Bayer and Cintra, Electron. Lett. 48(15), 2012
    BAS-2008          Bouguezel, Ahmad and Swamy, Electron. Lett. 44(21), 2008
    SDCT              Haweel, Signal Processing 81, 2001: sign(C)

``merit`` computes, for a first-order Markov source with correlation 0.95:

    epsilon   total error energy, pi ||C - T||_F^2
    mse       (1/8) trace((C - T) R (C - T)^T)
    cg        transform coding gain in dB (Katto and Yasuda, for matrices that are not orthogonal)
    eta       transform efficiency in per cent
    delta     deviation from diagonality of T T^T (0 for an orthogonal matrix)
"""
from __future__ import annotations

import math

import numpy as np

from pdct import flowgraph, rotator
from pdct.reference import dct_matrix


def _normalise(m) -> np.ndarray:
    m = np.asarray(m, dtype=float)
    return m / np.sqrt((m ** 2).sum(1, keepdims=True))


def processor_matrix(mode: str) -> np.ndarray:
    """What the flow graph computes with the realised constants and no rounding."""
    m = rotator.MODES[mode]
    return flowgraph.dct8_graph(np.eye(8), ss2=rotator.value(m.ss2), mode=m, exact_rot=False).T * math.sqrt(2)


def matrices() -> dict:
    c = dct_matrix(8)
    e = np.array([[64] * 8, [89, 75, 50, 18, -18, -50, -75, -89], [83, 36, -36, -83, -83, -36, 36, 83],
                  [75, -18, -89, -50, 50, 89, 18, -75], [64, -64, -64, 64, 64, -64, -64, 64],
                  [50, -89, 18, 75, -75, -18, 89, -50], [36, -83, 83, -36, -36, 83, -83, 36],
                  [18, -50, 75, -89, 89, -75, 50, -18]])
    lo = np.array([[1] * 8, [1, 1, 1, 0, 0, -1, -1, -1], [1, .5, -.5, -1, -1, -.5, .5, 1], [1, 0, -1, -1, 1, 1, 0, -1],
                   [1, -1, -1, 1, 1, -1, -1, 1], [1, -1, 0, 1, -1, 0, 1, -1], [.5, -1, 1, -.5, -.5, 1, -1, .5],
                   [0, -1, 1, -1, 1, -1, 1, 0]])
    mr = np.array([[1] * 8, [1, 0, 0, 0, 0, 0, 0, -1], [1, 0, 0, -1, -1, 0, 0, 1], [0, 0, -1, 0, 0, 1, 0, 0],
                   [1, -1, -1, 1, 1, -1, -1, 1], [0, -1, 0, 0, 0, 0, 1, 0], [0, -1, 1, 0, 0, 1, -1, 0],
                   [0, 0, 0, -1, 1, 0, 0, 0]])
    bas = np.array([[1] * 8, [1, 1, 0, 0, 0, 0, -1, -1], [1, .5, -.5, -1, -1, -.5, .5, 1], [0, 0, -1, 0, 0, 1, 0, 0],
                    [1, -1, -1, 1, 1, -1, -1, 1], [1, -1, 0, 0, 0, 0, 1, -1], [.5, -1, 1, -.5, -.5, 1, -1, .5],
                    [0, 0, 0, -1, 1, 0, 0, 0]])
    return {"DCT": c.copy(), "processor, paper": processor_matrix("paper"), "processor, fine": processor_matrix("fine"),
            "HEVC": _normalise(e), "LO": _normalise(lo), "RDCT": _normalise(np.round(2 * c)), "MRDCT": _normalise(mr),
            "BAS-2008": _normalise(bas), "SDCT": np.sign(c) / math.sqrt(8)}


def merit(t: np.ndarray, rho: float = 0.95) -> dict:
    c = dct_matrix(8)
    r = rho ** np.abs(np.subtract.outer(np.arange(8), np.arange(8)))
    d = c - t
    rx = t @ r @ t.T
    g = np.linalg.inv(t)
    a, b = np.diag(rx), (g ** 2).sum(0)
    tt = t @ t.T
    return {"epsilon": float(math.pi * (d ** 2).sum()), "mse": float(np.trace(d @ r @ d.T) / 8),
            "cg": float(-10 * np.mean(np.log10(a * b))), "eta": float(100 * np.abs(np.diag(rx)).sum() / np.abs(rx).sum()),
            "delta": float(1 - (np.diag(tt) ** 2).sum() / (tt ** 2).sum())}


def forward2(t: np.ndarray):
    """2-D forward transform T X T^T on blocks, for ``jpeg.forward``."""
    return lambda blocks: t @ np.asarray(blocks, dtype=float) @ t.T
