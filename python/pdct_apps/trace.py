"""Follow every word through the pipeline of Fig. 5: where it is, what it is worth, what it is made of.

``follow(frames)`` runs the cycle-accurate model ``pdct.pipeline8`` and, beside it, moves one tag per
register.  A tag names the word that the register holds (x0, x'1, x''1, x'''0, X0 ...).  Every word
knows its value, the clock and the registers in which it lives, the words it was made from, and its
*recipe*: the eight weights with which the samples of the frame enter it.  The recipe of a sample is a
single one; the recipe of X(k) is the cosine k of the DCT (with the constants of the processor).

After every clock each tag is compared with the register of the model, so the animations and tables
drawn from a trace show register contents, not a sketch of them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from pdct.core8 import Config, align_input
from pdct.fixedpoint import rno
from pdct.pipeline8 import LATENCY, OFFSET, P, S1_OUT, S3_OUT, S4_OUT, S4_START, Pipeline8
from pdct.rotator import gauss, rsd, rsu, ss2_apply, value

PRIME = {0: "", 1: "′", 2: "″", 3: "‴"}

#: butterflies: stage -> phase -> (earlier operand, later operand, sum, difference, sign of the difference)
#: stages 1 and 2 form earlier - later, stage 3 later - earlier
BUTTERFLY = {
    1: {2: (1, 2, 1, 2, 1), 4: (3, 4, 3, 4, 1), 6: (5, 6, 5, 6, 1), 7: (0, 7, 0, 7, 1)},
    2: {4: (1, 5, 1, 5, 1), 5: (2, 6, 2, 6, 1), 6: (3, 0, 0, 3, 1)},
    3: {2: (1, 0, 0, 1, -1), 3: (2, 4, 2, 4, -1), 7: (5, 7, 5, 7, -1)},
}
#: words that pass a stage without a partner
PASS = {2: (4, 7), 3: (3, 6), 4: {0: 0, 1: 4}}


@dataclass(eq=False)
class Word:
    stage: int                      # 0 input, 1 ... 3 after that stage, 4 coefficient
    index: int
    frame: int
    raw: int                        # register content when the word was formed (W bits)
    recipe: np.ndarray              # weights of x0 ... x7
    parents: tuple = ()
    born: int = -1                  # first clock in a register (samples: at the input)
    used: int = -1                  # last clock in which it is an operand or leaves
    where: dict = field(default_factory=dict)       # clock -> registers that hold it

    @property
    def name(self) -> str:
        return f"X{self.index}" if self.stage == 4 else f"x{PRIME[self.stage]}{self.index}"

    @property
    def key(self) -> tuple:
        return self.frame, self.stage, self.index


@dataclass
class Trace:
    cfg: Config
    words: dict                     # (frame, stage, index) -> Word
    registers: list                 # per clock: register -> (word or None, content)
    outputs: list                   # per clock: output word or None
    units: list                     # per clock: stage -> what its arithmetic unit does

    def word(self, frame: int, stage: int, index: int) -> Word:
        return self.words[frame, stage, index]

    def real(self, w: Word) -> float:
        """Value in units of the input samples."""
        return w.raw / 2.0 ** self.cfg.F


def follow(frames, cfg: Config = Config(), clocks: int | None = None) -> Trace:
    """Stream the frames back to back; zeros follow.  Runs until the last coefficient has left."""
    pipe, mode = Pipeline8(cfg), cfg.M
    n_frames = len(frames)
    clocks = clocks or P * n_frames + LATENCY + 1
    words: dict = {}
    half = value(mode.ss2)
    R: dict = {r: (None, 0) for r in _names()}
    regs, outs, units = [], [], []

    def new(stage, index, frame, raw, recipe, parents) -> Word:
        w = Word(stage, index, frame, int(raw), np.asarray(recipe, float), tuple(parents))
        words[w.key] = w
        return w

    for t in range(clocks):
        # ---------------------------------------------------------------- what the registers hold now
        _check(R, pipe, t)
        regs.append(dict(R))
        for name, (w, _) in R.items():
            if w is not None:
                w.where.setdefault(t, []).append(name)
                if w.born < 0:
                    w.born = t
        outs.append(R["OUT"][0] if t >= LATENCY else None)
        f, i = divmod(t, P)
        x = int(frames[f][i]) if f < n_frames else 0
        xi = None
        if f < n_frames:
            xi = new(0, i, f, align_input(x, cfg), np.eye(P)[i], ())
            xi.born = t
        X = (xi, int(align_input(x, cfg)))
        N: dict = {}
        unit: dict = {}

        def fly(stage, a, b):
            """Butterfly of stage 1, 2 or 3 on the register entries a (earlier) and b (later)."""
            ph = (t - OFFSET[stage]) % P
            sm = a[1] + b[1]
            df = a[1] - b[1] if stage < 3 else b[1] - a[1]
            wa, wb = a[0], b[0]
            if wa is None or wb is None or ph not in BUTTERFLY[stage]:
                return (None, sm), (None, df)
            ia, ib, s, d, sg = BUTTERFLY[stage][ph]
            assert (wa.index, wb.index) == (ia, ib) and wa.frame == wb.frame
            ra, rb = _scaled(wa, half), _scaled(wb, half)
            w1 = new(stage, s, wa.frame, sm, ra + rb, (wa, wb))
            w2 = new(stage, d, wa.frame, df, sg * (ra - rb), (wa, wb))
            wa.used = wb.used = t
            unit[stage] = ("fly", wa, wb, w1, w2)
            return (w1, sm), (w2, df)

        def passes(stage, a, raw):
            """A word that goes through a stage alone becomes the word of the next stage."""
            w = a[0]
            if w is None:
                return (None, raw)
            v = new(stage, w.index, w.frame, raw, _scaled(w, half), (w,))
            w.used = t
            return (v, raw)

        # ---------------------------------------------------------------- stage 1
        n = (t - OFFSET[1]) % P
        a = R["L7.6"] if n == 7 else R["R1"]
        S, D = fly(1, a, X)
        N["O1"] = {"R2": R["R2"], "R1": R["R1"], "S": S}[S1_OUT[n]]
        N["R1"] = R["R1"] if n == 0 else (X if n in (1, 3, 5) else D)
        N["R2"] = S if n == 7 else R["R2"]
        N["L7.0"] = X
        for q in range(1, 7):
            N[f"L7.{q}"] = R[f"L7.{q - 1}"]
        # ---------------------------------------------------------------- stage 2
        m = (t - OFFSET[2]) % P
        y = (R["O1"][0], int(rno(R["O1"][1], 1)))
        a2 = R["F4.3"]
        if m < 4 or m == 7:
            N["F4.0"] = y
            # leaving: a difference of this stage, or x'4 and x'7, which pass it
            w = a2[0]
            N["O2"] = passes(2, a2, a2[1]) if w is not None and w.stage == 1 and w.index in PASS[2] else a2
        else:
            N["O2"], N["F4.0"] = fly(2, a2, y)
        for q in range(1, 4):
            N[f"F4.{q}"] = R[f"F4.{q - 1}"]
        # ---------------------------------------------------------------- stage 3
        k = (t - OFFSET[3]) % P
        o2 = R["O2"]
        z = (o2[0], int(ss2_apply(o2[1], mode) if k in (3, 7) else rno(o2[1], 1)))
        a3 = R["Q1"] if k == 7 else R["L2.1"]
        S, D = fly(3, a3, z)
        thru = passes(3, z, z[1]) if k in (5, 6) else (None, z[1])
        N["O3"] = {"Q2": R["Q2"], "Q1": R["Q1"], "S": S, "Z": thru}[S3_OUT[k]]
        N["Q1"] = D if k in (2, 7) else (z if k == 4 else R["Q1"])
        N["Q2"] = D if k == 3 else R["Q2"]
        N["L2.0"], N["L2.1"] = z, R["L2.0"]
        # ---------------------------------------------------------------- stage 4
        j = (t - OFFSET[4]) % P
        w = R["O3"]
        N["DL.0"] = w
        for q in range(1, 9):
            N[f"DL.{q}"] = R[f"DL.{q - 1}"]
        if j in S4_START:
            kk, tap = S4_START[j]
            rot, other = mode.rotations[kk], R[f"DL.{tap}"]
            N["PA.re"] = (w[0], int(rsu(w[1], rot, mode)))
            N["PA.im"] = (other[0], int(rsu(other[1], rot, mode)))
            if w[0] is not None:
                assert (w[0].index, other[0].index) == rot.inputs
                w[0].used = other[0].used = t
                unit[4] = ("rot", kk, w[0], other[0])
        else:
            N["PA.re"], N["PA.im"] = R["PA.re"], R["PA.im"]
        rot = mode.rotations[pipe.s.kA]                       # rotation by the Gaussian integer
        g = gauss(R["PA.re"][1], R["PA.im"][1], rot)
        p, q = R["PA.re"][0], R["PA.im"][0]
        fresh = p is not None and (p.frame, 4, rot.outputs[0]) not in words
        if fresh:
            z = (_scaled(p, half) + 1j * _scaled(q, half)) * value(rot.rsu) * complex(rot.a, rot.b)
            re, im = rsd(*(int(v) for v in g), rot, mode)
            new(4, rot.outputs[0], p.frame, re, z.real * value(rot.rsd_re), (p, q))
            new(4, rot.outputs[1], p.frame, im, z.imag * value(rot.rsd_im), (p, q))
        out = [words.get((p.frame, 4, o)) if p is not None else None for o in rot.outputs]
        N["PB.re"], N["PB.im"] = (out[0], int(g[0])), (out[1], int(g[1]))
        rb = mode.rotations[pipe.s.kB]                        # scale-down and rounding
        pc = rsd(R["PB.re"][1], R["PB.im"][1], rb, mode)
        N["PC.re"], N["PC.im"] = (R["PB.re"][0], int(pc[0])), (R["PB.im"][0], int(pc[1]))
        N["RE.0"], N["RE.1"], N["IM.0"] = R["PC.re"], R["RE.0"], R["PC.im"]
        for q in range(1, 6):
            N[f"IM.{q}"] = R[f"IM.{q - 1}"]
        src = {"PCre": "PC.re", "PCim": "PC.im", "RE1": "RE.1", "IM5": "IM.5", "DL6": "DL.6", "DL8": "DL.8"}[S4_OUT[j]]
        o = R[src]
        if o[0] is not None and src.startswith("DL"):         # X0 and X4 need no rotation
            v = o[0]
            o = (new(4, PASS[4][v.index], v.frame, o[1], _scaled(v, half), (v,)), o[1])
            v.used = t
        elif o[0] is not None:
            o[0].used = t
        N["OUT"] = o
        units.append(unit)
        pipe.step(x)
        R = N
    for t, w in enumerate(outs):                              # a coefficient ends its life at the output
        if w is not None:
            w.used = t
    return Trace(cfg, words, regs, outs, units)


def _scaled(w: Word, half: float) -> np.ndarray:
    """Recipe of a word at the arithmetic of the next stage: the safe scaling in front of stages 2 and 3,
    sqrt(2)/2 on x''4 and x''7."""
    if w.stage == 1:
        return w.recipe / 2
    if w.stage == 2:
        return w.recipe * (half if w.index in (4, 7) else 0.5)
    return w.recipe


def _names() -> list[str]:
    return ([f"L7.{i}" for i in range(7)] + ["R1", "R2", "O1"] + [f"F4.{i}" for i in range(4)] + ["O2"]
            + ["L2.0", "L2.1", "Q1", "Q2", "O3"] + [f"DL.{i}" for i in range(9)]
            + ["PA.re", "PA.im", "PB.re", "PB.im", "PC.re", "PC.im", "RE.0", "RE.1"] + [f"IM.{i}" for i in range(6)] + ["OUT"])


def _check(R: dict, pipe: Pipeline8, t: int) -> None:
    """Every tag against the register of the cycle-accurate model."""
    s = pipe.s
    have = {"R1": s.R1, "R2": s.R2, "O1": s.O1, "O2": s.O2, "Q1": s.Q1, "Q2": s.Q2, "O3": s.O3, "OUT": s.OUT}
    for line in ("L7", "F4", "L2", "DL", "RE", "IM"):
        have.update({f"{line}.{i}": v for i, v in enumerate(getattr(s, line))})
    for pair in ("PA", "PB", "PC"):
        have.update({f"{pair}.re": getattr(s, pair)[0], f"{pair}.im": getattr(s, pair)[1]})
    for name, (w, content) in R.items():
        if int(have[name]) != int(content):
            raise AssertionError(f"clock {t}: {name} holds {have[name]}, the trace says {content} ({w.name if w else 'empty'})")
