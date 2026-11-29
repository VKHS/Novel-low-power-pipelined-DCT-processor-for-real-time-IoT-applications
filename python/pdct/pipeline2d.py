"""Cycle-accurate model of the 8 x 8 2-D processor: row core -> transpose memory -> column core.

* Row core: ``Pipeline8`` with 8-bit samples (B_IN = 8); its outputs, row by row, are written
  into a 64-word memory.
* Transpose memory: one 64-word buffer, read and written at the same address in the same clock
  (the read returns the old word).  Block b is written in the order the row core delivers it;
  the address map alternates between i and its 3-bit halves swapped, so that the words of
  block b - 1 leave in column order while block b takes their places.  The read is registered
  (MR), as in a block RAM.
* Column core: ``Pipeline8`` with B_IN = 9 and the row outputs' F_IN; it starts with the first
  word of block 0 read in column order and from then on runs with the global enable.

The coefficients leave in column order: for v = 0..7, X(0, v) ... X(7, v) (u: vertical, v:
horizontal frequency).  LATENCY_2D enabled clocks after the first pixel the first coefficient
is out; one coefficient per enabled clock follows.
"""
from __future__ import annotations

from .dct2d import col_cfg, row_cfg
from .pipeline8 import LATENCY, Pipeline8

N = 8
LATENCY_2D = LATENCY + N * N + 1 + LATENCY      # 19 + 64 + 1 + 19 = 103


class Pipeline2D:
    def __init__(self, w: int = 12, mode: str = "paper"):
        self.row = Pipeline8(row_cfg(w, mode))
        self.col = Pipeline8(col_cfg(w, mode))
        self.mem = [0] * (N * N)
        self.i = 0                 # word index inside the block period
        self.p = 0                 # address map: 0 = identity, 1 = halves swapped
        self.mr = 0                # registered read
        self.started = False       # column core running

    def step(self, x: int, en: bool = True):
        valid = en and self.started and self.col.s.t >= LATENCY
        out = (self.col.s.OUT, valid)
        if not en:
            return out[0], False
        ry, rv = self.row.step(x, True)
        if self.started:
            self.col.step(self.mr, True)
        if rv:
            addr = self.i if self.p == 0 else ((self.i & 7) << 3) | (self.i >> 3)
            start = self.p == 1 and self.i == 0
            self.mr, self.mem[addr] = self.mem[addr], ry
            self.i = (self.i + 1) % (N * N)
            if self.i == 0:
                self.p ^= 1
            if start:
                self.started = True
        return out


def run_blocks(blocks, w: int = 12, mode: str = "paper", gaps=None):
    """Stream 8 x 8 blocks (row-major) through the model; returns coefficient blocks [u][v]."""
    pipe = Pipeline2D(w, mode)
    stream = [int(v) for b in blocks for row in b for v in row] + [0] * LATENCY_2D
    out, clk, i = [], 0, 0
    while i < len(stream):
        en = not (gaps and clk in gaps)
        y, valid = pipe.step(stream[i] if en else 0, en)
        if valid:
            out.append(y)
        if en:
            i += 1
        clk += 1
    res = []
    for b in range(len(blocks)):
        words = out[b * 64:(b + 1) * 64]
        res.append([[words[v * 8 + u] for v in range(8)] for u in range(8)])
    return res
