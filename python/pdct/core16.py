"""Bit-accurate model of the 16-point processor: five stages, two unified rotation units.

The 16-point DCT splits after stage 1 into the even outputs, an 8-point DCT of
s(n) = x(n) + x(15-n), and the odd outputs, a DCT-IV of d(n) = x(n) - x(15-n):

stage 1   s(n), d(n)                                       butterflies x(n) +- x(15-n)
stages 2-5  even part: the 8-point modified Loeffler graph of core8 on s (its stages 1-4)
            odd part (DCT-IV of d through a 4-point complex FFT, transposed and folded):
stage 2   (d3, d4) -> d3 + d4, d4 - d3;  (d1, d6) -> d1 + d6, d6 - d1      (pi/4 butterflies)
stage 3   A+ = d0 + (d3 + d4)/sqrt2 + j[(d4 - d3)/sqrt2 - d7]               (and A-, B'+, B'-)
          B'+ = d2 + (d1 + d6)/sqrt2 + j[(d6 - d1)/sqrt2 - d5]
stage 4   rotation unit A (four rotations, gain sqrt2/2):
          P = e^{j pi/32} A+,  Q = e^{j 5pi/32} B'+,  P' = e^{j 13pi/32} A-,  Q' = e^{j pi/32} B'-
stage 5   u0 = P + Q,  u2 = e^{j pi/4}(P - Q),  u3 = P' + Q',  u1 = e^{-j pi/4}(P' - Q')
          X1, X15 = Re, Im u0;  X9, X7 = u2;  X13, X3 = u3;  X5, X11 = u1
          rotation unit B (three rotations): the even part's -pi/16, pi/8, 3 pi/16

so all seven multiplier-free rotations sit in stages 4 and 5, four in one shared unit and three in
the other, with the angles of Table 2 of the paper (1, 5, 13 = 16 - 3 and 2, 4, 6 times pi/32).
The outputs are the orthonormal 16-point DCT divided by 2, with F = W - B_IN - 1 fraction bits.

Stage 1 here pairs x(n) with x(15 - n) as in Fig. 7 of the paper; the stage-1 pairing of Fig. 9
(x0 with x15 and neighbouring samples) is not used for the 16-point model.
"""
from __future__ import annotations

import math

import numpy as np

from . import core8
from .core8 import Config, align_input
from .fixedpoint import rno
from .rotator import MODES as MODES8, Mode, Rotation, apply_terms, rotate, value

SQRT2 = math.sqrt(2.0)


def _r(name, angle, gain, a, b, rsu, rsd, neg_im=False) -> Rotation:
    rsd_im = tuple((sh, -s) for sh, s in rsd) if neg_im else rsd
    return Rotation(name, angle, gain, a, b, rsu, rsd, rsd_im, (0, 0), (0, 0))


def _odd(mode: str) -> dict:
    g = SQRT2 / 2
    if mode == "paper":     # Table 2 Gaussian integers: 10 + j, 50 + j27, 10 + j3 (as 3 - j10)
        d1 = ((1, 1), (4, 1), (11, 1))
        return {
            "O1": _r("O1", math.pi / 32, g, 10, 1, ((3, 1),), d1),
            "O2": _r("O2", 5 * math.pi / 32, g, 50, 27, ((5, 1),), ((1, 1), (3, -1), (5, 1), (7, -1))),
            "O3": _r("O3", -13 * math.pi / 32, g, 3, -10, ((3, 1),), ((1, 1), (5, 1), (7, 1), (9, 1)), True),
            "O4": _r("O4", -math.pi / 32, g, 10, -1, ((3, 1),), d1, True),
        }
    d1 = ((1, 1), (4, 1), (7, -1), (11, -1), (13, 1))
    return {
        "O1": _r("O1", math.pi / 32, g, 325, 32, ((8, 1),), d1),
        "O2": _r("O2", 5 * math.pi / 32, g, 58, 31, ((6, 1),), ((0, 1), (2, -1), (4, -1), (11, 1), (13, 1))),
        "O3": _r("O3", -13 * math.pi / 32, g, 64, -211, ((7, 1),),
                 ((1, 1), (3, -1), (5, 1), (8, 1), (12, 1), (14, 1)), True),
        "O4": _r("O4", -math.pi / 32, g, 325, -32, ((8, 1),), d1, True),
    }


#: stage-4 unit (odd part) and stage-5 unit (even part) of each mode
MODES16 = {m: {"A": Mode(m + "-16A", MODES8[m].ss2, _odd(m)), "B": MODES8[m]} for m in MODES8}

#: output index of every odd-part value
ODD_OUT = {"u0re": 1, "u0im": 15, "u2re": 9, "u2im": 7, "u3re": 13, "u3im": 3, "u1re": 5, "u1im": 11}


