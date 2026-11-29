"""Bit-accurate functional model of the pipelined 8-point DCT processor.

Number format: every word between the stages is W bits wide, two's complement, with

    F = W - B_IN - 1

fraction bits, i.e. the value range [-2^(B_IN), 2^(B_IN)).  For 8-bit samples (B_IN = 8) the
range is [-256, 256): stage-1 sums need nine integer bits, the safe-scaling (SS) units before
stages 2 and 3 halve every word, and the rotations keep the magnitude, so no node can leave the
range (``analysis.overflow_scan`` checks every node on corner and random inputs).  For W < B_IN + 1
the input is rounded to the word on entry.

The outputs are the orthonormal DCT divided by sqrt(2), with F fraction bits.

Rounding: the SS units use von Neumann rounding (the discarded bits are OR-ed into the LSB: no
adder, unbiased, cannot overflow); the stage-3 sqrt(2)/2 product is exact and then rounded the
same way; each rotation output is rounded once, half to even (``rotator.rsd``).

``dct8_fixed`` works on one frame or on a whole array of frames (NumPy int64), so the same code
computes the golden vectors, the word-length sweeps and the image experiments.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .fixedpoint import rno
from .rotator import MODES, Mode, gauss, rsd, rsu, ss2_apply

N = 8


@dataclass(frozen=True)
class Config:
    w: int = 12              # word length W
    mode: str = "paper"      # constant set: "paper" or "fine"
    b_in: int = 8            # integer bits of the input samples (signed)
    f_in: int = 0            # fraction bits carried by the input words

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(f"unknown mode {self.mode!r}")
        if not 6 <= self.w <= 24:
            raise ValueError("word length outside 6..24")

    @property
    def F(self) -> int:
        """Fraction bits of every internal word."""
        return self.w - self.b_in - 1

    @property
    def M(self) -> Mode:
        return MODES[self.mode]

    @property
    def align(self) -> int:
        """Left shift (negative: rounding right shift) that brings an input word to F bits."""
        return self.F - self.f_in

    @property
    def in_bits(self) -> int:
        return self.b_in + self.f_in


def align_input(x, cfg: Config):
    """Input word -> internal word (exact left shift or von Neumann rounding)."""
    x = np.asarray(x, dtype=np.int64) if not isinstance(x, int) else x
    return x << cfg.align if cfg.align >= 0 else rno(x, -cfg.align)


def stage1(v):
    """Butterflies on (x0, x7), (x1, x2), (x3, x4), (x5, x6) of the in-order stream."""
    return [v[0] + v[7], v[1] + v[2], v[1] - v[2], v[3] + v[4],
            v[3] - v[4], v[5] + v[6], v[5] - v[6], v[0] - v[7]]


def stage2(p):
    """Safe scaling /2 (von Neumann), then (x'1, x'5), (x'2, x'6), (x'3, x'0); x'4, x'7 pass."""
    q = [rno(z, 1) for z in p]
    return [q[3] + q[0], q[1] + q[5], q[2] + q[6], q[3] - q[0],
            q[4], q[1] - q[5], q[2] - q[6], q[7]]


def stage3(s, mode: Mode):
    """Safe scaling /2, x''4 and x''7 times sqrt(2)/2; then (x''1, x''0), (x''2, x''4), (x''5, x''7)."""
    r = [rno(z, 1) for z in s]
    r[4] = ss2_apply(s[4], mode)
    r[7] = ss2_apply(s[7], mode)
    return [r[1] + r[0], r[0] - r[1], r[2] + r[4], r[3],
            r[4] - r[2], r[5] + r[7], r[6], r[7] - r[5]]


def stage4(t, mode: Mode, trace: dict | None = None):
    """Unified rotation unit: COR.1, COR.2, COR.3; x'''0 and x'''1 bypass the unit."""
    X = [None] * N
    X[0], X[4] = t[0], t[1]
    for k, rot in mode.rotations.items():
        p, q = t[rot.inputs[0]], t[rot.inputs[1]]
        P, Q = rsu(p, rot, mode), rsu(q, rot, mode)
        R, I = gauss(P, Q, rot)
        X[rot.outputs[0]], X[rot.outputs[1]] = rsd(R, I, rot, mode)
        if trace is not None:
            trace[f"COR.{k}"] = {"rsu": (P, Q), "rot": (R, I)}
    return X


def dct8_fixed(x, cfg: Config = Config(), trace: dict | None = None):
    """8-point DCT of the processor: ``x`` int array (..., 8) of input words -> (..., 8) outputs.

    If ``trace`` is a dict it receives the node values of every stage (for range checks).
    """
    x = np.asarray(x, dtype=np.int64)
    if x.shape[-1] != N:
        raise ValueError("last axis must have 8 samples")
    v = [align_input(x[..., i], cfg) for i in range(N)]
    p = stage1(v)
    s = stage2(p)
    t = stage3(s, cfg.M)
    X = stage4(t, cfg.M, trace)
    if trace is not None:
        trace.update({"in": v, "s1": p, "s2": s, "s3": t, "out": X})
    return np.stack([np.asarray(c, dtype=np.int64) for c in X], axis=-1)


def dct8_approx(x, cfg: Config = Config()) -> np.ndarray:
    """Processor output scaled back to the orthonormal DCT (floating point)."""
    return dct8_fixed(x, cfg).astype(float) * np.sqrt(2.0) / 2.0 ** cfg.F
