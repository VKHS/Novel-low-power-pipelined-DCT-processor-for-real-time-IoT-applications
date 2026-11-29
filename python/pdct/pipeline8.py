"""Cycle-accurate model of the pipelined 8-point processor (Fig. 5), register for register.

Interface: one input word per enabled clock, frames back to back, in natural order
x0 x1 ... x7; one output word per enabled clock, in natural order X0 X1 ... X7.  All registers,
including the stage controllers, advance only when ``en`` is 1 (a global clock enable), so the
input may pause at any point; after the last frame, LATENCY more enabled clocks (any input)
flush the outputs.  The first output word (X0 of frame 0) appears LATENCY enabled clocks after
x0 of frame 0, and every frame keeps the same latency.

Stage controllers (3-bit counters): stage s works on the phase ph_s = (t - OFFSET[s]) mod 8 of
the enabled-cycle count t.  The register plan below is the one drawn in figures/architecture.png:

stage 1  L7: 7-register line (top line of Fig. 5: x0 waits seven clocks for x7)
         R1: bottom line (x1, x3, x5 wait one clock; then the differences)    R2: x0 + x7
stage 2  SS /2 on the input; F4: 4-register feedback line (pairs four apart)
stage 3  SS /2 (x''4, x''7: sqrt(2)/2) on the input; L2: 2-register line; Q1, Q2 hold registers
stage 4  DL: 9-register input line (taps 1, 4, 7, 9); PA (after RSU), PB (after rotation),
         PC (after RSD and rounding) of the shared rotation unit; RE: 2-register line and
         IM: 6-register line that put the rotation outputs into output order.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .core8 import Config, align_input
from .fixedpoint import rno
from .rotator import gauss, rsd, rsu, ss2_apply

P = 8                      # frame length = period of every controller
OFFSET = {1: 0, 2: 3, 3: 8, 4: 11}
LATENCY = 19               # enabled clocks from x0 at the input to X0 at the output

# stage-1 output register: source per phase (R2: x0+x7, R1: line, S: butterfly sum)
S1_OUT = ("R2", "R1", "S", "R1", "S", "R1", "S", "R1")
# stage-3 output register: source per phase
S3_OUT = ("Q2", "Q1", "S", "S", "Q1", "Z", "Z", "S")
# stage-4 rotation starts: phase -> COR.k, imaginary input tap of the DL line
S4_START = {4: (2, 0), 5: (1, 3), 7: (3, 0)}
# stage-4 output register: source per phase
S4_OUT = ("PCre", "RE1", "PCre", "DL8", "PCim", "IM5", "IM5", "DL6")


@dataclass
class State:
    L7: list = field(default_factory=lambda: [0] * 7)
    R1: int = 0
    R2: int = 0
    O1: int = 0
    F4: list = field(default_factory=lambda: [0] * 4)
    O2: int = 0
    L2: list = field(default_factory=lambda: [0] * 2)
    Q1: int = 0
    Q2: int = 0
    O3: int = 0
    DL: list = field(default_factory=lambda: [0] * 9)
    PA: tuple = (0, 0)
    kA: int = 1
    PB: tuple = (0, 0)
    kB: int = 1
    PC: tuple = (0, 0)
    RE: list = field(default_factory=lambda: [0] * 2)
    IM: list = field(default_factory=lambda: [0] * 6)
    OUT: int = 0
    t: int = 0             # enabled clocks since reset (saturates at LATENCY for the valid flag)


class Pipeline8:
    """Register-level model.  ``step(x, en)`` returns the output port (value, valid) of the cycle."""

    def __init__(self, cfg: Config = Config()):
        self.cfg = cfg
        self.mode = cfg.M
        self.s = State()

    def phase(self, stage: int) -> int:
        return (self.s.t - OFFSET[stage]) % P

    def step(self, x: int, en: bool = True):
        s, mode = self.s, self.mode
        out = (s.OUT, s.t >= LATENCY)
        if not en:
            return out[0], False
        # ---------------- stage 1
        n = self.phase(1)
        v = int(align_input(int(x), self.cfg))
        a = s.L7[6] if n == 7 else s.R1
        sm, df = a + v, a - v
        o1 = {"R2": s.R2, "R1": s.R1, "S": sm}[S1_OUT[n]]
        r1 = s.R1 if n == 0 else (v if n in (1, 3, 5) else df)
        r2 = sm if n == 7 else s.R2
        l7 = [v] + s.L7[:6]
        # ---------------- stage 2
        m = self.phase(2)
        ys = rno(s.O1, 1)
        a2 = s.F4[3]
        through = m < 4 or m == 7
        f4 = [ys if through else a2 - ys] + s.F4[:3]
        o2 = a2 if through else a2 + ys
        # ---------------- stage 3
        k = self.phase(3)
        zs = ss2_apply(s.O2, mode) if k in (3, 7) else rno(s.O2, 1)
        a3 = s.Q1 if k == 7 else s.L2[1]
        sm3, df3 = a3 + zs, zs - a3
        o3 = {"Q2": s.Q2, "Q1": s.Q1, "S": sm3, "Z": zs}[S3_OUT[k]]
        q1 = df3 if k in (2, 7) else (zs if k == 4 else s.Q1)
        q2 = df3 if k == 3 else s.Q2
        l2 = [zs, s.L2[0]]
        # ---------------- stage 4
        j = self.phase(4)
        w = s.O3
        if j in S4_START:
            kk, tap = S4_START[j]
            rot = mode.rotations[kk]
            pa, ka = (rsu(w, rot, mode), rsu(s.DL[tap], rot, mode)), kk
        else:
            pa, ka = s.PA, s.kA
        pb = gauss(*s.PA, mode.rotations[s.kA])
        pc = rsd(*s.PB, mode.rotations[s.kB], mode)
        src = {"PCre": s.PC[0], "PCim": s.PC[1], "RE1": s.RE[1], "IM5": s.IM[5],
               "DL6": s.DL[6], "DL8": s.DL[8]}
        outv = src[S4_OUT[j]]
        # ---------------- clock edge
        s.L7, s.R1, s.R2, s.O1 = l7, r1, r2, o1
        s.F4, s.O2 = f4, o2
        s.L2, s.Q1, s.Q2, s.O3 = l2, q1, q2, o3
        s.RE, s.IM = [s.PC[0], s.RE[0]], [s.PC[1]] + s.IM[:5]
        s.DL = [w] + s.DL[:8]
        s.PA, s.kA, s.PB, s.kB, s.PC = pa, ka, pb, s.kA, pc
        s.OUT = outv
        s.t += 1
        return out


def run_frames(frames, cfg: Config = Config(), gaps=None):
    """Stream ``frames`` (list of 8-sample lists) through the pipeline and return the outputs.

    ``gaps``: optional set of cycle indices at which ``en`` is held low (input paused).
    Returns (outputs as a list of 8-sample lists, number of clocks used).
    """
    pipe = Pipeline8(cfg)
    stream = [int(v) for f in frames for v in f] + [0] * LATENCY
    out, clk, i = [], 0, 0
    while i < len(stream):
        en = not (gaps and clk in gaps)
        y, valid = pipe.step(stream[i] if en else 0, en)
        if valid:
            out.append(y)
        if en:
            i += 1
        clk += 1
    need = 8 * len(frames)
    return [out[i:i + 8] for i in range(0, need, 8)], clk