def _ss2(v, mode: Mode, extra: int = 0):
    """v * sqrt(2)/2 * 2^-extra, von Neumann rounding (same constant as the 8-point stage 3)."""
    return rno(apply_terms(v, mode.ss2, mode.S2), mode.S2 + extra)


def dct16_fixed(x, cfg: Config = Config(), trace: dict | None = None):
    """16-point DCT of the processor: ``x`` int array (..., 16) -> (..., 16) outputs (DCT / 2)."""
    x = np.asarray(x, dtype=np.int64)
    if x.shape[-1] != 16:
        raise ValueError("last axis must have 16 samples")
    unit_a, unit_b = MODES16[cfg.mode]["A"], MODES16[cfg.mode]["B"]
    v = [align_input(x[..., i], cfg) for i in range(16)]
    s = [v[n] + v[15 - n] for n in range(8)]                    # stage 1
    d = [v[n] - v[15 - n] for n in range(8)]
    # even part: stage 2 safe scaling, then the 8-point graph (its stages 1-4 = stages 2-5)
    se = [rno(z, 1) for z in s]
    p = core8.stage1(se)
    q = core8.stage2(p)
    t = core8.stage3(q, unit_b)
    xe = core8.stage4(t, unit_b)
    # odd part
    e = [rno(z, 1) for z in d]                                   # stage 2
    c34p, c34m, c16p, c16m = e[3] + e[4], e[4] - e[3], e[1] + e[6], e[6] - e[1]
    g0, g7, g2, g5 = (rno(e[i], 1) for i in (0, 7, 2, 5))         # stage 3
    h34p, h34m, h16p, h16m = (_ss2(z, unit_a, 1) for z in (c34p, c34m, c16p, c16m))
    ap_re, am_re, ap_im, am_imc = g0 + h34p, g0 - h34p, h34m - g7, h34m + g7
    bp_re, bm_re, bp_im, bm_imc = g2 + h16p, g2 - h16p, h16m - g5, h16m + g5
    R = unit_a.rotations                                          # stage 4
    pr, pi = rotate(ap_re, ap_im, R["O1"], unit_a)
    qr, qi = rotate(bp_re, bp_im, R["O2"], unit_a)
    pr2, pi2 = rotate(am_re, am_imc, R["O3"], unit_a)
    qr2, qi2 = rotate(bm_re, bm_imc, R["O4"], unit_a)
    dr, di = pr - qr, pi - qi                                     # stage 5
    dr2, di2 = pr2 - qr2, pi2 - qi2
    odd = {"u0re": pr + qr, "u0im": pi + qi,
           "u2re": _ss2(dr - di, unit_a), "u2im": _ss2(dr + di, unit_a),
           "u3re": pr2 + qr2, "u3im": pi2 + qi2,
           "u1re": _ss2(dr2 + di2, unit_a), "u1im": _ss2(di2 - dr2, unit_a)}
    out = [None] * 16
    for i in range(8):
        out[2 * i] = xe[i]
    for key, idx in ODD_OUT.items():
        out[idx] = odd[key]
    if trace is not None:
        trace.update({"in": v, "s1": s + d, "even_s2": se, "even_s3": q, "even_s4": t,
                      "odd_s2": [c34p, c34m, c16p, c16m] + [e[i] for i in (0, 7, 2, 5)],
                      "odd_s3": [ap_re, am_re, ap_im, am_imc, bp_re, bm_re, bp_im, bm_imc],
                      "odd_s4": [pr, pi, qr, qi, pr2, pi2, qr2, qi2],
                      "odd_s5_diff": [dr - di, dr + di, dr2 + di2, di2 - dr2, dr, di, dr2, di2],
                      "out": out})
    return np.stack([np.asarray(c, dtype=np.int64) for c in out], axis=-1)


def dct16_approx(x, cfg: Config = Config()) -> np.ndarray:
    """Processor output scaled back to the orthonormal 16-point DCT."""
    return dct16_fixed(x, cfg).astype(float) * 2.0 / 2.0 ** cfg.F


def rotation_report(mode: str) -> list[dict]:
    rows = []
    for unit, m in MODES16[mode].items():
        for key, r in m.rotations.items():
            name = key if isinstance(key, str) else f"E{key}"
            rows.append({"unit": unit, "name": name, "angle_deg": math.degrees(r.angle), "a": r.a, "b": r.b,
                         "angle_err_rad": r.angle_error, "gain_needed": r.gain,
                         "gain": abs(r.realised_gain("re")), "gain_err": r.gain_error("re"),
                         "U": value(r.rsu), "D": value(r.rsd_re), "rsd_terms": len(r.rsd_re)})
    return rows
